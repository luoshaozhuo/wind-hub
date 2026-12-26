"""配置数据库完整性检查和带前置 Hash 的流式提交。"""

from collections.abc import Iterator
from typing import Any

from web_server.domain.exceptions import Reason, require
from web_server.infrastructure.adapters.outbound.rpc import call, connection, instance_info
from web_server.infrastructure.persistence.store import digest


def check_database(target: dict[str, Any]) -> str:
    instance_info(target)
    info = call(target, "GetDatabaseInfo")
    check = call(target, "CheckDatabase")
    require(
        info.ready
        and info.schema_version in {"2.3.0", "2.4.0", "2.5.0"}
        and check.integrity_ok
        and check.foreign_keys_ok
        and check.schema_complete
        and not check.errors,
        Reason.PRECONDITION,
    )
    return str(info.config_hash)


def restore(target: dict[str, Any], data: bytes, base: str, expected: str) -> str:
    import sqlite3
    from contextlib import closing

    with closing(sqlite3.connect(":memory:")) as db:
        db.deserialize(data)
        db.execute("PRAGMA trusted_schema=OFF")
        version = db.execute("SELECT version FROM meta_db_version").fetchone()[0]
    require(version in {"2.3.0", "2.4.0", "2.5.0"}, Reason.PRECONDITION)
    with connection(target, "RestoreDatabase") as (rpc, factory, metadata):

        def blocks() -> Iterator[Any]:
            file = {
                "total_size_bytes": len(data),
                "sha256_hex": base,
                "schema_version": version,
            }
            yield factory(conditional_header={"file": file, "expected_config_hash": expected})
            for pos in range(0, len(data), 1048576):
                yield factory(data=data[pos : pos + 1048576])

        receipt = rpc(blocks(), timeout=60, metadata=metadata)
        require(receipt.restored and receipt.schema_version == version, Reason.INVALID_RECEIPT)
    return check_database(target)


def fetch_snapshot(target: dict[str, Any], settings: dict[str, Any]) -> bytes:
    instance_info(target)
    with connection(target, "ExportDatabase") as (rpc, factory, metadata):
        stream = rpc(factory(), timeout=30, metadata=metadata)
        header = next(stream).header
        limit = settings.get("upload_limit_mib", 256) * 1024**2
        require(
            0 < header.total_size_bytes <= limit
            and header.schema_version in {"2.3.0", "2.4.0", "2.5.0"},
            Reason.PRECONDITION,
        )
        data = bytearray()
        for block in stream:
            require(
                block.data and len(data) + len(block.data) <= header.total_size_bytes,
                Reason.INVALID_RECEIPT,
            )
            data.extend(block.data)
        require(
            len(data) == header.total_size_bytes and digest(data) == header.sha256_hex,
            Reason.INVALID_RECEIPT,
        )
        return bytes(data)
