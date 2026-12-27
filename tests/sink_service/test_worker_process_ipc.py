"""真实三进程与 IPC 安全证据（Spawn 子进程、请求关联、代际校验、确认退出）。

Sink Service 冻结设计要求 Main/Realtime/Reliable 运行于三个独立 OS 进程，且
IPC 具备请求关联、配置代、帧大小、超时与未知结果保护。这些用例真实 spawn
`SinkDataWorker` 子进程并断言 PID 分离、READY 握手、代际围栏与确认退出，
不以线程或 Mock 冒充进程证据。
"""

from __future__ import annotations

import contextlib
import multiprocessing
import os
from multiprocessing.connection import Connection
from pathlib import Path
from typing import Any

import pytest

from contracts import configuration_pb2 as config_pb
from sink_service.infrastructure.worker_process import (
    _recv,
    _send,
    sink_worker_entry,
)

pytestmark = [pytest.mark.module, pytest.mark.reliability]


@pytest.fixture(autouse=True)
def _semantics_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Point the worker semantic archive at a writable directory."""
    directory = tmp_path / "semantics"
    directory.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("WIND_HUB_SINK_SEMANTICS_DIR", str(directory))
    return directory


def _sink_config(service_id: str = "sink-main") -> config_pb.ServiceRuntimeConfigResponse:
    response = config_pb.ServiceRuntimeConfigResponse(
        service_type=config_pb.SERVICE_SINK,
        service_id=service_id,
        config_hash="a" * 64,
    )
    dto = response.sink
    dto.service.service_id = service_id
    dto.service.hostname = "sink"
    dto.service.bind_host = "0.0.0.0"
    dto.service.port = 50053
    dto.service.enabled = True
    dto.service.farm_id = "farm-a"
    dto.farm.farm_id = "farm-a"
    dto.farm.enabled = True
    dto.broker.id = "broker-1"
    dto.broker.hostname = "127.0.0.1"
    dto.broker.port = 4222
    dto.broker.enabled = True

    numeric = {
        "metrics_window_ms": 60_000,
        "max_active_rpcs": 8,
        "max_samples_per_batch": 500,
        "max_batch_bytes": 1_048_576,
        "max_pending_points": 10_000,
        "max_reconnect_interval_ms": 5_000,
        "max_inflight_global": 8,
        "max_inflight_per_sink": 4,
        "buffer_seconds": 60,
        "buffer_max_bytes": 134217728,
        "snapshot_max_bytes": 402653184,
        "max_age_seconds": 86400,
        "drain_timeout_ms": 5000,
        "pull_max_messages": 1024,
        "pull_max_bytes": 16777216,
        "pull_max_wait_ms": 100,
        "ack_wait_seconds": 30,
        "retry_base_ms": 200,
        "retry_max_ms": 30_000,
        "replay_max_rate_per_second": 100,
        "replay_starvation_alarm_seconds": 60,
        "dlq_max_bytes": 10_485_760,
        "dlq_max_age_seconds": 86_400,
        "connect_timeout_ms": 5_000,
    }
    textual = {
        "realtime_subject": "wh.rt.batch",
        "reliable_subject": "wh.hist.batch",
        "reliable_stream": "WH_HIST",
        "dead_letter_stream": "WH_HIST_DLQ",
        "dead_letter_subject": "wh.hist.dlq",
    }
    for column, value in numeric.items():
        entry = dto.service_parameters.fields.add()
        entry.column = column
        entry.value.sint64_value = value
    for column, value in textual.items():
        entry = dto.service_parameters.fields.add()
        entry.column = column
        entry.value.string_value = value

    redis = dto.targets.add()
    redis.id = "redis-main"
    redis.target_type = "redis"
    redis.hostname = "127.0.0.1"
    redis.port = 6379

    kafka = dto.targets.add()
    kafka.id = "kafka-main"
    kafka.target_type = "kafka"
    kafka.hostname = "127.0.0.1"
    kafka.port = 19092

    realtime = dto.deliveries.add()
    realtime.id = "delivery-rt"
    realtime.sink_service_id = service_id
    realtime.sink_id = "redis-main"
    realtime.device_group = "group-a"
    realtime.data_level = "protocol"
    realtime.delivery_mode = "realtime"
    realtime.enabled = True
    for column, value in (
        ("policy", "periodic"),
        ("sampling_multiplier", 1),
        ("source_interval_ms", 1000),
    ):
        option = realtime.delivery_parameters.add()
        option.column = column
        if isinstance(value, int):
            option.value.sint64_value = value
        else:
            option.value.string_value = value

    reliable = dto.deliveries.add()
    reliable.id = "delivery-rel"
    reliable.sink_service_id = service_id
    reliable.sink_id = "kafka-main"
    reliable.device_group = "group-a"
    reliable.data_level = "business"
    reliable.delivery_mode = "reliable"
    reliable.enabled = True
    for task in dto.deliveries:
        task.collector_task_id = "collect"
        task.model_id = "model-1"
        task.source_point_group = "all"
        if task.delivery_mode == "reliable":
            task.delivery_parameters.add(column="sampling_multiplier").value.sint64_value = 1
            task.delivery_parameters.add(column="source_interval_ms").value.sint64_value = 1000
    return response


# 闸门事件必须存活到子进程完成 unpickle：对象被 GC 时资源跟踪器会回收
# 命名信号量，子进程 SemLock 重建将失败。
_SPAWN_GATES: list[Any] = []


def _spawn(
    role: str, response: config_pb.ServiceRuntimeConfigResponse
) -> tuple[Any, Connection, Any]:
    ctx = multiprocessing.get_context("spawn")
    main_pipe, child_pipe = ctx.Pipe(duplex=True)
    # 与生产次序一致：先验证 PREPARED，再放行已持久化 PID 的闸门；本 IPC 套件
    # 不承载归属日志（marker_paths 空则干净退出回执为空操作）。
    activation_gate = ctx.Event()
    _SPAWN_GATES.append(activation_gate)
    process = ctx.Process(
        target=sink_worker_entry,
        args=(
            child_pipe,
            role,
            response.SerializeToString(deterministic=True),
            "a" * 64,
            ("delivery-rt", "delivery-rel"),
            activation_gate,
            (),
        ),
        name=f"sink-{role}",
        daemon=False,
    )
    process.start()
    child_pipe.close()
    prepared = _await(main_pipe)
    assert prepared == {"type": "PREPARED", "role": role, "generation": "a" * 64}
    activation_gate.set()
    return process, main_pipe, ctx


def _await(connection: Connection, timeout: float = 20.0) -> dict[str, Any]:
    if not connection.poll(timeout):
        raise AssertionError("Sink IPC response timed out")
    return _recv(connection)


@pytest.mark.asyncio
async def test_two_worker_roles_are_independent_os_processes() -> None:
    """Main 观察到的 Realtime 与 Reliable 必须是两个真实 PID，且均异于父进程。"""
    response = _sink_config()
    parent_pid = os.getpid()
    processes = []
    pipes = []
    try:
        for role in ("realtime", "reliable"):
            process, pipe, _ctx = _spawn(role, response)
            processes.append(process)
            pipes.append(pipe)

        pids = [process.pid for process in processes]
        assert parent_pid not in pids
        assert len(set(pids)) == 2, f"workers must be distinct OS processes: {pids}"

        for role, pipe in zip(("realtime", "reliable"), pipes, strict=True):
            hello = _await(pipe)
            assert hello["type"] == "READY"
            assert hello["role"] == role
    finally:
        for pipe in pipes:
            with contextlib.suppress(OSError, EOFError):
                _send(
                    pipe, {"request_id": "shutdown", "command": "SHUTDOWN", "generation": "a" * 64}
                )
        for pipe in pipes:
            pipe.close()
        for process in processes:
            process.join(timeout=20)


@pytest.mark.asyncio
async def test_ipc_request_correlation_and_generation_fence() -> None:
    """IPC 具备请求关联与配置代围栏；未知代际必须被拒绝。"""
    response = _sink_config()
    process, pipe, _ctx = _spawn("realtime", response)
    try:
        hello = _await(pipe)
        assert hello["type"] == "READY"

        # 请求关联：带 request_id 的 STATUS 得到同 id 的响应。
        _send(
            pipe,
            {"request_id": "req-1", "command": "STATUS", "generation": "a" * 64},
        )
        status = _await(pipe)
        assert status["request_id"] == "req-1"
        assert status["ok"] is True

        # 代际围栏：旧配置代的命令必须失败，不得作用于新代。
        _send(
            pipe,
            {"request_id": "req-2", "command": "STATUS", "generation": "b" * 64},
        )
        stale = _await(pipe)
        assert stale["request_id"] == "req-2"
        assert stale["ok"] is False
        assert "stale" in stale.get("error", "").lower() or stale.get("error_type")

        # 未知命令不得静默成功。
        _send(
            pipe,
            {"request_id": "req-3", "command": "NOT_A_COMMAND", "generation": "a" * 64},
        )
        unknown = _await(pipe)
        assert unknown["ok"] is False

        # 请求 id 超长是 fail-closed：worker 终止而非静默接受，
        # 父进程经连接 EOF 观察到未知结果并按代际恢复。
        _send(pipe, {"request_id": "x" * 200, "command": "STATUS", "generation": "a" * 64})
        # fail-closed 的同时必须给父进程一个可观察的未知结果通知，
        # 而不是静默消失。
        notice = _await(pipe)
        assert notice.get("type") == "FAILED"
        assert "request_id" not in notice, "a malformed frame must not look correlated"
        process.join(timeout=20)
        assert not process.is_alive(), "malformed IPC frame must fail closed"
    finally:
        with contextlib.suppress(OSError, EOFError):
            _send(pipe, {"request_id": "shutdown", "command": "SHUTDOWN", "generation": "a" * 64})
        pipe.close()
        process.join(timeout=20)


@pytest.mark.asyncio
async def test_worker_exit_is_confirmed_before_release() -> None:
    """子进程必须确认退出（join），不得仅取消任务即宣称安全关闭。"""
    response = _sink_config()
    process, pipe, _ctx = _spawn("realtime", response)
    pid = process.pid
    try:
        hello = _await(pipe)
        assert hello["type"] == "READY"
        _send(pipe, {"request_id": "bye", "command": "SHUTDOWN", "generation": "a" * 64})
        ack = _await(pipe)
        assert ack["ok"] is True
    finally:
        pipe.close()
        process.join(timeout=20)

    assert not process.is_alive(), "worker must have actually exited"
    assert process.exitcode is not None, "exit must be reaped, not abandoned"
    # 确认 PID 不再存活（进程对象已回收）。
    with pytest.raises(OSError):
        os.kill(pid, 0)
