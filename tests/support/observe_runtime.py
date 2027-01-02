"""仅由隔离验收栈挂载的进程探针。缺失记录使验收失败。"""

from __future__ import annotations

import runpy
import sys
import time
from contextlib import ExitStack
from pathlib import Path
from queue import Full, Queue
from threading import Thread
from typing import Any
from unittest.mock import patch
from uuid import uuid4

import msgspec

ROOT = Path("/observations")


def append(filename: str, data: dict[str, Any]) -> None:
    with (ROOT / filename).open("ab") as stream:
        stream.write(msgspec.json.encode(data) + b"\n")


class CommandRecorder:
    """隔离验收探针的文件 I/O。单线程保序，未完整排空的批次禁止签发。"""

    def __init__(self, capacity: int = 8192, *, prefix: str = "commands") -> None:
        self._pending = ROOT / f"{prefix}-{uuid4().hex}.pending"
        self._pending.touch(exist_ok=False)
        self._prefix = prefix
        self._queue: Queue[tuple[str, dict[str, Any]] | None] = Queue(maxsize=capacity)
        self._failure: Exception | None = None
        self._overflow = False
        self.patches = ExitStack()
        self._thread = Thread(target=self._write, name="command-recorder", daemon=True)
        self._thread.start()

    def submit(self, event: dict[str, Any], filename: str = "commands.jsonl") -> None:
        """交接独立快照，文件故障或队满时不阻塞控制，也不认可不完整证据。"""
        if self._failure is not None or self._overflow:
            return
        try:
            self._queue.put_nowait((filename, event))
        except Full:
            self._overflow = True

    def _write(self) -> None:
        try:
            while (event := self._queue.get()) is not None:
                append(*event)
        except Exception as exc:
            self._failure = exc

    def close(self) -> None:
        """停止采集后排空，异常关闭保留本进程独立标记，重启不能清除前次缺证。"""
        self.patches.close()
        if self._failure is None:
            try:
                self._queue.put(None, timeout=2)
            except Full as exc:
                raise RuntimeError(f"{self._prefix} recording stalled") from exc
        self._thread.join(timeout=5)
        if self._thread.is_alive() or self._failure is not None or self._overflow:
            raise RuntimeError(f"incomplete {self._prefix} recording") from self._failure
        self._pending.unlink()


def observe_commands() -> CommandRecorder:
    from commander.application.persistence import BufferedJournal
    from commander.domain.command import TERMINAL_STATES

    recorder = CommandRecorder()
    accept = BufferedJournal.accept
    transition = BufferedJournal.transition_many

    def capture(buf: BufferedJournal, key: str) -> None:
        r = buf.get_cached(key)
        assert r is not None and r.updated_at
        cmd = r.command
        recorder.submit(
            {
                "command_id": key,
                "request_id": cmd.request_id,
                "caller_id": cmd.caller_id,
                "device_id": cmd.spec.device_id,
                "point_id": cmd.spec.point_id,
                "requested_value": cmd.spec.value,
                "state": r.state.value,
                "occurred_at": r.updated_at.isoformat(),
                "event_type": "COMPLETED" if r.state in TERMINAL_STATES else r.state.value,
                "outcome": r.outcome.value if r.outcome else None,
                "dispatched_at": r.dispatched_at.isoformat() if r.dispatched_at else None,
            },
        )

    def accepted(buf: BufferedJournal, *args: Any, **kwargs: Any) -> Any:
        commands = accept(buf, *args, **kwargs)
        for cmd in commands:
            capture(buf, cmd.command_id)
        return commands

    def changed(buf: BufferedJournal, changes: Any) -> None:
        transition(buf, changes)
        for item in changes:
            capture(buf, item[0])

    recorder.patches.enter_context(patch.object(BufferedJournal, "accept", accepted))
    recorder.patches.enter_context(patch.object(BufferedJournal, "transition_many", changed))
    return recorder


def observe_generator() -> CommandRecorder:
    from datetime import UTC, datetime
    from hashlib import sha256
    from weakref import WeakKeyDictionary

    from data_generator.application.physical_engine import PhysicalEngine
    from data_generator.application.runtime import GenerationState, Runtime
    from data_generator.domain.model import DataBatch, DataPoint, DeviceFrame

    recorder = CommandRecorder(capacity=1024, prefix="generator")

    def enqueue(filename: str, event: dict[str, Any]) -> None:
        recorder.submit(event, filename)

    install = Runtime._install_inputs
    advance = PhysicalEngine.advance_state
    deliver = Runtime._deliver
    # 每台引擎只建一次物理量映射。派生传感器只有输出投影，不能冒充模型原始值。
    bindings: WeakKeyDictionary[PhysicalEngine, tuple[str, list[tuple[str, str, str]]]] = (
        WeakKeyDictionary()
    )

    def capture(batch: DataBatch, kind: str) -> None:
        enqueue(
            f"{batch.source_id}-{kind}.jsonl",
            {
                "generation_id": batch.source_id,
                "sequence": batch.sequence,
                "produced_at": batch.produced_at.isoformat(),
                "probe": kind,
                "points": [
                    {
                        "device_id": v.device_id,
                        "point_id": v.point_id,
                        "value": v.value,
                        "source_time": v.source_time.isoformat() if v.source_time else None,
                    }
                    for v in batch.points
                ],
            },
        )

    def installing(runtime: Runtime, generation: GenerationState, step: int) -> None:
        install(runtime, generation, step)
        engine = generation.physical_engine
        if engine is not None and engine not in bindings:
            bindings[engine] = (
                generation.generation_id,
                [
                    (device, point, str(meta.get("variable_id") or point))
                    for (device, point), meta in generation.scenario.points.items()
                    if meta.get("derived") is None
                ],
            )

    def computed(engine: PhysicalEngine, dt: float, step: int) -> dict[str, dict[str, float | int]]:
        values = advance(engine, dt, step)
        if engine in bindings:
            generation_id, fields = bindings[engine]
            now = datetime.now(UTC)
            points = tuple(
                DataPoint(device, point, values[device][key], now)
                for device, point, key in fields
                if device in values and key in values[device]
            )
            if points:
                capture(DataBatch(generation_id, step, now, points), "model")
        return values

    async def sending(
        runtime: Runtime, generation: Any, batch: DataBatch | DeviceFrame, *args: Any, **kwargs: Any
    ) -> str:
        if isinstance(batch, DeviceFrame):
            # 设备帧共用源时标，按列原样保留全部点名与值，不展开逐点对象。
            key = sha256(batch.device_id.encode()).hexdigest()
            enqueue(
                f"{batch.source_id}-frame-{key}.jsonl",
                {
                    "generation_id": batch.source_id,
                    "sequence": batch.sequence,
                    "produced_at": batch.produced_at.isoformat(),
                    "probe": "delivery",
                    "device_id": batch.device_id,
                    "names": batch.names,
                    "values": batch.values,
                },
            )
        else:
            capture(batch, "delivery")
        if not isinstance(batch, DeviceFrame):
            return await deliver(runtime, generation, batch, *args, **kwargs)
        # 交接时标与返回结果分列。返回成功不能代替客户端实际读回。
        started = time.time_ns()
        status = "INTERRUPTED"
        try:
            status = await deliver(runtime, generation, batch, *args, **kwargs)
            return status
        finally:
            enqueue(
                f"{batch.source_id}-gateway.jsonl",
                {
                    "probe": "gateway",
                    "generation_id": batch.source_id,
                    "device_id": batch.device_id,
                    "sequence": batch.sequence,
                    "produced_at": batch.produced_at.isoformat(),
                    "started_ns": started,
                    "returned_ns": time.time_ns(),
                    "status": status,
                },
            )

    recorder.patches.enter_context(patch.object(Runtime, "_install_inputs", installing))
    recorder.patches.enter_context(patch.object(PhysicalEngine, "advance_state", computed))
    recorder.patches.enter_context(patch.object(Runtime, "_deliver", sending))

    return recorder


def observe_collector() -> CommandRecorder:
    """在可靠队列接纳后记录原帧。拒收与发布确认独立记录。"""
    from collector.infrastructure.adapters.outbound.publisher import (
        CollectorPublisher,
        _ResizableBatchQueue,
    )

    recorder = CommandRecorder(prefix="collector")
    put = _ResizableBatchQueue.put_nowait
    confirmed = CollectorPublisher._confirmed
    overflow = CollectorPublisher._overflow

    def enqueue(queue: Any, item: Any, confirmed: bool = False) -> None:
        put(queue, item, confirmed)
        if confirmed and item.device_id == "WTG_SIM01":
            recorder.submit(
                {
                    "event": "accepted",
                    "id": item.batch_id,
                    "at": item.sample_time,
                    "payload": item.payload.hex(),
                    "route": item.route,
                },
                "collector.jsonl",
            )

    def ack(publisher: Any, batch: Any, seconds: float) -> None:
        confirmed(publisher, batch, seconds)
        if batch.device_id == "WTG_SIM01":
            recorder.submit(
                {"event": "ack", "at": batch.sample_time, "id": batch.batch_id}, "collector.jsonl"
            )

    def rejected(publisher: Any, lane: str) -> None:
        overflow(publisher, lane)
        if lane == "reliable":
            recorder.submit({"event": "overflow", "ns": time.time_ns()}, "collector.jsonl")

    for target, name, hook in (
        (_ResizableBatchQueue, "put_nowait", enqueue),
        (CollectorPublisher, "_confirmed", ack),
        (CollectorPublisher, "_overflow", rejected),
    ):
        recorder.patches.enter_context(patch.object(target, name, hook))
    return recorder


def observe_gateway() -> CommandRecorder:
    """只读记录 G2 批读返回、实际安装和快速寄存器读使用的快照。"""
    from core.infrastructure.redis_reader import RedisReader
    from industrial_gateway.infrastructure.adapters.inbound.modbus.server import DeviceModbusServer
    from industrial_gateway.infrastructure.redis_input import SimulationInput

    recorder = CommandRecorder(prefix="g2")
    mget = RedisReader.mget
    apply = SimulationInput.apply
    read = DeviceModbusServer._read_registers
    returned: dict[int, int] = {}
    installed: dict[int, dict[str, Any]] = {}

    async def fetched(reader: Any, keys: tuple[str, ...]) -> list[bytes | None]:
        rows = await mget(reader, keys)
        returned[id(reader)] = time.time_ns()
        return rows

    def install(instance: Any, name: str, data: bytes | None, now: Any, started: float) -> None:
        previous = instance.last.get(name)
        key = id(instance.runtime.instances[name].store)
        try:
            apply(instance, name, data, now, started)
        except Exception:
            installed.pop(key, None)
            raise
        if data is None:
            installed.pop(key, None)
        elif previous != instance.last.get(name):
            owner, sequence, stamp = instance.last[name]
            entry = {
                "server": name,
                "port": getattr(instance.runtime.instances[name].protocol_server, "_port", None),
                "owner": owner,
                "sequence": sequence,
                "source": stamp,
                "read_ns": returned[id(instance.reader)],
                "apply_ns": time.time_ns(),
            }
            installed[key] = entry
            recorder.submit(entry, "installed.jsonl")

    def registers(server: Any, unit: int, function: int, address: int, count: int) -> bytes | None:
        start = time.time_ns()
        value = read(server, unit, function, address, count)
        if value is not None and function == 4:
            recorder.submit(
                {
                    **installed.get(id(server._store), {}),
                    "request_ns": start,
                    "response_ns": time.time_ns(),
                    "unit": unit,
                    "port": server._port,
                    "address": address,
                    "count": count,
                    "payload": value.hex(),
                },
                "registers.jsonl",
            )
        return value

    for target, name, hook in (
        (SimulationInput, "apply", install),
        (RedisReader, "mget", fetched),
        (DeviceModbusServer, "_read_registers", registers),
    ):
        recorder.patches.enter_context(patch.object(target, name, hook))
    return recorder


if __name__ == "__main__":
    with ExitStack() as cleanup:
        if sys.argv[-1] == "gateway":
            cleanup.callback(observe_gateway().close)
        elif sys.argv[-1] == "collector":
            cleanup.callback(observe_collector().close)
        elif sys.argv[-1] == "commander":
            cleanup.callback(observe_commands().close)
        elif sys.argv[-1] == "data-generator":
            cleanup.callback(observe_generator().close)
        else:
            raise ValueError("unsupported observation target")
        runpy.run_module("windhub_entrypoint", run_name="__main__", alter_sys=True)
