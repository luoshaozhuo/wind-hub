"""Standalone Configuration process using the single current SQLite database."""

from __future__ import annotations

import argparse
import logging
import os
import shutil
import signal
import sqlite3
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from typing import Any

import grpc
import yaml

from configuration_service.infrastructure.adapters.inbound.server import (
    ConfigurationCommonService,
    ConfigurationRpcService,
)
from configuration_service.infrastructure.persistence.backup import _check_db
from configuration_service.infrastructure.persistence.task_compiler import compile_tasks
from contracts import common_pb2_grpc, configuration_pb2_grpc
from contracts import configuration_pb2 as config_pb

_LOG = logging.getLogger(__name__)


def _required_mapping(value: object, name: str, expected: set[str]) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != expected:
        raise ValueError(f"{name} must contain exactly {sorted(expected)}")
    return value


def _positive_int(value: object, name: str, maximum: int) -> int:
    if type(value) is not int or not 1 <= value <= maximum:
        raise ValueError(f"{name} must be in 1..{maximum}")
    return value


def _absolute_path(value: object, name: str) -> Path:
    if not isinstance(value, str) or not value.startswith("/"):
        raise ValueError(f"{name} must be an absolute path")
    return Path(value)


def _initialize_database(path: Path, seed: Path) -> None:
    """Publish a validated seed atomically; never expose a partial live database."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.is_symlink():
        raise ValueError("Configuration database path must not be a symlink")
    ordered = os.environ.get("WIND_HUB_REQUIRE_ORDERED_TASKS") == "1"
    if not path.exists():
        temporary_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="wb",
                prefix=".configuration-seed-",
                suffix=".sqlite3",
                dir=path.parent,
                delete=False,
            ) as target:
                temporary_path = Path(target.name)
                with seed.open("rb") as source:
                    shutil.copyfileobj(source, target)
                target.flush()
                os.fsync(target.fileno())
            version = _check_db(temporary_path)
            if ordered and version in {"2.3.0", "2.4.0"}:
                with closing(sqlite3.connect(temporary_path)) as db:
                    compile_tasks(db)
                _check_db(temporary_path)
            try:
                # Hard link provides an atomic, no-replace publication in this
                # directory, even if another Configuration process races us.
                os.link(temporary_path, path)
            except FileExistsError:
                pass
            else:
                _LOG.info("initialized Configuration database from immutable seed")
        finally:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)
    if _check_db(path) != "2.5.0" and ordered:
        raise ValueError("已有配置卷需要先停机备份并运行 compile_tasks.py，禁止原地升级")


def _sync_own_bootstrap(
    path: Path,
    *,
    service_id: str,
    bind_host: str,
    port: int,
    workers: int,
    concurrent: int,
    backup_root: Path,
) -> None:
    """Synchronize only the Configuration-owned columns from its bootstrap."""
    columns = {
        "hostname": service_id,
        "bind_host": bind_host,
        "port": port,
        "sqlite_path": str(path),
        "backup_root": str(backup_root),
        "max_workers": workers,
        "max_concurrent_queries": concurrent,
    }
    with closing(sqlite3.connect(path)) as db:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("BEGIN IMMEDIATE")
        current = db.execute(
            "SELECT * FROM serv_configuration WHERE id=?", (service_id,)
        ).fetchone()
        if current is None:
            raise ValueError("Configuration bootstrap service identity is not seeded")
        names = [row[1] for row in db.execute("PRAGMA table_info(serv_configuration)")]
        actual = dict(zip(names, current, strict=True))
        changed = {name: value for name, value in columns.items() if actual[name] != value}
        if changed:
            pairs = sorted(changed)
            assignments = ", ".join(f'"{name}"=?' for name in pairs)
            db.execute(
                f"UPDATE serv_configuration SET {assignments} WHERE id=?",
                [*(changed[name] for name in pairs), service_id],
            )
            db.commit()


def _load_bootstrap(
    path: Path,
) -> tuple[dict[str, Any], config_pb.ConfigurationBootstrapConfig, tuple[object, ...]]:
    """Validate a fresh YAML bootstrap and return only public typed fields."""
    try:
        root = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        # 解析异常可能携带配置文件片段，Reload 只返回分类错误。
        raise ValueError("invalid Configuration bootstrap YAML") from exc
    settings = _required_mapping(
        root,
        "bootstrap",
        {"schema_version", "file_version", "service_id", "grpc", "database", "runtime"},
    )
    if settings["schema_version"] != 1 or settings["file_version"] != "1.0.0":
        raise ValueError("unsupported Configuration bootstrap format")
    service_id = settings["service_id"]
    if service_id != "configuration":
        raise ValueError("Configuration service identity must be 'configuration'")
    grpc_settings = _required_mapping(settings["grpc"], "grpc", {"host", "port"})
    database = _required_mapping(
        settings["database"], "database", {"sqlite_path", "seed_path", "backup_root"}
    )
    runtime = _required_mapping(
        settings["runtime"],
        "runtime",
        {"max_workers", "max_concurrent_queries", "max_request_bytes", "page_size"},
    )
    host = grpc_settings["host"]
    if not isinstance(host, str) or not host.strip():
        raise ValueError("Configuration bind_host is invalid")
    port = _positive_int(grpc_settings["port"], "grpc.port", 65535)
    workers = _positive_int(runtime["max_workers"], "max_workers", 256)
    concurrent = _positive_int(runtime["max_concurrent_queries"], "max_concurrent_queries", 1024)
    request_bytes = _positive_int(
        runtime["max_request_bytes"], "max_request_bytes", 64 * 1024 * 1024
    )
    page_size = _positive_int(runtime["page_size"], "page_size", 1000)
    db_path = _absolute_path(database["sqlite_path"], "database.sqlite_path")
    seed_path = _absolute_path(database["seed_path"], "database.seed_path")
    backup_path = _absolute_path(database["backup_root"], "database.backup_root")
    public = config_pb.ConfigurationBootstrapConfig(
        service_id=service_id,
        hostname="configuration",
        bind_host=host,
        port=port,
        max_request_bytes=request_bytes,
        max_concurrent_queries=concurrent,
        page_size=page_size,
        max_workers=workers,
    )
    immutable = (
        service_id,
        host,
        port,
        str(db_path),
        str(seed_path),
        str(backup_path),
        workers,
        concurrent,
        request_bytes,
    )
    return settings, public, immutable


def serve(bootstrap: Path) -> None:
    settings, public, _immutable = _load_bootstrap(bootstrap)
    service_id = public.service_id
    host = public.bind_host
    port = public.port
    workers = public.max_workers
    concurrent = public.max_concurrent_queries
    database = settings["database"]
    sqlite_path = _absolute_path(database["sqlite_path"], "database.sqlite_path")
    seed = _absolute_path(database["seed_path"], "database.seed_path")
    backup_root = _absolute_path(database["backup_root"], "database.backup_root")
    admin_token = os.environ.get("WIND_HUB_CONFIGURATION_ADMIN_TOKEN", "")
    if (
        len(admin_token) < 32
        or not admin_token.isascii()
        or any(not 33 <= ord(char) <= 126 for char in admin_token)
    ):
        raise ValueError("Configuration administrator Bearer token is required")
    _initialize_database(sqlite_path, seed)
    _sync_own_bootstrap(
        sqlite_path,
        service_id=service_id,
        bind_host=host,
        port=port,
        workers=workers,
        concurrent=concurrent,
        backup_root=backup_root,
    )
    stop = threading.Event()
    worker_pool = ThreadPoolExecutor(max_workers=workers)
    server = grpc.server(
        worker_pool,
        maximum_concurrent_rpcs=concurrent,
        options=[
            ("grpc.max_receive_message_length", public.max_request_bytes),
            ("grpc.max_send_message_length", public.max_request_bytes),
        ],
    )
    configuration_service = ConfigurationRpcService(sqlite_path, admin_token)
    configuration_service.set_page_limit(public.page_size)
    configuration_pb2_grpc.add_ConfigurationServiceServicer_to_server(configuration_service, server)
    common_service = ConfigurationCommonService(
        service_id=service_id,
        database=sqlite_path,
        lock=configuration_service._lock,
        admin_token=admin_token,
        bootstrap_loader=lambda: _load_bootstrap(bootstrap)[1:],
        on_page_limit=configuration_service.set_page_limit,
    )
    configuration_service.set_status_listener(common_service.notify_status_changed)
    common_pb2_grpc.add_CommonServiceServicer_to_server(common_service, server)
    bind = f"[{host}]:{port}" if ":" in host else f"{host}:{port}"
    if server.add_insecure_port(bind) == 0:
        worker_pool.shutdown(wait=True)
        raise RuntimeError("Configuration gRPC bind failed")

    def stop_handler(_signum: int, _frame: object) -> None:
        stop.set()

    signal.signal(signal.SIGTERM, stop_handler)
    signal.signal(signal.SIGINT, stop_handler)
    try:
        server.start()
        _LOG.info("Configuration gRPC listening at %s", bind)
        stop.wait()
    finally:
        server.stop(grace=5).wait(timeout=10)
        worker_pool.shutdown(wait=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="windhub-configuration")
    parser.add_argument("--config", type=Path, required=True)
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO)
    try:
        serve(args.config)
    except (OSError, sqlite3.Error, ValueError, RuntimeError) as exc:
        _LOG.error("Configuration failed: %s", exc)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
