"""Deterministic global configuration hash from one SQLite read transaction."""

from __future__ import annotations

import hashlib
import math
import re
import sqlite3
import struct
from collections.abc import Sequence

from contracts import configuration_pb2 as pb

_SQL_IDENTIFIER = re.compile(r"[a-z][a-z0-9_]*\Z")
SqlValue = int | float | str | bytes | None


SCHEMA_RESOURCES = frozenset(
    item.number for item in pb.ResourceType.DESCRIPTOR.values if item.number > 0
)
SCHEMA_VIEWS = frozenset(item.number for item in pb.ViewType.DESCRIPTOR.values if item.number > 0)


def official_views() -> tuple[str, ...]:
    """Use only the frozen Configuration ViewType contract as an allowlist."""
    names = (
        item.name.removeprefix("VIEW_").lower() + "_view"
        for item in pb.ViewType.DESCRIPTOR.values
        if item.number in SCHEMA_VIEWS
    )
    result = tuple(sorted(names))
    if not result or any(_SQL_IDENTIFIER.fullmatch(name) is None for name in result):
        raise ValueError("invalid Configuration ViewType contract")
    if len(result) != len(set(result)):
        raise ValueError("duplicate Configuration ViewType mapping")
    return result


def _frame(payload: bytes) -> bytes:
    return len(payload).to_bytes(8, "big") + payload


def _value(value: SqlValue) -> bytes:
    if value is None:
        return b"n"
    if isinstance(value, int):
        return b"i" + _frame(str(value).encode("ascii"))
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("nonfinite SQLite REAL in Configuration View")
        normalized = 0.0 if value == 0.0 else value
        return b"f" + struct.pack(">d", normalized)
    if isinstance(value, str):
        return b"s" + _frame(value.encode("utf-8"))
    if isinstance(value, bytes):
        return b"b" + _frame(value)
    raise TypeError(f"unsupported SQLite View value: {type(value).__name__}")


def _row(values: Sequence[SqlValue]) -> bytes:
    return b"".join(_frame(_value(value)) for value in values)


def global_config_hash(db: sqlite3.Connection) -> str:
    """Hash all official views, including column types, NULL and BLOB values.

    The caller owns an active, consistent SQLite read transaction covering this
    function and the runtime DTO assembly. No implicit BEGIN/COMMIT happens here.
    """
    if not db.in_transaction:
        raise ValueError("global hash requires a SQLite read transaction")
    existing = {name for (name,) in db.execute("SELECT name FROM sqlite_schema WHERE type='view'")}
    names = official_views()
    missing = set(names) - existing
    if missing:
        raise ValueError(f"missing official Configuration Views: {sorted(missing)}")

    digest = hashlib.sha256()
    digest.update(_frame(b"windhub.configuration.views.v1"))
    # 运行视图只展示采集归属，其他分组的变化也必须使发布基线失效。
    if db.execute(
        "SELECT 1 FROM sqlite_schema WHERE type='table' AND name='dev_group_member'"
    ).fetchone():
        names = (*names, "dev_group_member")
    for name in names:
        digest.update(_frame(name.encode("ascii")))
        columns = list(db.execute(f'PRAGMA table_xinfo("{name}")'))
        visible = [column for column in columns if column[6] == 0]
        if not visible:
            raise ValueError(f"Configuration View has no columns: {name}")
        digest.update(len(visible).to_bytes(8, "big"))
        for column in visible:
            digest.update(_frame(str(column[1]).encode("utf-8")))
            digest.update(_frame(str(column[2]).upper().encode("utf-8")))
        records = sorted(_row(row) for row in db.execute(f'SELECT * FROM "{name}"'))
        digest.update(len(records).to_bytes(8, "big"))
        for record in records:
            digest.update(_frame(record))
    return digest.hexdigest()
