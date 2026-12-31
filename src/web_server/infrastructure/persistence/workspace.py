"""工作库快照、结构校验与事务。"""

import os
import secrets
import shutil
import sqlite3
import tempfile
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path
from typing import Any

from web_server.application.use_cases.project import switch_version
from web_server.domain.exceptions import Reason, RejectedError, require
from web_server.infrastructure.persistence.store import digest, encode, now


def schema(db: sqlite3.Connection) -> list[Any]:
    return [
        tuple(row)
        for row in db.execute(
            "SELECT type,name,sql FROM sqlite_master WHERE name NOT "
            "LIKE 'sqlite_%' ORDER BY type,name"
        )
    ]


def read(path: Path) -> sqlite3.Connection:
    db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA trusted_schema=OFF")
    return db


class Workspace:
    def __init__(self, config: dict[str, Any], management: sqlite3.Connection) -> None:
        original = Path(config["original_path"])
        self.db = management
        self.root = Path(config["work_dir"]).resolve()
        initial = self.root / "working.sqlite3"
        self.staging = Path(config["staging_dir"])
        self.backups = Path(config["backup_dir"])
        require(original.is_file() and self.root not in original.resolve().parents)
        with closing(read(original)) as db:
            self.schema = schema(db)
            self.tables = {name for kind, name, _ in self.schema if kind == "table"}
        current = self.db.execute("SELECT digest FROM workspace WHERE id='work'").fetchone()
        if current:
            if not self.fault():
                self.validate(self.path)
                self.backup(self.path, current[0])
            return
        require(
            not any(self.root.glob("working*.sqlite3-*")), Reason.CONFLICT, "存在工作库恢复文件"
        )
        require(
            not any(self.root.glob("working-*.sqlite3")),
            Reason.CONFLICT,
            "发现未登记版本，需恢复工作库",
        )
        require(not initial.exists(), Reason.CONFLICT, "工作库未登记，拒绝覆盖")
        source = "original"
        with self.candidate() as candidate:
            shutil.copyfile(original, candidate)
            self.validate(candidate)
            self.install(candidate, initial)
        self.validate(self.safe_path(initial))
        base = digest(initial.read_bytes())
        self.backup(initial, base)
        with self.db:
            self.db.execute(
                "INSERT INTO workspace VALUES('work','web',?,?,1)", (str(initial), base)
            )
            self.record(initial, base, source, "system")

    def safe_path(self, path: Path) -> Path:
        require(
            path.parent == self.root
            and not path.is_symlink()
            and path.is_file()
            and path.name.startswith("working")
            and path.suffix == ".sqlite3"
            and not any(self.root.glob(path.name + "-*")),
            Reason.CONFLICT,
            "工作库缺失或需恢复",
        )
        return path

    def backup(self, path: Path, base: str) -> None:
        target = self.backups / f"workspace-{base}.sqlite3"
        if target.exists():
            require(
                not target.is_symlink() and digest(target.read_bytes()) == base,
                Reason.CONFLICT,
                "工作库备份损坏",
            )
            return
        with tempfile.TemporaryDirectory(dir=self.backups) as directory:
            copy = Path(directory) / "backup.sqlite3"
            shutil.copyfile(path, copy)
            require(digest(copy.read_bytes()) == base, Reason.CONFLICT)
            self.install(copy, target)

    def fault(self) -> dict[str, Any] | None:
        row = self.db.execute(
            "SELECT active_path,digest,generation FROM workspace WHERE id='work'"
        ).fetchone()
        require(row, Reason.CONFLICT, "缺少工作库记录")
        path, base, generation = row
        try:
            actual = digest(self.safe_path(Path(path)).read_bytes())
        except (RejectedError, OSError):
            actual = "unavailable"
        if actual == base:
            return None
        fault_id = digest(encode([path, generation, base, actual]))
        return {"fault_id": fault_id, "base_digest": base, "backup_digest": base}

    @property
    def path(self) -> Path:
        require(not self.fault(), Reason.CONFLICT, "工作库异常，请由管理员恢复")
        return Path(
            self.db.execute("SELECT active_path FROM workspace WHERE id='work'").fetchone()[0]
        )

    def recovery_file(self, payload: dict[str, Any]) -> Path:
        require(payload and payload == self.fault(), Reason.CONFLICT, "工作库故障状态已变化")
        path: Path = self.backups / ("workspace-" + payload["base_digest"] + ".sqlite3")
        require(
            not path.is_symlink()
            and path.is_file()
            and digest(path.read_bytes()) == payload["base_digest"],
            Reason.CONFLICT,
            "缺少与最后一次提交匹配的工作库备份",
        )
        return path

    def record(self, path: Path, base: str, source: str, actor: str) -> None:
        self.db.execute(
            "INSERT INTO snapshot VALUES(?,'work',?,?,?,?,?,NULL)",
            (secrets.token_hex(16), base, str(path), source, actor, now()),
        )

    def validate(self, path: Path) -> None:
        from configuration_service.offline import check_database

        with closing(read(path)) as db:
            require(schema(db) == self.schema, Reason.INVALID, "配置库结构不一致")
        check_database(path)

    @contextmanager
    def candidate(self) -> Iterator[Path]:
        with tempfile.TemporaryDirectory(dir=self.root) as temp:
            yield Path(temp) / "candidate.sqlite3"

    def farms(self, path: Path | None = None) -> dict[str, Any]:
        with closing(read(path or self.path)) as db:
            return dict(db.execute("SELECT id,name FROM dev_farm ORDER BY id"))

    def check(self, expected: str) -> None:
        active = self.db.execute("SELECT digest FROM workspace WHERE id='work'").fetchone()
        require(
            active and expected == active[0] == digest(self.path.read_bytes()),
            Reason.CONFLICT,
            "工作库已变化",
        )

    def install(self, path: Path, target: Path) -> None:
        with path.open("rb") as stream:
            os.fsync(stream.fileno())
        os.replace(path, target)
        fd = os.open(target.parent, os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)

    def switch(self, candidate: Path, expected: str, actor: str, source: str) -> None:
        """落盘不可变版本，指针与回执、审计由路由在同一事务提交。"""
        switch_version(
            expected,
            self.check,
            lambda: digest(candidate.read_bytes()),
            lambda version: self.backup(candidate, version),
            lambda version: self.activate(candidate, expected, version, actor, source),
        )

    def activate(self, candidate: Path, expected: str, base: str, actor: str, source: str) -> None:
        target = self.root / f"working-{secrets.token_hex(16)}.sqlite3"
        self.install(candidate, target)
        changed = self.db.execute(
            "UPDATE workspace SET "
            "active_path=?,digest=?,generation=generation+1 WHERE id='work' AND digest=?",
            (str(target), base, expected),
        )
        require(changed.rowcount == 1, Reason.CONFLICT, "工作库已变化")
        self.record(target, base, source, actor)

    @contextmanager
    def edit(
        self, expected: str, actor: str, *, approval: bool = False
    ) -> Iterator[sqlite3.Connection]:
        from configuration_service.offline import (
            check_policy_transition,
            delivery_catalog,
            validate_policies,
        )

        self.check(expected)
        with self.candidate() as candidate:
            shutil.copyfile(self.path, candidate)
            with closing(sqlite3.connect(candidate)) as db, db:
                db.row_factory = sqlite3.Row
                db.execute("PRAGMA foreign_keys=ON")
                db.execute("BEGIN IMMEDIATE")
                db.execute("PRAGMA defer_foreign_keys=ON")
                before = validate_policies(db)
                yield db
                delivery_catalog(db, register=True)
                check_policy_transition(before, validate_policies(db), restore=not approval)
            self.validate(candidate)
            self.switch(candidate, expected, actor, "approve" if approval else "edit")


def quote(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def insert(db: sqlite3.Connection, table: str, row: dict[str, Any]) -> None:
    columns = ",".join(map(quote, row))
    placeholders = ",".join("?" for _ in row)
    db.execute(f"INSERT INTO {quote(table)} ({columns}) VALUES({placeholders})", list(row.values()))


def save_approvals(db: sqlite3.Connection, rows: list[tuple[bytes, str]]) -> None:
    db.executemany("UPDATE serv_domain_policy SET payload=? WHERE id=?", rows)


def evaluation_rows(
    db: sqlite3.Connection, farm: str, kind: str, table: str
) -> Iterator[sqlite3.Row]:
    scope = {
        "rule": "basis_id IN (SELECT id FROM serv_evaluation_basis WHERE farm_id=?)",
        "evaluation": "service_id IN (SELECT id FROM serv_energy_evaluator WHERE farm_id=?)",
    }
    yield from db.execute(f"SELECT * FROM {table} WHERE " + scope.get(kind, "farm_id=?"), (farm,))


def apply_change(
    db: sqlite3.Connection,
    tables: set[str],
    kind: str,
    action: str,
    key: dict[str, str | float | int | None],
    values: dict[str, Any],
) -> None:
    require(
        kind in tables
        and not kind.startswith("meta_")
        and kind not in {"serv_configuration", "delivery_catalog"},
        Reason.FORBIDDEN,
    )
    table = quote(kind)
    columns = list(db.execute(f"PRAGMA table_info({table})"))
    types = {row[1]: row[2] for row in columns}
    keys = {row[1] for row in columns if row[5]}
    if kind == "inst_dependency":
        keys = set(key) & {"broker_id", "sink_id", "storage_id", "commander_id"}
        require(len(keys) == 1)
    require(keys and keys == set(key) and set(values) <= set(types) - keys)
    data = {
        k: bytes.fromhex(v) if types[k] == "BLOB" and v is not None else v
        for k, v in values.items()
    }
    if action == "create":
        if kind == "task_collector" and "point_snapshot" in types:
            from configuration_service.offline import task_snapshot

            data["point_snapshot"] = task_snapshot(db, str(data["model_id"]))
        insert(db, kind, key | data)
        return
    where = " AND ".join(f"{quote(k)} IS ?" for k in key)
    args = list(key.values())
    if action == "delete":
        require(not data)
        result = db.execute(f"DELETE FROM {table} WHERE {where}", args)
    else:
        require(data)
        assignments = ",".join(f"{quote(k)}=?" for k in data)
        result = db.execute(
            f"UPDATE {table} SET {assignments} WHERE {where}", [*data.values(), *args]
        )
    require(result.rowcount == 1, Reason.CONFLICT, "业务键冲突")


def business_hash(path: Path) -> str:
    from configuration_service.offline import global_config_hash

    with closing(read(path)) as db:
        db.execute("BEGIN")
        return global_config_hash(db)
