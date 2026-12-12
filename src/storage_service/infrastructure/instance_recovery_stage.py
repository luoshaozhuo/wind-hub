"""Stage a verified Storage recovery set on an isolated, initially empty target.

Never restore directly into a running Storage service, change Kafka offsets,
or activate a recovered instance. A successful stage is NOT production recovery.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import pty
import re
import shutil
import sqlite3
import termios
from collections.abc import Mapping
from contextlib import closing
from importlib import import_module
from pathlib import Path
from typing import Any

from storage_service.domain.wide_schema import WideSchema
from storage_service.infrastructure.adapters.outbound.tdengine_backup import (
    NativeBackupError,
    _claim_controlling_tty,
    _pump_pty_input,
)
from storage_service.infrastructure.instance_ledger_backup import (
    InstanceLedgerBackupError,
    verify_instance_ledger,
)
from storage_service.infrastructure.instance_recovery_admission import (
    require_empty_kafka_group,
)
from storage_service.infrastructure.instance_recovery_preflight import (
    KafkaPartitionEvidence,
    RecoveryPreflightError,
    _read_checkpoint,
    observe_kafka_checkpoint,
    verify_recovery_set,
)

_IDENTIFIER = re.compile(r"[a-zA-Z0-9_.-]+\Z")


def _verify_target_empty(
    *, host: str, port: int, user: str, password: str, databases: tuple[str, ...]
) -> None:
    """An independent TDengine server must not already own a recovery database."""
    taosws = import_module("taosws")
    connection = taosws.connect(
        user=user,
        password=password,
        host=host,
        port=port,
        read_timeout="10s",
    )
    try:
        existing = {str(row[0]) for row in connection.query("SHOW DATABASES")}
        system_databases = {"information_schema", "performance_schema", "log"}
        if existing - system_databases:
            raise RecoveryPreflightError("recovery target is not a dedicated empty TDengine")
        if any(database in existing for database in databases):
            raise RecoveryPreflightError("isolated target database already exists")
    finally:
        connection.close()


def _verify_restored_tables(
    *, host: str, port: int, user: str, password: str, tables: Mapping[str, tuple[str, ...]]
) -> dict[str, dict[str, int]]:
    taosws = import_module("taosws")
    connection = taosws.connect(
        user=user,
        password=password,
        host=host,
        port=port,
        read_timeout="10s",
    )
    try:
        result: dict[str, dict[str, int]] = {}
        for database, expected in tables.items():
            result[database] = {}
            for full_name in expected:
                if not full_name.startswith(database + "."):
                    raise RecoveryPreflightError("physical table escapes expected Farm database")
                rows = list(connection.query(f"SELECT COUNT(*) FROM {full_name}"))
                if len(rows) != 1 or type(rows[0][0]) is not int or rows[0][0] < 0:
                    raise RecoveryPreflightError("physical recovery readback is unverifiable")
                result[database][full_name] = rows[0][0]
        return result
    finally:
        connection.close()


def _precreate_database(
    *, host: str, port: int, user: str, password: str, database: str, ddl: str
) -> None:
    """Create the recovered database with its authoritative creation options.

    taosdump's import renders a reduced CREATE DATABASE (its dbs.sql drops
    VGROUPS/WAL/BUFFER options) and would restore server defaults; creating
    the exact database first makes its CREATE IF NOT EXISTS a no-op.
    """
    # The archived DDL must not become an arbitrary SQL execution surface.
    statement = ddl.strip()
    match = re.match(
        r"\ACREATE\s+DATABASE\s+(?:IF\s+NOT\s+EXISTS\s+)?"
        r"(?:`(?P<quoted>[A-Za-z0-9_]+)`|(?P<bare>[A-Za-z0-9_]+))(?=\s|$)",
        statement,
        flags=re.IGNORECASE,
    )
    if (
        match is None
        or (match.group("quoted") or match.group("bare")) != database
        or any(token in statement for token in (";", "--", "/*", "*/", "\x00"))
    ):
        raise RecoveryPreflightError("historical database DDL does not match Farm")
    connector = import_module("taosws")
    connection = connector.connect(
        user=user, password=password, host=host, port=port, read_timeout="30s"
    )
    try:
        connection.execute(ddl)
    finally:
        connection.close()


async def _restore_dump(
    *,
    archive: Path,
    host: str,
    port: int,
    user: str,
    password: str,
    working_directory: Path,
    timeout_s: float,
) -> None:
    binary = shutil.which("taosdump")
    if binary is None:
        raise RecoveryPreflightError("native taosdump is required for physical restore")
    master, slave = pty.openpty()
    process: asyncio.subprocess.Process | None = None
    try:
        attributes = termios.tcgetattr(slave)
        attributes[3] &= ~termios.ECHO
        termios.tcsetattr(slave, termios.TCSANOW, attributes)
        process = await asyncio.create_subprocess_exec(
            binary,
            "-Z",
            "1",
            "-h",
            host,
            "-P",
            str(port),
            "-u",
            user,
            "-p",
            "-i",
            str(archive),
            stdin=slave,
            stdout=slave,
            stderr=slave,
            cwd=working_directory,
            start_new_session=True,
            preexec_fn=_claim_controlling_tty,
        )
    except BaseException:
        os.close(master)
        raise
    finally:
        os.close(slave)
    try:
        assert process is not None
        try:
            deadline = asyncio.get_running_loop().time() + timeout_s
            await asyncio.wait_for(_pump_pty_input(master, password, process), timeout=timeout_s)
            remaining = max(0.0, deadline - asyncio.get_running_loop().time())
            await asyncio.wait_for(process.wait(), timeout=remaining)
            if process.returncode != 0:
                raise RecoveryPreflightError("native TDengine restore failed")
        except BaseException:
            if process.returncode is None:
                process.kill()
            await asyncio.shield(process.wait())
            raise
    finally:
        os.close(master)


async def stage_recovery(
    *,
    instance_ledger: Path,
    farm_archives: Mapping[str, Path],
    kafka_checkpoint: Path,
    expected_group_id: str,
    kafka_bootstrap: str,
    stage_root: Path,
    target_host: str,
    target_port: int,
    target_user: str,
    target_password: str,
    timeout_s: float = 300,
) -> dict[str, Any]:
    """Recover physical history only into a previously empty isolated instance.

    Every failure leaves the stage unusable. The caller is responsible for
    destroying the isolated TDengine target after an unsuccessful attempt.
    Nothing here changes a running Kafka group or performs an activation.
    """
    if (
        not stage_root.is_absolute()
        or stage_root.is_symlink()
        or stage_root.exists()
        or stage_root.parent.is_symlink()
        or not 1 <= target_port <= 65535
        or not target_host
        or not kafka_bootstrap
        or not target_user
        or not target_password
        or not 1 <= timeout_s <= 3600
    ):
        raise RecoveryPreflightError("invalid isolated recovery target")
    preflight = verify_recovery_set(
        instance_ledger=instance_ledger,
        farm_archives=farm_archives,
        kafka_checkpoint=kafka_checkpoint,
        expected_group_id=expected_group_id,
    )
    if preflight.get("result") != "PREFLIGHT_ONLY":
        raise RecoveryPreflightError("recovery preflight was not completed")
    databases = tuple(WideSchema.database_name(farm) for farm in sorted(farm_archives))
    for db in databases:
        if _IDENTIFIER.fullmatch(db) is None:
            raise RecoveryPreflightError("invalid physical database name")
    _, checkpoints = _read_checkpoint(kafka_checkpoint)
    topics = tuple(sorted({item.topic for item in checkpoints}))

    async def require_stable_kafka() -> None:
        observed = await observe_kafka_checkpoint(
            bootstrap_servers=kafka_bootstrap,
            group_id=expected_group_id,
            topics=topics,
        )
        actual = tuple(KafkaPartitionEvidence.parse(item) for item in observed["partitions"])
        if actual != checkpoints:
            raise RecoveryPreflightError("live Kafka position is not frozen at recovery boundary")

    await require_empty_kafka_group(kafka_bootstrap, expected_group_id)
    await require_stable_kafka()
    await asyncio.to_thread(
        _verify_target_empty,
        host=target_host,
        port=target_port,
        user=target_user,
        password=target_password,
        databases=databases,
    )
    stage_root.mkdir(mode=0o700)
    # A durable FAILED marker is created before any native write.
    # Successful stage state is a separate marker, never a live service switch.
    state = stage_root / "recovery_state"
    descriptor = os.open(state, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, "wb") as status:
        status.write(b"FAILED\n")
        status.flush()
        os.fsync(status.fileno())
    tables: dict[str, tuple[str, ...]] = {}
    try:
        for farm, archive in sorted(farm_archives.items()):
            database = WideSchema.database_name(farm)
            try:
                manifest = json.loads((archive / "storage_manifest.json").read_bytes())
                tables[database] = tuple(
                    str(item["name"]) for item in manifest["wide_schema_ownership"]
                )
                history = manifest["historical_configuration"]
                ddl = history["database_ddl"]
            except (OSError, ValueError, TypeError, KeyError) as exc:
                raise RecoveryPreflightError("Farm archive manifest is malformed") from exc
            if not isinstance(ddl, str) or not ddl:
                raise RecoveryPreflightError("Farm backup lacks authoritative database DDL")
            await asyncio.to_thread(
                _precreate_database,
                host=target_host,
                port=target_port,
                user=target_user,
                password=target_password,
                database=database,
                ddl=ddl,
            )
            await _restore_dump(
                archive=archive,
                host=target_host,
                port=target_port,
                user=target_user,
                password=target_password,
                working_directory=stage_root,
                timeout_s=timeout_s,
            )
        # Historic semantic bindings are required by the production resolver.
        # Copy every immutable binding into the staged instance data root;
        # database/identity snapshots alone cannot interpret old point tables.
        semantic_root = stage_root / "semantic-bindings"
        semantic_root.mkdir(mode=0o700)
        copied_bindings: dict[str, str] = {}
        for _farm, archive in sorted(farm_archives.items()):
            manifest = json.loads((archive / "storage_manifest.json").read_bytes())
            expected = manifest["historical_configuration"]["archive_sha256"]
            for binding_id, expected_digest in expected.items():
                binding_source = archive / "semantic-bindings" / f"{binding_id}.binding"
                if binding_source.is_symlink() or not binding_source.is_file():
                    raise RecoveryPreflightError("historical semantic binding is unavailable")
                if binding_id in copied_bindings:
                    if copied_bindings[binding_id] != expected_digest:
                        raise RecoveryPreflightError(
                            "immutable semantic binding changed across Farms"
                        )
                    continue
                target = semantic_root / binding_source.name
                descriptor = os.open(
                    target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600
                )
                with (
                    os.fdopen(descriptor, "wb") as output,
                    binding_source.open("rb") as original,
                ):
                    shutil.copyfileobj(original, output)
                    output.flush()
                    os.fsync(output.fileno())
                with target.open("rb") as evidence:
                    actual = hashlib.file_digest(evidence, "sha256").hexdigest()
                if actual != expected_digest:
                    raise RecoveryPreflightError("staged semantic binding digest mismatch")
                copied_bindings[binding_id] = actual
        destination = stage_root / "recovered_identity.sqlite3"
        fd = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        with (
            os.fdopen(fd, "wb") as output,
            (instance_ledger / "instance_ledger.sqlite3").open("rb") as source,
        ):
            shutil.copyfileobj(source, output)
            output.flush()
            os.fsync(output.fileno())
        archive_source = instance_ledger / "identity_archive.sqlite3"
        if archive_source.exists():
            archive_root = stage_root / "identity_archive"
            archive_root.mkdir(mode=0o700)
            archive_dest = archive_root / "records.sqlite3"
            fd_archive = os.open(
                archive_dest, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600
            )
            with os.fdopen(fd_archive, "wb") as output, archive_source.open("rb") as source:
                shutil.copyfileobj(source, output)
                output.flush()
                os.fsync(output.fileno())
            with archive_dest.open("rb") as stream, archive_source.open("rb") as source:
                if (
                    hashlib.file_digest(stream, "sha256").hexdigest()
                    != hashlib.file_digest(source, "sha256").hexdigest()
                ):
                    raise RecoveryPreflightError("staged historical archive digest mismatch")
        with closing(
            sqlite3.connect(f"{destination.as_uri()}?mode=ro&immutable=1", uri=True)
        ) as staged_db:
            if staged_db.execute("PRAGMA integrity_check").fetchone() != ("ok",):
                raise RecoveryPreflightError("staged identity ledger integrity failed")
        with destination.open("rb") as source:
            digest = hashlib.file_digest(source, "sha256").hexdigest()
        if digest != verify_instance_ledger(instance_ledger):
            raise RecoveryPreflightError("staged identity ledger digest mismatch")
        readback = await asyncio.to_thread(
            _verify_restored_tables,
            host=target_host,
            port=target_port,
            user=target_user,
            password=target_password,
            tables=tables,
        )
        recheck = verify_recovery_set(
            instance_ledger=instance_ledger,
            farm_archives=farm_archives,
            kafka_checkpoint=kafka_checkpoint,
            expected_group_id=expected_group_id,
        )
        if recheck != preflight:
            raise RecoveryPreflightError("recovery evidence changed during physical staging")
        await require_stable_kafka()
        await require_empty_kafka_group(kafka_bootstrap, expected_group_id)
        state.write_text("STAGED_NOT_ACTIVATED\n", encoding="ascii")
        with state.open("rb") as evidence:
            os.fsync(evidence.fileno())
        return {
            "result": "STAGED_NOT_ACTIVATED",
            "restoration_authorized": False,
            "instance_ledger_sha256": digest,
            "physical_readback": readback,
            "kafka_group": expected_group_id,
            "kafka_offsets_modified": False,
        }
    except BaseException:
        # Even if the final state publication itself failed, never leave a
        # successful marker over incomplete or unverified physical history.
        state.write_text("FAILED\n", encoding="ascii")
        with state.open("rb") as evidence:
            os.fsync(evidence.fileno())
        raise


def main() -> None:
    """Stage into an isolated target; never perform service activation."""
    import argparse

    parser = argparse.ArgumentParser(description="Stage an isolated Storage recovery")
    parser.add_argument("--ledger", required=True, type=Path)
    parser.add_argument("--checkpoint", required=True, type=Path)
    parser.add_argument("--group-id", required=True)
    parser.add_argument("--kafka-bootstrap", required=True)
    parser.add_argument("--farm", action="append", required=True)
    parser.add_argument("--stage-root", required=True, type=Path)
    parser.add_argument("--target-host", required=True)
    parser.add_argument("--target-port", type=int, required=True)
    parser.add_argument("--target-user", required=True)
    parser.add_argument("--secret-env", required=True)
    args = parser.parse_args()
    secret = os.environ.get(args.secret_env, "")
    if len(secret.encode("utf-8")) < 1 or "\n" in secret or "\r" in secret:
        parser.error("isolated target credentials unavailable")
    farms: dict[str, Path] = {}
    for value in args.farm:
        farm, sep, location = value.partition("=")
        if not sep or not farm or not location or farm in farms:
            parser.error("each --farm requires unique FARM_ID=ARCHIVE_DIRECTORY")
        farms[farm] = Path(location)
    result = asyncio.run(
        stage_recovery(
            instance_ledger=args.ledger,
            farm_archives=farms,
            kafka_checkpoint=args.checkpoint,
            expected_group_id=args.group_id,
            kafka_bootstrap=args.kafka_bootstrap,
            stage_root=args.stage_root,
            target_host=args.target_host,
            target_port=args.target_port,
            target_user=args.target_user,
            target_password=secret,
        )
    )
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    import sys

    try:
        main()
    except (
        RecoveryPreflightError,
        InstanceLedgerBackupError,
        NativeBackupError,
        OSError,
        ValueError,
        sqlite3.Error,
    ) as exc:
        print(f"Storage recovery rejected: {type(exc).__name__}", file=sys.stderr)
        raise SystemExit(2) from None
