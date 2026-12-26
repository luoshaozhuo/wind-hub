"""用独立编码核对全部正式 View，并在组装 DTO 与计算 Hash 之间提交新版本。"""

from __future__ import annotations

import hashlib
import sqlite3
import struct
from contextlib import closing
from pathlib import Path

import pytest

from configuration_service.infrastructure.persistence import sqlite_repository
from configuration_service.infrastructure.persistence.view_snapshot import global_config_hash
from contracts import configuration_pb2 as pb

pytestmark = [pytest.mark.module, pytest.mark.functional]


def _frame(value: bytes) -> bytes:
    return struct.pack(">Q", len(value)) + value


def _cell(value: object) -> bytes:
    if value is None:
        return b"n"
    if isinstance(value, float):
        return b"f" + struct.pack(">d", value or 0.0)
    if isinstance(value, bytes):
        return b"b" + _frame(value)
    tag = b"i" if isinstance(value, int) else b"s"
    return tag + _frame(str(value).encode())


def _reference(db: sqlite3.Connection) -> str:
    names = sorted(
        name[5:].lower() + "_view" for name, code in pb.ViewType.items() if 1 <= code <= 28
    )
    assert len(names) == 28  # 发行库 wind-hub 的正式业务视图。
    document = bytearray(_frame(b"windhub.configuration.views"))
    for name in [*names, "dev_group_member"]:
        columns = db.execute(f'PRAGMA table_info("{name}")').fetchall()
        assert columns
        document.extend(_frame(name.encode()))
        document.extend(struct.pack(">Q", len(columns)))
        for column in columns:
            document.extend(_frame(column[1].encode()))
            document.extend(_frame(column[2].upper().encode()))
        rows = [
            b"".join(_frame(_cell(value)) for value in row)
            for row in db.execute(f'SELECT * FROM "{name}"')
        ]
        document.extend(struct.pack(">Q", len(rows)))
        for row in sorted(rows):
            document.extend(_frame(row))
    return hashlib.sha256(document).hexdigest()


def test_concurrent_commit_does_not_mix_view_hash_and_runtime_dto(
    isolated_seed: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    service = "collector"
    reader = sqlite_repository.ConfigurationReader(isolated_seed)
    original = global_config_hash
    with closing(sqlite3.connect(isolated_seed)) as writer:
        assert writer.execute("PRAGMA journal_mode=WAL").fetchone()[0] == "wal"
        before = _reference(writer)
        port = writer.execute("SELECT port FROM serv_collector WHERE id=?", (service,)).fetchone()[
            0
        ]

        def commit_before_hash(snapshot: sqlite3.Connection) -> str:
            assert snapshot.in_transaction
            with writer:
                writer.execute("UPDATE serv_collector SET port=? WHERE id=?", (port + 1, service))
            return original(snapshot)

        with monkeypatch.context() as patch:
            patch.setattr(sqlite_repository, "global_config_hash", commit_before_hash)
            previous = reader.get_runtime_config(pb.SERVICE_COLLECTOR, service)
        assert previous.collector.service.port == port
        assert previous.config_hash == before
        latest = reader.get_runtime_config(pb.SERVICE_COLLECTOR, service)
        assert latest.collector.service.port == port + 1
        assert latest.config_hash != before
        assert latest.config_hash == _reference(writer)
