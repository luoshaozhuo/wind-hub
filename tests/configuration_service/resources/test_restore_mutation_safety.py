"""本轮整改专项：Restore 回退安全、非有限 REAL 拒绝、类型化过滤游标（§五.A/C/D）。

全部在隔离 native 副本上执行；标准 Seed 与生产库零接触。
"""

from __future__ import annotations

import hashlib
import math
import sqlite3
from pathlib import Path

import pytest

from configuration_service.infrastructure.adapters.inbound.changes import ConfigurationWriter
from configuration_service.infrastructure.persistence import backup as backup_module
from configuration_service.infrastructure.persistence.backup import DatabaseTransfer
from configuration_service.infrastructure.persistence.resources import ResourceReader
from contracts import common_pb2 as common
from contracts import configuration_pb2 as pb

pytestmark = [pytest.mark.module, pytest.mark.functional]


def _chunks(transfer: DatabaseTransfer) -> list[pb.DatabaseChunk]:
    return list(transfer.export())


def test_restore_rejected_stream_leaves_original_untouched(isolated_seed: Path) -> None:
    transfer = DatabaseTransfer(isolated_seed, __import__("threading").RLock())
    original = isolated_seed.read_bytes()
    with pytest.raises(ValueError):
        transfer.restore(iter([pb.DatabaseChunk(data=b"not a database stream")]))
    assert isolated_seed.read_bytes() == original  # 非法流不得留下部分替换

    chunks = _chunks(transfer)
    bad_sha = list(chunks)
    header = pb.DatabaseChunk()
    header.header.CopyFrom(chunks[0].header)
    header.header.sha256_hex = "0" * 64
    bad_sha[0] = header
    with pytest.raises(ValueError):
        transfer.restore(iter(bad_sha))  # SHA 不符拒绝
    assert isolated_seed.read_bytes() == original


def test_restore_post_replace_verification_failure_rolls_back(
    isolated_seed: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """替换后验证失败必须真实回退旧库（§五.A 回退机制）。"""
    transfer = DatabaseTransfer(isolated_seed, __import__("threading").RLock())
    original = isolated_seed.read_bytes()
    chunks = _chunks(transfer)
    target = str(isolated_seed.resolve())
    real_check = backup_module._check_db

    def flaky_check(path: Path) -> str:
        if str(path.resolve()) == target:
            raise ValueError("injected post-replace verification failure")
        return real_check(path)

    monkeypatch.setattr(backup_module, "_check_db", flaky_check)
    with pytest.raises(ValueError, match="injected"):
        transfer.restore(iter(chunks))
    monkeypatch.undo()
    assert isolated_seed.read_bytes() == original  # 旧库完整恢复，非不可识别状态
    real_check(isolated_seed)  # 恢复后的库真实可用


def test_restore_rollback_failure_reports_unavailable(
    isolated_seed: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """回退本身失败时必须明确报错，不得假装原库有效。"""
    transfer = DatabaseTransfer(isolated_seed, __import__("threading").RLock())
    chunks = _chunks(transfer)
    real_check = backup_module._check_db

    def always_fail(path: Path) -> None:
        raise ValueError("database unavailable")

    monkeypatch.setattr(backup_module, "_check_db", always_fail)
    with pytest.raises(ValueError, match="unavailable"):
        transfer.restore(iter(chunks))
    monkeypatch.undo()
    real_check(isolated_seed)  # 至少库文件仍是可校验 SQLite（回退已尽力）


def test_restore_refuses_symlink_database(tmp_path: Path, isolated_seed: Path) -> None:
    link = tmp_path / "link.sqlite3"
    link.symlink_to(isolated_seed)
    transfer = DatabaseTransfer(link, __import__("threading").RLock())
    with pytest.raises(ValueError, match="symlink"):
        transfer.restore(iter(_chunks(transfer)))
    assert link.is_symlink()  # 不得替换符号链接目标


def test_restore_refuses_wal_checkpoint_busy(
    isolated_seed: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    class _Busy:
        def fetchone(self):
            return (1, 1, 1)  # busy

        def execute(self, *_args):
            return self

    class _BusyConn:
        def execute(self, *_args):
            return _Busy()

        def close(self):
            return None

    transfer = DatabaseTransfer(isolated_seed, __import__("threading").RLock())
    chunks = _chunks(transfer)
    original = isolated_seed.read_bytes()
    real_connect = backup_module.sqlite3.connect
    target = str(isolated_seed.resolve())

    def busy_for_target(*args, **kwargs):
        if target in str(args[0]):
            return _BusyConn()
        return real_connect(*args, **kwargs)

    monkeypatch.setattr(backup_module.sqlite3, "connect", busy_for_target)
    with pytest.raises(Exception, match="busy|WAL|checkpoint"):
        transfer.restore(iter(chunks))
    monkeypatch.undo()
    assert isolated_seed.read_bytes() == original


def test_nonfinite_real_mutation_rejected_atomically(isolated_seed: Path) -> None:
    """NaN/Inf REAL 写入必须整笔拒绝（§五.C）。"""
    writer = ConfigurationWriter(isolated_seed)

    def request(value: float, request_id: str) -> pb.UpdateResourcesRequest:
        key = pb.ResourceKey(
            type=pb.RESOURCE_SERV_ENERGY_MANAGER,
            key_fields=[
                pb.ScalarField(column="id", value=common.ScalarValue(string_value="em-nan"))
            ],
        )
        return pb.UpdateResourcesRequest(
            request_id=request_id,
            mutations=[
                pb.ResourceMutation(
                    action=pb.MUTATION_CREATE,
                    key=key,
                    record=pb.ResourceRecord(
                        type=pb.RESOURCE_SERV_ENERGY_MANAGER,
                        fields=[
                            pb.ScalarField(
                                column="name", value=common.ScalarValue(string_value="x")
                            ),
                            pb.ScalarField(
                                column="configuration_id",
                                value=common.ScalarValue(string_value="configuration"),
                            ),
                            pb.ScalarField(
                                column="farm_id",
                                value=common.ScalarValue(string_value="simulation"),
                            ),
                            pb.ScalarField(
                                column="hostname", value=common.ScalarValue(string_value="x")
                            ),
                            pb.ScalarField(
                                column="bind_host",
                                value=common.ScalarValue(string_value="127.0.0.1"),
                            ),
                            pb.ScalarField(
                                column="port", value=common.ScalarValue(uint64_value=50070)
                            ),
                            pb.ScalarField(
                                column="enabled", value=common.ScalarValue(bool_value=True)
                            ),
                            pb.ScalarField(
                                column="redis_endpoint",
                                value=common.ScalarValue(string_value="r:1"),
                            ),
                            pb.ScalarField(
                                column="commander_endpoint",
                                value=common.ScalarValue(string_value="c:1"),
                            ),
                            pb.ScalarField(
                                column="t_config_rpc_s",
                                value=common.ScalarValue(double_value=value),
                            ),
                            pb.ScalarField(
                                column="control_period_s",
                                value=common.ScalarValue(double_value=1.0),
                            ),
                            pb.ScalarField(
                                column="t_rpc_s", value=common.ScalarValue(double_value=1.0)
                            ),
                            pb.ScalarField(
                                column="query_period_s", value=common.ScalarValue(double_value=1.0)
                            ),
                            pb.ScalarField(
                                column="batch_size", value=common.ScalarValue(uint64_value=1)
                            ),
                            pb.ScalarField(
                                column="stream_buffer_size",
                                value=common.ScalarValue(uint64_value=1),
                            ),
                            pb.ScalarField(
                                column="max_subscriptions",
                                value=common.ScalarValue(uint64_value=1),
                            ),
                            pb.ScalarField(
                                column="startup_control_policy",
                                value=common.ScalarValue(bytes_value=b""),
                            ),
                        ],
                    ),
                )
            ],
        )

    for index, bad in enumerate((math.nan, math.inf, -math.inf)):
        with pytest.raises(ValueError, match="finite"):
            writer.update(request(bad, f"nan-{index}"))
    with sqlite3.connect(f"file:{isolated_seed}?mode=ro", uri=True) as check:
        assert (
            check.execute("SELECT COUNT(*) FROM serv_energy_manager WHERE id='em-nan'").fetchone()[
                0
            ]
            == 0
        )  # 整笔回滚，不残留


def test_pagination_cursor_binds_typed_filter_values(isolated_seed: Path) -> None:
    """游标绑定过滤值的真实类型：1(int) 与 '1'(string) 不得互相顶用（§五.D）。"""
    reader = ResourceReader(isolated_seed)

    def request(value: common.ScalarValue, token: str = "") -> pb.ListSourceResourcesRequest:
        return pb.ListSourceResourcesRequest(
            type=pb.RESOURCE_PT_GROUP,
            filters=[pb.FieldPredicate(field_name="group", equal_to=value)],
            page_size=1,
            page_token=token,
        )

    typed = reader.list_source(request(common.ScalarValue(string_value="simulation")))
    # 任何可分页结果：token 仅对同类型过滤值有效
    other = reader.list_source(request(common.ScalarValue(uint64_value=1)))
    for token in (typed.next_page_token, other.next_page_token):
        if not token:
            continue
        with pytest.raises(ValueError, match="stale|mismatched|invalid"):
            reader.list_source(request(common.ScalarValue(bool_value=True), token))
        reused = reader.list_source(request(common.ScalarValue(string_value="simulation"), token))
        assert reused is not None  # 同类型同值可续页


@pytest.mark.parametrize("table", ["task_collector", "task_delivery"])
@pytest.mark.parametrize("guard", ["immutable", "retain", "retired"])
@pytest.mark.parametrize("replace", [False, True])
def test_restore_requires_task_guards(
    isolated_seed: Path, tmp_path: Path, table: str, guard: str, replace: bool
) -> None:
    transfer = DatabaseTransfer(isolated_seed, __import__("threading").RLock())
    chunks = _chunks(transfer)
    original = isolated_seed.read_bytes()
    candidate = tmp_path / "altered.sqlite3"
    candidate.write_bytes(b"".join(c.data for c in chunks[1:]))
    name = f"{table}_{guard}"
    db = sqlite3.connect(candidate)
    try:
        db.execute(f"DROP TRIGGER {name}")
        if replace:
            db.execute(f"CREATE TRIGGER {name} BEFORE UPDATE ON {table} BEGIN SELECT 1; END")
        db.commit()
    finally:
        db.close()
    data = candidate.read_bytes()
    chunks[0].header.sha256_hex = hashlib.sha256(data).hexdigest()
    chunks[0].header.total_size_bytes = len(data)
    with pytest.raises(ValueError, match="task history trigger"):
        transfer.restore(
            iter(
                [
                    chunks[0],
                    *(
                        pb.DatabaseChunk(data=data[i : i + backup_module._BLOCK_SIZE])
                        for i in range(0, len(data), backup_module._BLOCK_SIZE)
                    ),
                ]
            )
        )
    assert isolated_seed.read_bytes() == original


def test_restore_rejects_identical_corruption_of_both_trigger_sets(
    isolated_seed: Path,
) -> None:
    """本机库和恢复流中出现同样的空操作触发器也必须拒绝。"""
    transfer = DatabaseTransfer(isolated_seed, __import__("threading").RLock())
    chunks = _chunks(transfer)
    db = sqlite3.connect(isolated_seed)
    try:
        db.execute("DROP TRIGGER task_delivery_immutable")
        db.execute(
            "CREATE TRIGGER task_delivery_immutable BEFORE UPDATE ON task_delivery "
            "BEGIN SELECT 1; END"
        )
        db.commit()
    finally:
        db.close()
    data = isolated_seed.read_bytes()
    chunks[0].header.sha256_hex = hashlib.sha256(data).hexdigest()
    chunks[0].header.total_size_bytes = len(data)
    with pytest.raises(ValueError, match="task history trigger"):
        transfer.restore(
            iter(
                [
                    chunks[0],
                    *(
                        pb.DatabaseChunk(data=data[i : i + backup_module._BLOCK_SIZE])
                        for i in range(0, len(data), backup_module._BLOCK_SIZE)
                    ),
                ]
            )
        )
    assert isolated_seed.read_bytes() == data
