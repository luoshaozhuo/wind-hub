"""历史闭包异常分类：永久态进 DLQ 终局，瞬时 I/O 故障不得误判为永久。

冻结 Sink §8.6 要求「永久不可解释的历史数据必须进入安全终局」且「暂态错误
不能被错误归类为永久数据损坏」。本用例按异常类别逐一核对 `_encode_kafka_wide`
的分类，防止把 EIO/EBUSY 等瞬时故障当成损坏历史丢进 DLQ。
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest
from google.protobuf.message import DecodeError

from contracts.sample_batch import SampleBatch, SampleItem
from sink_service.infrastructure.reliable_runtime import CurrentReliableDeliveryRuntime

pytestmark = [pytest.mark.unit, pytest.mark.functional]


pytest_plugins: list[str] = []


class _FailingArchive:
    def __init__(self, error: BaseException) -> None:
        self._error = error

    def load(self, *_args: Any, **_kwargs: Any) -> Any:
        raise self._error


def _runtime(error: BaseException) -> CurrentReliableDeliveryRuntime:
    runtime = object.__new__(CurrentReliableDeliveryRuntime)
    runtime._archive = _FailingArchive(error)  # type: ignore[attr-defined]
    runtime._data_level = "protocol"  # type: ignore[attr-defined]
    return runtime


def _batch() -> SampleBatch:
    now = datetime.now(UTC)
    return SampleBatch(
        batch_id="batch-classify",
        mode="reliable",
        wind_farm_id="farm-a",
        collector_id="collector-1",
        task_id="task-1",
        device_type="turbine",
        device_id="device-1",
        point_table_id="pt_" + "a" * 64,
        device_config_id="dev_" + "b" * 64,
        sample_time=now,
        publish_time=now,
        samples=(
            SampleItem(
                point_id="p1",
                sample_id="s1",
                value=1.0,
                quality="good",
                sample_time=now,
            ),
        ),
    )


@pytest.mark.parametrize(
    "error",
    [
        FileNotFoundError("binding missing"),
        IsADirectoryError("binding path is a directory"),
        NotADirectoryError("binding path is not a directory"),
        PermissionError("archive unreadable"),
        DecodeError("protobuf corrupt"),
        ValueError("content hash mismatch"),
    ],
)
async def test_permanent_history_states_are_routed_to_the_dlq_terminal(
    error: BaseException,
) -> None:
    """永久不可解释的历史状态必须走 ValueError → 持久 DLQ 终局。"""
    runtime = _runtime(error)
    batch = _batch()
    with pytest.raises(ValueError, match="historical semantic binding"):
        runtime._preload(batch.device_config_id, batch.point_table_id)  # noqa: SLF001


@pytest.mark.parametrize(
    "error",
    [
        OSError("generic i/o"),
        BlockingIOError("resource temporarily unavailable"),
        ChildProcessError("no child processes"),
    ],
)
async def test_transient_io_faults_are_not_misclassified_as_corrupt_history(
    error: BaseException,
) -> None:
    """暂态 I/O 故障不得被归类为永久数据损坏，必须留在 NAK 重试路径。"""
    runtime = _runtime(error)
    batch = _batch()
    with pytest.raises(type(error)):
        runtime._preload(batch.device_config_id, batch.point_table_id)  # noqa: SLF001


def test_permanent_and_transient_os_errors_are_distinct() -> None:
    """守住两族 OSError 的边界：永久态可识别，瞬时态不落入其中。"""
    permanent = (FileNotFoundError, IsADirectoryError, NotADirectoryError, PermissionError)
    assert all(issubclass(cls, OSError) for cls in permanent)
    for transient in (BlockingIOError, ChildProcessError, InterruptedError):
        assert not issubclass(transient, permanent)
