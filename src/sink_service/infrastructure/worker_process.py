"""Sink data-plane child entrypoint: one event loop and one protocol owner per role."""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import os
import time
from dataclasses import replace
from multiprocessing.connection import Connection
from pathlib import Path
from typing import Any

import nats

from contracts import configuration_pb2 as configuration
from contracts.scalar_codec import decode_scalar
from core.configuration.semantic_archive import SemanticBindingArchive
from core.infrastructure.control_archive import start_timing
from core.infrastructure.process_gc import freeze_startup_objects
from core.infrastructure.runtime_config import CurrentRuntimeConfig
from sink_service.application.history_buffer import Budget
from sink_service.application.metrics_snapshot import DeliveryMetricSampler
from sink_service.application.output_quota import OutputQuota
from sink_service.infrastructure.adapters.outbound.kafka_pool import SharedKafkaOutput
from sink_service.infrastructure.adapters.outbound.realtime_adapters import KafkaOutput
from sink_service.infrastructure.history_snapshot import HistorySnapshot
from sink_service.infrastructure.quota_config import worker_output_quota
from sink_service.infrastructure.realtime_runtime import CurrentSinkRealtime
from sink_service.infrastructure.reliable_runtime import (
    CurrentReliableDeliveryRuntime,
    _historical_readable_points,
)
from sink_service.infrastructure.runtime_config import RuntimeSinkPlan, routing_digest, sink_plan

_LOG = logging.getLogger(__name__)
MAX_IPC_FRAME_BYTES = 65536


def _send(connection: Connection, payload: dict[str, Any]) -> None:
    raw = json.dumps(payload, separators=(",", ":"), allow_nan=False).encode("utf-8")
    if len(raw) > MAX_IPC_FRAME_BYTES:
        raise ValueError("Sink IPC response exceeds bounded frame size")
    connection.send_bytes(raw)


def _recv(connection: Connection) -> dict[str, Any]:
    raw = connection.recv_bytes(MAX_IPC_FRAME_BYTES)
    value = json.loads(raw)
    if not isinstance(value, dict):
        raise ValueError("Sink IPC command must be an object")
    return value


class SinkDataWorker:
    """Only this OS process creates and closes its data-plane resources."""

    def __init__(
        self,
        source: CurrentRuntimeConfig,
        role: str,
        initially_stopped: frozenset[str] = frozenset(),
    ) -> None:
        if role not in ("realtime", "reliable"):
            raise ValueError("unsupported Sink worker role")
        self.role = role
        self.plan: RuntimeSinkPlan = sink_plan(source)
        self._source = source
        self._stopped: set[str] = set(initially_stopped)
        self._realtime: CurrentSinkRealtime | None = None
        self._reliable: dict[str, CurrentReliableDeliveryRuntime] = {}
        self._producers: dict[str, KafkaOutput] = {}
        self._handoff_closes: set[asyncio.Task[None]] = set()
        self._reliable_quota: OutputQuota | None = None
        self._started = False
        self.handoff_count = 0
        self._shutdown_failed = False
        self._metric_sampler = DeliveryMetricSampler(
            window_ms=int(self.plan.service_settings["metrics_window_ms"])
        )
        if role == "realtime":
            self._realtime = CurrentSinkRealtime(source)
            return

        dto = source.config.sink
        archive = SemanticBindingArchive(
            Path(os.environ.get("WIND_HUB_SINK_SEMANTICS_DIR", "/app/data/sink/semantics"))
        )
        devices = {device.device_id: device for device in dto.devices}
        tables = {table.table_name: table for table in dto.point_tables}
        targets = {target.id: target for target in dto.targets}
        for device in devices.values():
            table = tables.get(device.point_table_name)
            if table is None:
                raise ValueError("Sink Device has no immutable PointTable")
            archive.pin(device, table)
        pooled: dict[str, SharedKafkaOutput] = {}
        quota = worker_output_quota(self.plan, dto.targets, "reliable")
        self._reliable_quota = quota
        for task in self.plan.deliveries:
            if not task.enabled or task.mode != "reliable":
                continue
            target = targets.get(task.sink_id)
            if target is None:
                raise ValueError("Reliable Sink target does not exist")
            points: dict[str, frozenset[str]] = {}
            for device in devices.values():
                if (
                    device.group != task.device_group
                    or not device.enabled
                    or device.model_id != task.model_id
                ):
                    continue
                table = tables.get(device.point_table_name)
                if table is None:
                    raise ValueError("Reliable source PointTable missing")
                full_table = _historical_readable_points(table)
                selected = frozenset(
                    point.point_name
                    for point in table.points
                    if point.point_name in full_table
                    and (task.point_group == "all" or task.point_group in point.point_groups)
                )
                if not selected:
                    raise ValueError("Reliable Device PointGroup is empty")
                points[device.device_id] = selected
            if not points:
                raise ValueError("Reliable Delivery has no eligible Devices")
            runtime = CurrentReliableDeliveryRuntime(
                source=self.plan,
                delivery=task,
                target=target,
                points_by_device=points,
                layouts=task.layouts(dto),
                archive=archive,
            )
            shared = pooled.get(task.sink_id)
            if shared is None:
                if isinstance(runtime._adapter, KafkaOutput):
                    self._producers[task.sink_id] = runtime._adapter
                shared = SharedKafkaOutput(runtime._adapter, quota=quota, sink_id=task.sink_id)
                pooled[task.sink_id] = shared
            runtime._adapter = shared.handle()
            runtime.output_quota = quota
            self._reliable[task.delivery_id] = runtime
        self._total_demand = sum(r.demand for r in self._reliable.values())
        scope = routing_digest(dto)
        for r in self._reliable.values():
            r.scope = scope
            r.buffer.budget = Budget.allocate(
                self.plan.service_settings, r.demand, self._total_demand
            )

    async def start(self) -> None:
        opened: list[CurrentReliableDeliveryRuntime] = []
        try:
            if self._realtime is not None:
                await self._realtime.start(frozenset(self._stopped))
            else:
                for delivery_id, runtime in self._reliable.items():
                    if delivery_id in self._stopped:
                        continue
                    await runtime.start()
                    opened.append(runtime)
        except BaseException:
            for runtime in reversed(opened):
                await asyncio.shield(runtime.stop())
            raise
        self._started = True

    async def drain_reliable(
        self, marker: Path, deadline: float, *, normal_stop: bool = True
    ) -> None:
        """同时停拉，按任务冻结未发记录；任何未决写入继续阻止干净退出。"""
        now = time.monotonic()
        freeze_at = deadline - min(1.0, max(0.0, deadline - now) / 2)
        for r in self._reliable.values():
            r._drain_until = min(freeze_at, now + r.buffer.budget.drain_ms / 1000)
            producer = self._producers.get(r._definition.sink_id)
            if producer is not None:
                producer.freeze_submissions(r._drain_until)
                if self._reliable_quota is not None:
                    self._reliable_quota.freeze_submissions(r._definition.sink_id, r._drain_until)
            r._stop.set()
            r._wake.set()

        async def persist(runtime: CurrentReliableDeliveryRuntime) -> bool:
            task = runtime._task
            if task is not None and not task.done():
                await asyncio.wait(
                    {task}, timeout=max(0.0, runtime._drain_until - time.monotonic())
                )
                # 来源和预读会改变待保存集合；原生写卡住时则可提前保存其余队列。
                if not task.done() and (runtime._consuming or runtime._prefetching):
                    await asyncio.wait({task}, timeout=max(0.0, freeze_at - time.monotonic()))
            if (
                task is not None
                and not task.done()
                and isinstance(runtime, CurrentReliableDeliveryRuntime)
                and runtime.replay_unconfirmed
            ):
                await asyncio.wait(
                    {task}, timeout=min(0.15, max(0.0, freeze_at - time.monotonic()))
                )
            if time.monotonic() >= deadline:
                return False
            return await runtime.save_remaining(deadline, normal_stop=normal_stop)

        saved = await asyncio.gather(*(persist(r) for r in self._reliable.values()))
        transferred = sum(
            r.handoff_count
            for r in self._reliable.values()
            if isinstance(r, CurrentReliableDeliveryRuntime)
        )
        # 仅正常停机可走交接。未纳入快照的任务必须先正常退出。
        if (
            transferred
            and all(saved)
            and all(
                r._task is None or r._task.done() or r.handoff_count
                for r in self._reliable.values()
            )
        ):
            self.handoff_count = transferred
            # 仅在所有未决责任均已持久化后关闭原生入口，禁止降格为干净退出。
            closing = {
                asyncio.create_task(p.close_after_handoff()) for p in self._producers.values()
            }
            if closing:
                remaining = max(0.0, deadline - time.monotonic())
                done, pending_close = await asyncio.wait(closing, timeout=remaining * 0.8)
                self._handoff_closes = pending_close
                for task in done:
                    if task.exception() is not None:
                        _LOG.error("Producer handoff close failed: %s", task.exception())
                if pending_close:
                    _LOG.warning(
                        "Handoff retains %d producer close operations until exit",
                        len(pending_close),
                    )
            _LOG.warning("Reliable snapshot contains %d unconfirmed records", transferred)
            return
        tasks = {r._task for r in self._reliable.values() if r._task is not None}
        if tasks:
            _, pending = await asyncio.wait(tasks, timeout=max(0.0, deadline - time.monotonic()))
            if pending:
                self._shutdown_failed = True
                _LOG.error(
                    "Reliable shutdown pending_tasks=%d active_permits=%d confirmation_groups=%d",
                    len(pending),
                    self._reliable_quota.in_flight if self._reliable_quota else 0,
                    sum(p.pending_confirmation_groups for p in self._producers.values()),
                )
                for key, runtime in self._reliable.items():
                    if runtime._task in pending:
                        _LOG.error(
                            "Reliable shutdown pending delivery=%s consuming=%s prefetching=%s "
                            "adapter_called=%s flight=%d history=%d current=%d",
                            key,
                            runtime._consuming,
                            runtime._prefetching,
                            runtime._submitted,
                            len(runtime.buffer.flight),
                            len(runtime.buffer.history),
                            len(runtime.buffer.current),
                        )
                raise RuntimeError("UNSETTLED: reliable tasks have not stopped")
        await self.stop()
        if not all(saved):
            self._shutdown_failed = True
            raise RuntimeError("history snapshot incomplete")

    def set_budget(self, settings: dict[str, int]) -> None:
        """先核实所有任务，任何一项缩容失败均不更新。"""
        budgets = {
            key: Budget.allocate(
                {**self.plan.service_settings, **settings}, r.demand, self._total_demand
            )
            for key, r in self._reliable.items()
        }
        for key, r in self._reliable.items():
            budget = budgets[key]
            r.buffer.check_resize(budget)
            if r.target_binding:
                directory, service = r.target_binding
                path = HistorySnapshot.location(directory, service + "/" + key)
                if HistorySnapshot.occupied(path) > budget.disk:
                    raise ValueError("快照超过新容量")
        for key, r in self._reliable.items():
            r.buffer.budget = budgets[key]
            r._reliable.update(settings)
            if r.snapshot:
                r.snapshot.limit = budgets[key].disk
        self.plan.service_settings.update(settings)

    async def stop(self) -> None:
        failures: list[Exception] = []
        if self._realtime is not None:
            try:
                await asyncio.shield(self._realtime.stop())
            except Exception as exc:
                failures.append(exc)
        # 所有可靠消费域先停止拉取，再等待各自结算；共享 Producer 由最后一个引用关闭。
        drains = [runtime.stop() for runtime in self._reliable.values()]
        if drains:
            results = await asyncio.shield(asyncio.gather(*drains, return_exceptions=True))
            for result in results:
                if isinstance(result, asyncio.CancelledError):
                    raise result
                if isinstance(result, Exception):
                    failures.append(result)
        # A cancelled native Kafka Future is UNKNOWN, not an ACK. Do not let
        # the supervisor recycle this worker as a confirmed clean release.
        quota = self._realtime._quota if self._realtime is not None else self._reliable_quota
        if quota is not None:
            try:
                await quota.require_safe_shutdown()
            except RuntimeError as exc:
                failures.append(exc)
        if failures:
            self._shutdown_failed = True
            raise ExceptionGroup("Sink worker could not close its I/O", failures)
        self._started = False
        self._shutdown_failed = False

    def state(self, delivery_id: str) -> str:
        task = next(
            (
                item
                for item in self.plan.deliveries
                if item.delivery_id == delivery_id and item.mode == self.role
            ),
            None,
        )
        if task is None:
            return "STOPPED"
        quota = self._realtime._quota if self._realtime is not None else self._reliable_quota
        if self._shutdown_failed:
            return "FAILED"
        if (not self._started or delivery_id in self._stopped) and (
            quota is not None and quota.unsettled_for_sink(task.sink_id)
        ):
            return "STOPPING"
        if not self._started or delivery_id in self._stopped:
            return "STOPPED"
        if self._realtime is not None:
            return self._realtime.delivery_state(delivery_id)
        runtime = self._reliable.get(delivery_id)
        if runtime is None:
            return "STOPPED"
        source_task = runtime._task
        if source_task is None or source_task.done():
            return "FAILED"
        return (
            "DEGRADED"
            if runtime.last_error
            or runtime._writer_error
            or runtime._snapshot_error
            or runtime._starvation_alarm
            or runtime._capacity_alarm
            else "RUNNING"
        )

    def status(self) -> dict[str, Any]:
        items = {
            task.delivery_id: {
                "state": self.state(task.delivery_id),
                "error": (
                    self._realtime.delivery_error(task.delivery_id)
                    if self._realtime is not None
                    else (
                        self._reliable[task.delivery_id].last_error
                        or self._reliable[task.delivery_id]._writer_error
                        or self._reliable[task.delivery_id]._snapshot_error
                        or self._reliable[task.delivery_id]._starvation_alarm
                        or self._reliable[task.delivery_id]._capacity_alarm
                    )
                )
                if task.enabled
                else "",
            }
            for task in self.plan.deliveries
            if task.mode == self.role
        }
        return {"generation": self.plan.config_hash, "deliveries": items}

    def metrics(self) -> dict[str, dict[str, float | int | str]]:
        result = self._metric_sampler.snapshot()
        if not self._reliable:
            return result
        stamp = time.time()

        def report(name: str, value: float, unit: str) -> None:
            result["history." + name] = {
                "value": value,
                "unit": unit,
                "window_ms": 0,
                "sampled_at": stamp,
            }

        buffers = [r.buffer for r in self._reliable.values()]
        for field in ("buffer_max_bytes", "snapshot_max_bytes", "buffer_seconds"):
            report(
                field,
                self.plan.service_settings[field],
                "bytes" if field.endswith("bytes") else "s",
            )
        report("used_bytes", sum(b.used for b in buffers), "bytes")
        report("pending", sum(len(b) for b in buffers), "count")
        report("replayed", sum(b.replayed for b in buffers), "count")
        report(
            "snapshot_admitted", sum(r.snapshot_admitted for r in self._reliable.values()), "count"
        )
        report(
            "snapshot_confirmed",
            sum(r.snapshot_confirmed for r in self._reliable.values()),
            "count",
        )
        for reason in ("inflight", "expired", "overflow", "oversize", "unknown"):
            report(reason, sum(b.loss[reason] for b in buffers), "count")
        active = [r for key, r in self._reliable.items() if key not in self._stopped]
        if active and all(r.buffer.mean_bytes for r in active):
            cover = min(
                min(r.buffer.budget.count, r.buffer.budget.memory / r.buffer.mean_bytes) / r.demand
                for r in active
            )
            report(
                "coverage_seconds", min(cover, self.plan.service_settings["buffer_seconds"]), "s"
            )
        return result

    def diagnose(self, delivery_id: str) -> dict[str, Any]:
        """Observe existing transport resources; never send test writes or ACK."""
        details: dict[str, Any] = {}
        if self._realtime is not None:
            source_ok = self._realtime._ingress.connected
            details["source_nats"] = {
                "status": "PASS" if source_ok else "FAIL",
                "detail": "NATS Core current connection state",
            }
            for item in self.plan.deliveries:
                if item.mode != self.role or (delivery_id and item.delivery_id != delivery_id):
                    continue
                details[f"delivery.{item.delivery_id}"] = {
                    "status": (
                        "FAIL"
                        if self.state(item.delivery_id) in ("FAILED", "DEGRADED")
                        else "NOT_RUN"
                    ),
                    "detail": f"observed scheduler state: {self.state(item.delivery_id)}",
                }
        else:
            for item in self.plan.deliveries:
                if item.mode != self.role or (delivery_id and item.delivery_id != delivery_id):
                    continue
                runtime = self._reliable.get(item.delivery_id)
                if runtime is None:
                    continue
                connected = runtime._client is not None and runtime._client.is_connected
                bound = runtime._subscription is not None
                details[f"source_jetstream.{item.delivery_id}"] = {
                    "status": "PASS" if connected and bound else "FAIL",
                    "detail": "JetStream session and Durable binding observed",
                }
                details[f"target.{item.delivery_id}"] = {
                    "status": "NOT_RUN",
                    "detail": "Kafka Broker acknowledgment requires actual business I/O",
                }
        return details

    async def run_metrics(self) -> None:
        """Non-reentrant process-local measurement loop."""
        interval = self._metric_sampler.period_ms / 1000
        while self._started:
            await asyncio.sleep(interval)
            try:
                engines = self._realtime._engines if self._realtime is not None else self._reliable
                if self._realtime is None:
                    for runtime in self._reliable.values():
                        client = runtime._client
                        runtime._backlog = None
                        if client is None or not client.is_connected:
                            continue
                        try:
                            info = await asyncio.wait_for(
                                client.jetstream().consumer_info(
                                    runtime._nats["reliable_stream"],
                                    runtime._durable_id(runtime._definition.delivery_id),
                                ),
                                timeout=1.0,
                            )
                            runtime._backlog = info.num_pending + info.num_ack_pending
                            await runtime._check_capacity()
                        except Exception:
                            # No verified Broker snapshot: omit the gauge.
                            runtime._backlog = None
                self._metric_sampler.capture(engines, reliable=self.role == "reliable")
            except Exception as exc:
                _LOG.warning("Sink %s metrics snapshot unavailable: %s", self.role, exc)

    async def set_delivery(self, delivery_id: str, *, start: bool) -> str:
        task = next(
            (
                value
                for value in self.plan.deliveries
                if value.delivery_id == delivery_id and value.mode == self.role
            ),
            None,
        )
        if task is None:
            raise LookupError("unknown Sink Delivery")
        if not task.enabled:
            raise ValueError("Delivery is disabled in Configuration")
        if self._realtime is not None:
            if start:
                await self._realtime.start_delivery(delivery_id)
            else:
                await self._realtime.stop_delivery(delivery_id)
        else:
            runtime = self._reliable[delivery_id]
            if start and delivery_id in self._stopped:
                await runtime.start()
            elif not start and delivery_id not in self._stopped:
                await asyncio.shield(runtime.stop())
        if start:
            self._stopped.discard(delivery_id)
        else:
            self._stopped.add(delivery_id)
        return self.state(delivery_id)

    def repin_hash(self, new_hash: str) -> None:
        if len(new_hash) != 64 or any(c not in "0123456789abcdef" for c in new_hash):
            raise ValueError("invalid global configuration Hash")
        self.plan = replace(self.plan, config_hash=new_hash)
        for runtime in self._reliable.values():
            runtime._config_hash = new_hash


async def _worker_loop(
    connection: Connection,
    role: str,
    config_bytes: bytes,
    config_hash: str,
    initially_stopped: tuple[str, ...],
    marker_paths: tuple[str, ...],
) -> int:
    response = configuration.ServiceRuntimeConfigResponse.FromString(config_bytes)
    source = CurrentRuntimeConfig(config_hash=config_hash, config=response)
    worker = SinkDataWorker(source, role, frozenset(initially_stopped))
    timing = start_timing("SINK") if role == "realtime" else None
    try:
        marker = Path(marker_paths[0]) if marker_paths and role == "reliable" else None
        if marker:
            for runtime in worker._reliable.values():
                runtime.target_binding = (marker.parent, worker.plan.service_id)
        await worker.start()
        metric_task = asyncio.create_task(worker.run_metrics(), name=f"sink-metrics:{role}")
        metric_rows: list[tuple[str, dict[str, float | int | str]]] = []
        _send(connection, {"type": "READY", "role": role, **worker.status()})
        while True:
            try:
                request = await asyncio.to_thread(_recv, connection)
            except EOFError:
                break
            request_id = str(request.get("request_id", ""))
            command = request.get("command")
            if not request_id or len(request_id) > 128:
                raise ValueError("Sink IPC request_id missing or too long")
            try:
                if request.get("generation") != worker.plan.config_hash:
                    raise RuntimeError("stale Sink IPC generation")
                if command == "STATUS":
                    result = worker.status()
                elif command == "DIAGNOSE":
                    result = {"stages": worker.diagnose(str(request.get("delivery_id", "")))}
                elif command == "METRICS":
                    offset = request.get("offset", 0)
                    if offset == 0:
                        metric_rows = sorted(worker.metrics().items())
                    if type(offset) is not int or not 0 <= offset <= len(metric_rows):
                        raise ValueError("invalid Sink metric IPC cursor")
                    page = metric_rows[offset : offset + 32]
                    more = offset + len(page) < len(metric_rows)
                    result = {
                        "metrics": dict(page),
                        "next_offset": offset + len(page) if more else 0,
                    }
                    if not more:
                        metric_rows.clear()
                elif command in ("START", "STOP"):
                    delivery_id = str(request.get("delivery_id", ""))
                    state = await worker.set_delivery(delivery_id, start=command == "START")
                    result = {"actual_state": state, **worker.status()}
                elif command == "REPIN":
                    if "budget" in request:
                        worker.set_budget(request["budget"])
                    worker.repin_hash(str(request.get("new_hash", "")))
                    metric_rows.clear()
                    result = worker.status()
                elif command == "SHUTDOWN":
                    if marker:
                        await worker.drain_reliable(
                            marker,
                            float(request["drain_until"]),
                            normal_stop=request.get("normal_stop") is True,
                        )
                    else:
                        await worker.stop()
                    _send(
                        connection,
                        {
                            "request_id": request_id,
                            "ok": True,
                            "unconfirmed_snapshot": worker.handoff_count,
                        },
                    )
                    return worker.handoff_count
                else:
                    raise ValueError("unknown Sink IPC command")
                _send(connection, {"request_id": request_id, "ok": True, **result})
            except Exception as exc:
                if command == "SHUTDOWN":
                    # 主进程收到失败后可能回收子进程，必须先记录完整叶异常。
                    _LOG.exception("Sink %s shutdown failed before release", role)
                _send(
                    connection,
                    {
                        "request_id": request_id,
                        "ok": False,
                        "error": str(exc)[:1024],
                        "error_type": type(exc).__name__,
                    },
                )
                if command == "SHUTDOWN":
                    # A failed shutdown must not become a clean exit after EOF.
                    # The outer entrypoint emits FAILED and exits nonzero.
                    raise
    finally:
        if "metric_task" in locals():
            metric_task.cancel()
            await asyncio.gather(metric_task, return_exceptions=True)
        try:
            if worker._started and not worker._shutdown_failed and not worker.handoff_count:
                await worker.stop()
        finally:
            if timing:
                await timing.close()
    return 0


def _write_clean_exit_receipt(marker_paths: tuple[str, ...]) -> None:
    """Persist native-I/O settlement evidence before clean worker OS exit."""
    if not marker_paths:
        return
    stat = Path(f"/proc/{os.getpid()}/stat").read_text(encoding="utf-8")
    worker_start = stat.rsplit(")", 1)[1].strip().split()[19]
    records: list[tuple[Path, dict[str, Any]]] = []
    for name in marker_paths:
        path = Path(name)
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(fd, "r", encoding="utf-8") as source:
            record = json.load(source)
        if (
            not isinstance(record, dict)
            or record.get("version") != 1
            or record.get("phase") != "active"
            or record.get("worker_pid") != os.getpid()
            or record.get("worker_start") != worker_start
        ):
            raise RuntimeError("Sink owner record does not match the clean worker")
        records.append((path, record))
    for path, record in records:
        record["phase"] = "clean"
        fd = os.open(path, os.O_WRONLY | os.O_TRUNC | os.O_NOFOLLOW)
        with os.fdopen(fd, "w", encoding="utf-8") as output:
            output.write(json.dumps(record, separators=(",", ":"), sort_keys=True) + "\n")
            output.flush()
            os.fsync(output.fileno())
    directory_fd = os.open(Path(marker_paths[0]).parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(directory_fd)
    finally:
        os.close(directory_fd)


async def _gateway_ready(host: str, port: int, gateway_id: str) -> None:
    """使用 Sink 现有只读权限确认目标实例已运行。不得提前申请输出租约。"""
    import grpc

    from contracts import common_pb2 as common
    from contracts import industrial_gateway_pb2_grpc as rpc

    token = os.environ.get("WIND_HUB_GATEWAY_SINK_TOKEN", "")
    metadata = (("authorization", f"Bearer {token}"),) if token else ()
    async with grpc.aio.insecure_channel(f"{host}:{port}") as channel:
        client = rpc.IndustrialGatewayServiceStub(channel)
        while True:
            try:
                result = await client.GetGateway(
                    common.ObjectId(id=gateway_id),
                    metadata=metadata,
                    timeout=1,
                    wait_for_ready=True,
                )
            except grpc.aio.AioRpcError as exc:
                if exc.code() not in (
                    grpc.StatusCode.UNAVAILABLE,
                    grpc.StatusCode.DEADLINE_EXCEEDED,
                    grpc.StatusCode.NOT_FOUND,
                ):
                    raise
            else:
                status = result.gateway
                if status.gateway_id != gateway_id:
                    raise ValueError("G1 实例身份不匹配")
                if status.actual_state == "RUNNING" and status.revision:
                    return
            await asyncio.sleep(0.2)


async def _preflight_dependencies(
    role: str,
    config_bytes: bytes,
    config_hash: str,
    initially_stopped: tuple[str, ...],
) -> None:
    """Read-only dependency discovery before any physical ownership is activated."""
    response = configuration.ServiceRuntimeConfigResponse.FromString(config_bytes)
    source = CurrentRuntimeConfig(config_hash=config_hash, config=response)
    plan = sink_plan(source)
    if role == "realtime":
        active = {
            d.sink_id
            for d in plan.deliveries
            if d.enabled
            and d.mode == "realtime"
            and d.delivery_id not in initially_stopped
            and d.target_type == "gateway"
        }

        async with asyncio.timeout(12):
            async with asyncio.TaskGroup() as checks:
                for t in response.sink.targets:
                    if t.id in active:
                        params = {p.column: decode_scalar(p.value) for p in t.target_parameters}
                        checks.create_task(
                            _gateway_ready(t.hostname or t.ip, t.port, str(params["gateway_id"]))
                        )
        return
    if role != "reliable":
        raise ValueError("unknown Sink role")
    if not any(
        task.enabled and task.mode == "reliable" and task.delivery_id not in initially_stopped
        for task in plan.deliveries
    ):
        return
    settings = plan.service_settings
    required = (str(settings["reliable_stream"]),)
    deadline = time.monotonic() + 15.0
    last_error = "JetStream unavailable"
    while time.monotonic() < deadline:
        client = None
        dependency = "JetStream"
        try:
            client = await asyncio.wait_for(
                nats.connect(
                    servers=[f"nats://{plan.broker_address}"],
                    allow_reconnect=False,
                    connect_timeout=1.0,
                ),
                timeout=2.0,
            )
            jetstream = client.jetstream()
            for name in required:
                await asyncio.wait_for(jetstream.stream_info(name), timeout=2.0)
            return
        except Exception as exc:
            # An absent stream is provisioning-not-ready, not proof of unsafe I/O.
            last_error = f"{dependency}:{type(exc).__name__}"
        finally:
            if client is not None:
                await client.close()
        await asyncio.sleep(min(0.5, max(0.0, deadline - time.monotonic())))
    raise RuntimeError(f"Sink reliable preflight timed out: {last_error}")


def sink_worker_entry(
    connection: Connection,
    role: str,
    config_bytes: bytes,
    config_hash: str,
    initially_stopped: tuple[str, ...],
    activation_gate: Any,
    marker_paths: tuple[str, ...],
) -> None:
    """Wait for a durable PID-owned reservation before opening native I/O."""
    freeze_startup_objects()
    logging.basicConfig(level=logging.INFO)
    try:
        asyncio.run(_preflight_dependencies(role, config_bytes, config_hash, initially_stopped))
        _send(connection, {"type": "PREPARED", "role": role, "generation": config_hash})
        if not activation_gate.wait(timeout=30.0):
            raise RuntimeError("Sink worker activation was not durably authorized")
        transferred = asyncio.run(
            _worker_loop(
                connection, role, config_bytes, config_hash, initially_stopped, marker_paths
            )
        )
        if transferred:
            # 没有 Broker 回执，严禁写 clean 收据。仅活着的主进程凭关联应答和 join 交接。
            return
        # _worker_loop can return only after its finally block has safely
        # stopped all native I/O. A new Main can trust this durable receipt
        # only after both the former Main and this worker PID have terminated.
        try:
            _write_clean_exit_receipt(marker_paths)
        except (OSError, RuntimeError, ValueError, IndexError):
            _LOG.error("Sink %s clean exit receipt could not be persisted", role)
            raise
    except BaseException as exc:
        _LOG.exception("Sink %s worker stopped without confirmed clean shutdown", role)
        with contextlib.suppress(OSError, EOFError):
            _send(connection, {"type": "FAILED", "role": role, "error": str(exc)[:1024]})
        raise
    finally:
        connection.close()
