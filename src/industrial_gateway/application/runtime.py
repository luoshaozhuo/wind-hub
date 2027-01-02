"""Gateway Application coordination for listeners, sources and configuration changes."""

from __future__ import annotations

import asyncio
import json
import logging
import math
import struct
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from time import time_ns
from uuid import uuid4
from weakref import WeakValueDictionary

from industrial_gateway.application.forwarding import ForwardRecord, ForwardState
from industrial_gateway.application.ports.runtime import (
    ExecutionCheck,
    ForwarderFactory,
    ForwarderPort,
    GatewayObservabilityPort,
    ListenerFactory,
    ProtocolListenerPort,
    ResolvedGatewayPort,
    ResolvedServerPort,
)
from industrial_gateway.application.simulation import (
    SimulationCommand,
    SimulationInputRejectedError,
    SimulationOutcome,
)
from industrial_gateway.application.variable_store import (
    Scalar,
    VariableStore,
)
from industrial_gateway.domain.entities.server_lifecycle import (
    ActualState,
    DesiredState,
    ServerLifecycle,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class ApplicationResult:
    """One runtime configuration-apply outcome, independent of the gRPC wire."""

    object_id: str
    status: str
    error_code: str = ""
    message: str = ""


@dataclass(slots=True)
class GatewayInstance:
    config: ResolvedServerPort
    lifecycle: ServerLifecycle
    store: VariableStore
    protocol_server: ProtocolListenerPort | None
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)


class GatewayApplicationRuntime:
    """Owns all Gateway listeners and state; no implicit physical PLC connections."""

    def __init__(
        self,
        config: ResolvedGatewayPort,
        *,
        build_listener: ListenerFactory,
        build_forwarder: ForwarderFactory,
        observability: GatewayObservabilityPort,
    ) -> None:
        self.config = config
        self._build_listener = build_listener
        self._build_forwarder = build_forwarder
        self._process_service = config.service
        self.instances: dict[str, GatewayInstance] = {}
        self.disabled: set[str] = set()
        self.redis_targets: dict[str, frozenset[str]] = {}
        # A failed replacement must be retried even if its desired config matches.
        self._failed_reconfigurations: set[str] = set()
        self.observability = observability
        self.forwarders: dict[str, ForwarderPort] = {}
        for server_id, resolved in config.servers.items():
            control = resolved.settings.control
            if control.enabled and control.simulation is None:
                self.forwarders[server_id] = self._build_forwarder(
                    server_id, config, self._record_forward
                )
        # 管理操作串行化，单机启停仅占用本机实例锁。
        self._management_lock = asyncio.Lock()
        self._configuration_lock = asyncio.Lock()
        self._device_inputs: WeakValueDictionary[str, asyncio.Lock] = WeakValueDictionary()
        for server_id, resolved in config.servers.items():
            self.instances[server_id] = self._make_instance(server_id, resolved, config.revision)
        self._watchdog: asyncio.Task[None] | None = None
        self.protocol_input: Callable[[SimulationCommand], Awaitable[SimulationOutcome]] | None = (
            None
        )
        self.protocol_result: Callable[[SimulationCommand], Awaitable[SimulationOutcome]] | None = (
            None
        )
        self._closing = False

    @asynccontextmanager
    async def simulation_slot(self, instance: GatewayInstance) -> AsyncIterator[bool]:
        """同设备先排队，接纳时与配置切换互斥，提交期间只持有设备及实例锁。"""
        device = instance.config.settings.device_id
        async with self._device_inputs.setdefault(device, asyncio.Lock()):
            # 不持全局配置锁等单个监听器。配置切换按相反顺序收束实例，
            # 因此遇到切换必须先释放实例锁，再等切换结束并重新核验。
            while True:
                async with instance.lock:
                    if not self._configuration_lock.locked():
                        yield not self._closing
                        return
                async with self._configuration_lock:
                    pass

    async def _write_input(
        self,
        server_id: str,
        store: VariableStore,
        variable: str,
        raw: Scalar,
        revision: str,
        event_id: str,
    ) -> ExecutionCheck | None:
        """按设备点表还原工程值。旧监听器与过期输入均不得提交。"""
        instance = self.instances[server_id]
        deadline = datetime.now(UTC) + timedelta(
            milliseconds=instance.config.settings.control.target.request_timeout_ms
        )
        async with self.simulation_slot(instance) as accepting:
            if (
                not accepting
                or self.instances.get(server_id) is not instance
                or instance.store is not store
                or instance.lifecycle.status.actual.value != "RUNNING"
                or self.protocol_input is None
                or self.config.revision != revision
            ):
                raise RuntimeError("inactive protocol target")
            (mapping,) = [
                m for m in instance.config.settings.control.mappings if m.variable_id == variable
            ]
            settings = instance.config.settings
            spec = instance.config.variables[variable]
            value = raw
            if (
                isinstance(raw, int | float)
                and not isinstance(raw, bool)
                and (spec.scale != 1 or spec.offset != 0)
            ):
                value = float(raw) * spec.scale + spec.offset
                if not math.isfinite(value):
                    raise ValueError("non-finite device input")
            command = SimulationCommand(
                caller="device",
                gateway_id=server_id,
                device_id=settings.device_id,
                point_id=mapping.target_point_id,
                value=value,
                request_id=event_id,
                expected_revision=revision,
                expires_at=deadline,
            )
            if datetime.now(UTC) >= deadline:
                raise TimeoutError("device input expired in queue")
            outcome = await self.protocol_input(command)
            if (
                outcome.request_id == command.request_id
                and not outcome.accepted
                and outcome.state == "REJECTED"
                and outcome.error_code == "INPUT_REJECTED"
                and outcome.effective_step == 0
            ):
                raise SimulationInputRejectedError(outcome.message)
            if (
                not outcome.accepted
                or outcome.state != "ACCEPTED"
                or outcome.request_id != command.request_id
            ):
                raise RuntimeError("input acceptance not proved")
            query = self.protocol_result
            if instance.config.protocol != "iec104" or query is None:
                return None

        async def completed() -> bool:
            """仅在原设备、原代次和原执行身份下向本连接证明终止。"""
            remaining = (command.expires_at - datetime.now(UTC)).total_seconds()
            try:
                async with asyncio.timeout(max(0.0, remaining)):
                    while datetime.now(UTC) < command.expires_at:
                        result = await query(command)
                        if (
                            self.instances.get(server_id) is not instance
                            or self.config.revision != revision
                            or not outcome.generation_id
                            or result.request_id != command.request_id
                            or result.generation_id != outcome.generation_id
                        ):
                            return False
                        if result.state != "PENDING":
                            return result.accepted and result.state == "APPLIED"
                        await asyncio.sleep(0.01)
            except TimeoutError:
                logger.warning("IEC104 execution proof expired for %s", server_id)
            return False

        return completed

    def _record_forward(self, record: ForwardRecord) -> None:
        """Count each terminal forward transition and retain a bounded event."""
        self.observability.pending(
            record.gateway_id,
            self.forwarders[record.gateway_id].pending_for(record.gateway_id)
            if record.gateway_id in self.forwarders
            else 0,
        )
        if record.state is ForwardState.ACCEPTED:
            self.observability.record(record.gateway_id, "forward_accepted_total")
        elif record.state is ForwardState.UNKNOWN:
            self.observability.record(record.gateway_id, "forward_unknown_total")
        if record.state in {
            ForwardState.SUBMITTING,
            ForwardState.ACCEPTED,
            ForwardState.REJECTED,
            ForwardState.UNKNOWN,
            ForwardState.OVERLOADED,
        }:
            self.observability.event(
                record.gateway_id,
                (
                    f"forward {record.state.value}: {record.event_id}"
                    + (f" effective_step={record.effective_step}" if record.effective_step else "")
                    + (
                        f" reason={record.error.replace(chr(10), ' ').replace(chr(13), ' ')[:384]}"
                        if record.state is ForwardState.REJECTED and record.error
                        else ""
                    )
                ),
                severity=(
                    "WARNING"
                    if record.state in {ForwardState.UNKNOWN, ForwardState.OVERLOADED}
                    else "INFO"
                ),
                error_code=record.state.value,
            )

    def _make_instance(
        self,
        server_id: str,
        resolved: ResolvedServerPort,
        revision: str,
        previous: GatewayInstance | None = None,
    ) -> GatewayInstance:
        """Construct a listener and preserve compatible values on hot replacement."""
        types = {name: variable.data_type for name, variable in resolved.variables.items()}
        store = VariableStore(types, revision=revision)
        if previous is not None and (
            previous.config.settings.device_id == resolved.settings.device_id
        ):
            store.seed_from(previous.store)

        async def record_write(variable_id: str, value: Scalar) -> ExecutionCheck | None:
            event_id = uuid4().hex
            control = resolved.settings.control
            if control.enabled and control.simulation is None:
                # 网关采获时标只用于防止旧进程请求重放，不代表厂商发令时刻。
                event_id = f"gw-{time_ns()}-{event_id}"
            self.observability.record(server_id, "client_writes_total")
            # 同一任务可有多个写入点。保留请求标识，不在事件中暴露控制值。
            self.observability.event(
                server_id, f"variable={json.dumps(variable_id)} protocol write event {event_id}"
            )
            if not resolved.settings.control.enabled:
                self.observability.event(
                    server_id, f"forward DISABLED: {event_id}", error_code="CONTROL_DISABLED"
                )
                return None
            if resolved.settings.control.simulation is not None:
                return await self._write_input(
                    server_id, store, variable_id, value, self.config.revision, event_id
                )
            forwarder = self.forwarders.get(server_id)
            if forwarder is None:
                self.observability.event(
                    server_id,
                    f"forward UNAVAILABLE: {event_id} reason=control forwarder not ready",
                    severity="ERROR",
                    error_code="FORWARDER_UNAVAILABLE",
                )
                raise RuntimeError("Gateway control forwarder is unavailable")
            for mapping in resolved.settings.control.mappings:
                if mapping.variable_id == variable_id:
                    forwarded_value = value
                    if mapping.value_scale != 1.0:
                        forwarded_value = float(value) * mapping.value_scale
                        if not math.isfinite(forwarded_value):
                            self.observability.event(
                                server_id,
                                "scaled control value is not finite",
                                severity="ERROR",
                                error_code="CONTROL_SCALE_INVALID",
                            )
                            raise ValueError("scaled control value is not finite")
                        target = resolved.variables.get(mapping.target_point_id)
                        if target is not None and target.data_type == "float32":
                            try:
                                struct.pack(">f", forwarded_value)
                            except (OverflowError, struct.error) as exc:
                                self.observability.event(
                                    server_id,
                                    "scaled control exceeds target float32 range",
                                    severity="ERROR",
                                    error_code="CONTROL_SCALE_OUT_OF_RANGE",
                                )
                                raise ValueError("scaled control exceeds float32 range") from exc
                    accepted = forwarder.capture(
                        event_id=event_id,
                        gateway_id=server_id,
                        device_id=mapping.target_device_id or resolved.settings.device_id,
                        point_id=mapping.target_point_id,
                        value=forwarded_value,
                        revision=revision,
                    )
                    if not accepted:
                        raise RuntimeError("Gateway control forwarding queue rejected event")
                    break
            else:
                self.observability.event(
                    server_id, f"forward UNMAPPED: {event_id}", error_code="NO_CONTROL_MAPPING"
                )

            return None

        protocol_server = self._build_listener(server_id, resolved, store, record_write)
        return GatewayInstance(
            config=resolved,
            lifecycle=ServerLifecycle(DesiredState(resolved.settings.desired_state)),
            store=store,
            protocol_server=protocol_server,
        )

    async def reconfigure(
        self, new_config: ResolvedGatewayPort
    ) -> tuple[list[ApplicationResult], bool]:
        """Apply Server-level differences after disk commit; report partial failure."""
        async with self._management_lock, self._configuration_lock:
            # 即使只切换全局修订、复用原实例，也须等旧提交结束。新接纳已被阻止。
            for instance in self.instances.values():
                async with instance.lock:
                    pass  # 已接纳的输入收束后才能替换配置。
            restart = any(
                (
                    self._process_service.grpc != new_config.service.grpc,
                    self._process_service.metrics != new_config.service.metrics,
                )
            )
            results: list[ApplicationResult] = []
            all_ids = list(dict.fromkeys([*self.instances, *new_config.servers]))
            changed = [
                server_id
                for server_id in all_ids
                if server_id not in self.instances
                or server_id in self._failed_reconfigurations
                or new_config.servers.get(server_id) != self.instances[server_id].config
            ]
            errors: dict[str, Exception] = {}
            # Stop all affected listeners before starting replacements. This
            # permits two configured servers to exchange their listening ports.
            for server_id in changed:
                if server_id not in self.instances:
                    continue
                try:
                    await self.stop_server(server_id)
                except Exception as exc:
                    self._failed_reconfigurations.add(server_id)
                    logger.exception("Gateway old listener could not stop: %s", server_id)
                    errors[server_id] = exc

            for server_id in all_ids:
                previous = self.instances.get(server_id)
                updated = new_config.servers.get(server_id)
                if server_id not in changed:
                    results.append(ApplicationResult(object_id=server_id, status="UNCHANGED"))
                    continue
                if server_id in errors:
                    results.append(
                        ApplicationResult(
                            object_id=server_id,
                            status="FAILED",
                            error_code="RESOURCE_RELEASE_FAILED",
                            message=str(errors[server_id]),
                        )
                    )
                    continue
                try:
                    old_forwarder = self.forwarders.get(server_id)
                    if old_forwarder is not None:
                        await old_forwarder.stop()
                        self.forwarders.pop(server_id, None)
                    if updated is None:
                        self.instances.pop(server_id, None)
                        self._failed_reconfigurations.discard(server_id)
                        results.append(ApplicationResult(object_id=server_id, status="REMOVED"))
                        continue
                    replacement = self._make_instance(
                        server_id,
                        updated,
                        new_config.revision,
                        previous,
                    )
                    if (
                        updated.settings.control.enabled
                        and updated.settings.control.simulation is None
                    ):
                        forwarder = self._build_forwarder(
                            server_id, new_config, self._record_forward
                        )
                        try:
                            await forwarder.start()
                        except BaseException:
                            await forwarder.stop()
                            raise
                        self.forwarders[server_id] = forwarder
                    # Never expose an enabled control listener before its
                    # authenticated outbound forwarder is ready.
                    self.instances[server_id] = replacement
                    if replacement.lifecycle.status.desired is DesiredState.START:
                        await self.start_server(server_id)
                    self._failed_reconfigurations.discard(server_id)
                    results.append(ApplicationResult(object_id=server_id, status="APPLIED"))
                except Exception as exc:
                    self._failed_reconfigurations.add(server_id)
                    logger.exception("Gateway new listener failed to apply: %s", server_id)
                    # Keep the old configuration authoritative until a replacement
                    # has its listener and command forwarder fully established.
                    try:
                        installed = self.instances.get(server_id)
                        if installed is not None and installed is not previous:
                            await self.stop_server(server_id)
                        active_forwarder = self.forwarders.pop(server_id, None)
                        if active_forwarder is not None:
                            await active_forwarder.stop()
                        if previous is not None:
                            if (
                                previous.config.settings.control.enabled
                                and previous.config.settings.control.simulation is None
                            ):
                                old_forwarder = self._build_forwarder(
                                    server_id, self.config, self._record_forward
                                )
                                try:
                                    await old_forwarder.start()
                                except BaseException:
                                    await old_forwarder.stop()
                                    raise
                                self.forwarders[server_id] = old_forwarder
                            self.instances[server_id] = previous
                            if previous.config.settings.desired_state == "START":
                                await self.start_server(server_id)
                        else:
                            self.instances.pop(server_id, None)
                    except Exception:
                        # Rollback failure is a hard operational fault; do not
                        # claim an activated target revision or a healthy listener.
                        logger.exception("Gateway listener rollback failed: %s", server_id)
                    results.append(
                        ApplicationResult(
                            object_id=server_id,
                            status="FAILED",
                            error_code="RUNTIME_APPLY_FAILED",
                            message=str(exc),
                        )
                    )
            if not any(result.status == "FAILED" for result in results):
                self.config = new_config
            return results, restart

    @asynccontextmanager
    async def _listener_change(self, server_id: str, expected_revision: str) -> AsyncIterator[None]:
        """与重载互斥，避免单个网关停启时阻塞其他网关。"""
        async with self._management_lock:
            if expected_revision != self.config.revision:
                raise ValueError("stale gateway revision")
            if server_id not in self.instances:
                raise KeyError(server_id)
            yield

    def desired_state(self, name: str) -> str:
        """失源只暂停协议监听，管理面保留启用意图。"""
        instance = self.instances[name]
        if instance.store.source_deadlines:
            return "STOP" if name in self.disabled else "START"
        return instance.lifecycle.status.desired.value

    async def start_requested(self, server_id: str, expected_revision: str) -> None:
        """按指定修订启动监听。"""
        async with self._listener_change(server_id, expected_revision):
            self.disabled.discard(server_id)
            await self.start_server(server_id)

    async def stop_requested(self, server_id: str, expected_revision: str) -> None:
        """按指定修订停止监听。"""
        async with self._listener_change(server_id, expected_revision):
            self.disabled.add(server_id)
            await self.stop_server(server_id)

    async def watch_sources(self) -> None:
        """每台设备独立切换。读取阻塞时仍按绝对期限撤销监听。"""

        # 限制同刻恢复的监听数量，失源停服不占用恢复名额。
        starts = asyncio.Semaphore(8)

        async def switch(name: str, online: bool, expected: GatewayInstance) -> None:
            if self._closing:
                return
            try:
                if online:
                    async with starts:
                        if not self._closing and self.instances.get(name) is expected:
                            await self.start_server(name)
                elif self.instances.get(name) is expected:
                    await self.stop_server(name)
            except Exception:
                logger.exception("Gateway source transition failed: %s", name)

        tasks: dict[str, asyncio.Task[None]] = {}
        async with asyncio.TaskGroup() as group:
            while not self._closing:
                for name, instance in tuple(self.instances.items()):
                    if not instance.store.source_deadlines or (
                        name in tasks and not tasks[name].done()
                    ):
                        continue
                    online = name not in self.disabled and instance.store.source_available()
                    state = instance.lifecycle.status.actual
                    if (online and state in (ActualState.STOPPED, ActualState.FAILED)) or (
                        not online and state in (ActualState.RUNNING, ActualState.FAILED)
                    ):
                        tasks[name] = group.create_task(switch(name, online, instance))
                await asyncio.sleep(0.05)

    async def start(self) -> None:
        """Start configured listeners and reconcile failed START objects."""
        self._closing = False
        self.disabled.update(
            name
            for name, inst in self.instances.items()
            if inst.lifecycle.status.desired is DesiredState.STOP
        )
        started: list[ForwarderPort] = []
        try:
            for forwarder in self.forwarders.values():
                await forwarder.start()
                started.append(forwarder)
        except BaseException:
            for forwarder in reversed(started):
                await forwarder.stop()
            raise
        self.observability.start(lambda: tuple(self.instances))
        for server_id, instance in self.instances.items():
            if instance.lifecycle.status.desired is DesiredState.START:
                try:
                    await self.start_server(server_id)
                except Exception:
                    logger.exception("Gateway startup failed for %s", server_id)
        self._watchdog = asyncio.create_task(self._reconcile())

    async def _reconcile(self) -> None:
        # 每个监听器至多一个恢复任务。单机停启或恢复挂起不阻塞其他实例的巡检。
        pending: dict[str, asyncio.Task[None]] = {}
        async with asyncio.TaskGroup() as group:
            while not self._closing:
                await asyncio.sleep(2.0)
                pending = {key: task for key, task in pending.items() if not task.done()}
                for server_id, instance in tuple(self.instances.items()):
                    if instance.lock.locked() or server_id in pending:
                        continue
                    status = instance.lifecycle.status.actual
                    if status is ActualState.RUNNING:
                        if instance.protocol_server is None or instance.protocol_server.is_serving:
                            continue
                    elif not instance.lifecycle.can_recover:
                        continue
                    pending[server_id] = group.create_task(
                        self._check_listener(server_id, instance)
                    )

    async def _check_listener(self, server_id: str, instance: GatewayInstance) -> None:
        try:
            async with instance.lock:
                if self._closing or self.instances.get(server_id) is not instance:
                    return
                if (
                    instance.lifecycle.status.actual is ActualState.RUNNING
                    and instance.protocol_server is not None
                    and not instance.protocol_server.is_serving
                ):
                    instance.lifecycle.mark_failure("Protocol listener stopped unexpectedly")
                if not instance.lifecycle.can_recover:
                    return
            await self.start_server(server_id, recover=True)
        except Exception:
            logger.exception("Gateway recovery failed: %s", server_id)

    async def start_server(self, server_id: str, *, recover: bool = False) -> None:
        """Start a single listener, serializing start/stop and enforcing release."""
        instance = self.instances[server_id]
        async with instance.lock:
            if self._closing:
                raise RuntimeError("Gateway runtime is shutting down")
            if (
                instance.store.source_deadlines and server_id in self.disabled
            ) or not instance.store.source_available():
                return
            status = instance.lifecycle.status
            if status.actual in {ActualState.STARTING, ActualState.RUNNING}:
                return
            if instance.protocol_server is None:
                raise RuntimeError("unsupported protocol Server")
            if recover and not instance.lifecycle.can_recover:
                return
            if status.actual is ActualState.FAILED:
                try:
                    await instance.protocol_server.stop()
                except Exception:
                    logger.exception("Cannot safely release failed Server %s", server_id)
                    raise
                if recover:
                    instance.lifecycle.begin_recovery(resources_released=True)
                else:
                    instance.lifecycle.request_start(resources_released=True)
            else:
                instance.lifecycle.request_start()
            try:
                await instance.protocol_server.start()
            except Exception as exc:
                instance.lifecycle.mark_failure(str(exc))
                self.observability.event(
                    server_id,
                    "protocol Server start failed",
                    severity="ERROR",
                    error_code="SERVER_START_FAILED",
                )
                raise
            instance.lifecycle.mark_running()
            self.observability.event(
                server_id,
                (
                    "protocol Server started; "
                    f"restart_count={instance.lifecycle.status.restart_count}; "
                    f"last_failure_at={instance.lifecycle.status.last_failure_at}"
                ),
            )

    async def stop_server(self, server_id: str) -> None:
        """Explicit STOP permanently disables watchdog recovery until START."""
        instance = self.instances[server_id]
        async with instance.lock:
            instance.lifecycle.request_stop()
            if instance.protocol_server is None:
                if instance.lifecycle.status.actual is not ActualState.STOPPED:
                    instance.lifecycle.mark_stopped()
                self.observability.event(server_id, "protocol Server stopped")
                return
            try:
                await instance.protocol_server.stop()
            except Exception as exc:
                instance.lifecycle.mark_failure(str(exc))
                self.observability.event(
                    server_id,
                    "protocol Server shutdown failed",
                    severity="ERROR",
                    error_code="SERVER_STOP_FAILED",
                )
                raise
            if instance.lifecycle.status.actual is not ActualState.STOPPED:
                instance.lifecycle.mark_stopped()
            self.observability.event(server_id, "protocol Server stopped")

    async def stop(self) -> None:
        """Release watchdog and listeners in an ordered shutdown."""
        self._closing = True
        task, self._watchdog = self._watchdog, None
        if task is not None:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        first_error: Exception | None = None
        for server_id in reversed(list(self.instances)):
            try:
                await self.stop_server(server_id)
            except Exception as exc:
                logger.exception("Gateway shutdown failed: %s", server_id)
                if first_error is None:
                    first_error = exc
        try:
            await self.observability.stop()
        except Exception as exc:
            if first_error is None:
                first_error = exc
        for forwarder in self.forwarders.values():
            try:
                await forwarder.stop()
            except Exception as exc:
                if first_error is None:
                    first_error = exc
        if first_error is not None:
            raise RuntimeError("one or more Gateway resources could not stop") from (first_error)
