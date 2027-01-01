"""EnergyManager process-owned configuration, controls, dependencies and observations."""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import os
import time
from collections import deque
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import grpc

from contracts import common_pb2 as common
from contracts import configuration_pb2 as configuration
from contracts import energy_manager_pb2 as em
from contracts.redis_frame import reference
from core.application.runtime_reload import (
    EffectiveConfiguration,
    RestartRequiredError,
    RuntimeReloadManager,
)
from core.configuration.redis_layout import ReadLayouts, definitions
from core.infrastructure.runtime_config import (
    CurrentRuntimeConfig,
    RuntimeBootstrap,
    get_runtime_config,
)
from energy_manager.application.dto.control_input import Mode
from energy_manager.application.ports.device_state_input import DeviceStateInputPort
from energy_manager.application.ports.runtime_configuration import RuntimeConfigurationPort
from energy_manager.application.use_cases.control_input import ControlInputManager
from energy_manager.application.use_cases.control_targets import ControlTargetsUseCase
from energy_manager.domain.value_objects.device import Sample
from energy_manager.infrastructure.adapters.inbound.watch_hub import WatchHub
from energy_manager.infrastructure.adapters.outbound.commander_client import CommanderClient
from energy_manager.infrastructure.adapters.outbound.manual import ManualRequest
from energy_manager.infrastructure.adapters.outbound.redis_state import RedisPoint, RedisStateReader
from energy_manager.infrastructure.business_units import business_number, control_unit
from energy_manager.infrastructure.config.runtime_config import (
    PreparedRuntime,
    prepare_runtime,
)
from energy_manager.infrastructure.cycle_runner import EnergyCycleRunner
from energy_manager.infrastructure.trial_store import TrialStore
from energy_manager.infrastructure.trials import TrialController


@dataclass(frozen=True, slots=True)
class RuntimeEvent:
    event_id: str
    code: str
    detail: str
    observed_at: datetime


def _redis_points(prepared: PreparedRuntime) -> tuple[RedisPoint, ...]:
    """每个配置代只绑定一次，运行时由控制迭代锁隔离。"""
    dto = prepared.dto
    binding = prepared.redis_binding
    if not binding:
        return ()
    granted: dict[str, str] = {}
    for d in definitions(prepared.source.config.redis_layouts):
        if d.delivery not in binding.delivery_ids or d.farm != dto.farm_id:
            continue
        for name in d.fields.names:
            key = f"{binding.key_prefix}:{d.farm}:{d.collector}:{d.device}:{name}"
            if key in granted:
                raise ValueError("Redis 测量来源不唯一")
            granted[key] = d.delivery
    for item in dto.point_bindings:
        if item.scope in {"DEVICE", "FARM"} and item.redis_key and item.redis_key not in granted:
            raise ValueError("未授权的设备或列")
    return tuple(
        RedisPoint(
            farm_id=dto.farm_id,
            device_id=item.device_id,
            role=item.point_role,
            redis_key=reference(item.redis_key, granted[item.redis_key]),
            valid_for_s=item.valid_for_s,
            unit=item.unit,
            business_point_id=item.business_point_id,
        )
        for item in dto.point_bindings
        if prepared.redis_binding and item.scope in {"DEVICE", "FARM"} and item.redis_key
    )


def _layouts(prepared: PreparedRuntime, points: tuple[RedisPoint, ...]) -> ReadLayouts:
    layouts = ReadLayouts.from_frozen(
        prepared.source.config.redis_layouts, prepared.source.config_hash
    )
    if points:
        layouts.bind(tuple(p.redis_key for p in points))
    return layouts


class EnergyService:
    """Own active runtime, streaming state, explicit Reload and all outbound clients."""

    def __init__(self, bootstrap: RuntimeBootstrap, first: CurrentRuntimeConfig) -> None:
        self.bootstrap = bootstrap
        prepared = prepare_runtime(first)
        self._prepared = prepared
        self._redis_points = _redis_points(prepared)
        self.inputs: ControlInputManager = prepared.new_inputs()
        directory = Path(
            os.environ.get("WIND_HUB_ENERGY_MANAGER_DATA_DIR", "/app/data/energy-manager")
        )
        self.trials = TrialController(
            TrialStore(directory / "trials.sqlite3", prepared.dto.farm_id), self.inputs
        )
        self.trial_enabled = bool(os.getenv("WIND_HUB_ENERGY_MANAGER_TRIAL_TOKEN"))
        self._targets = ControlTargetsUseCase(
            self.inputs,
            prepared.target_routes(),
            frozenset(item.device_id for item in prepared.device_config.definitions),
        )
        self._loaded_at = datetime.now(UTC)
        self._events: deque[RuntimeEvent] = deque(maxlen=512)
        self._next_event_id = 0
        self._started = False
        self._stopping = False
        self._redis_ok = False
        self._cycle_failed = False
        self._last_error = ""
        self._commander: CommanderClient | None = None
        self._redis: DeviceStateInputPort[RedisPoint] | None = None
        self._poll_task: asyncio.Task[None] | None = None
        self._readings: dict[tuple[str, str], Any] = {}
        self._read_lock = asyncio.Lock()
        self._watch: WatchHub | None = None
        self._runner: EnergyCycleRunner | None = None

        async def fetch() -> CurrentRuntimeConfig:
            return await get_runtime_config(
                bootstrap,
                configuration.SERVICE_ENERGY_MANAGER,
                timeout=self._prepared.dto.service.t_config_rpc_s,
            )

        async def prepare(candidate: CurrentRuntimeConfig) -> PreparedRuntime:
            replacement = await asyncio.to_thread(prepare_runtime, candidate)
            if (
                replacement.dto.service_id != self._prepared.dto.service_id
                or replacement.dto.farm_id != self._prepared.dto.farm_id
            ):
                raise RestartRequiredError(
                    "EnergyManager service/Farm identity change requires restart"
                )
            if replacement.redis_binding != self._prepared.redis_binding:
                raise RestartRequiredError("Redis logical resource change requires restart")
            old = self._prepared.dto.service
            new = replacement.dto.service
            if (old.bind_host, old.port, old.redis_endpoint, old.commander_endpoint) != (
                new.bind_host,
                new.port,
                new.redis_endpoint,
                new.commander_endpoint,
            ):
                raise RestartRequiredError(
                    "EnergyManager endpoint/resource changes require restart"
                )
            if replacement.dto != self._prepared.dto and self._runner is not None:
                if self._commander is None or self._commander.unresolved:
                    raise RestartRequiredError(
                        "Commander in-flight requests block safe configuration replacement"
                    )
                await self._commander.verify(replacement.device_config.commands)
            return replacement

        async def activate(candidate: PreparedRuntime) -> None:
            points = _redis_points(candidate)
            layouts = _layouts(candidate, points)
            # The same lock fences Redis snapshot adoption and configuration
            # replacement. No samples from the old DTO can reach the new engine.
            async with self._read_lock:
                if self.trials.active and candidate.source.config_hash != self.config_hash:
                    await self.end_trials("CONFIG_CHANGED")
                if self._runner is not None:
                    if candidate.dto == self._prepared.dto:
                        await self._runner.apply_global_hash(candidate.source.config_hash)
                    else:
                        await self._runner.replace_generation(candidate)
                if self._runner is None and candidate.dto != self._prepared.dto:
                    self._targets.apply_generation(
                        candidate.target_routes(),
                        frozenset(item.device_id for item in candidate.device_config.definitions),
                        candidate.authorizations,
                        service_allowed=candidate.dto.enabled,
                    )
                if candidate.dto != self._prepared.dto:
                    # A valid subscriber at the old generation may now be
                    # unauthorized. Fail closed before publishing the new DTO.
                    if self._watch is not None:
                        await self._watch.revoke_subscriptions()
                    self._cycle_failed = False
                if isinstance(self._redis, RedisStateReader):
                    self._redis.layouts = layouts
                self._redis_points = points
                self._prepared = candidate
                self._readings = {}
            self.record("CONFIG_APPLIED", candidate.source.config_hash)

        async def discard(_: PreparedRuntime) -> None:
            return None

        async def close_old(_: PreparedRuntime) -> None:
            return None

        config_port: RuntimeConfigurationPort[CurrentRuntimeConfig] = fetch
        self.manager: RuntimeReloadManager[PreparedRuntime] = RuntimeReloadManager(
            EffectiveConfiguration(source=first, resource=prepared, loaded_at=self._loaded_at),
            fetch=config_port,
            prepare=prepare,
            activate=activate,
            discard=discard,
            close_old=close_old,
        )

    @property
    def prepared(self) -> PreparedRuntime:
        return self._prepared

    @property
    def watch(self) -> WatchHub:
        if self._watch is None:
            raise RuntimeError("Watch hub not initialized")
        return self._watch

    @property
    def config_hash(self) -> str:
        return self.manager.current.source.config_hash

    @property
    def _commander_ok(self) -> bool:
        return self._commander is not None and self._commander.connected

    @property
    def state(self) -> int:
        if self._stopping:
            return common.RUNTIME_STOPPING
        if not self._started:
            return common.RUNTIME_STARTING
        if not self._prepared.dto.enabled:
            return common.RUNTIME_DISABLED
        if self.trials.status.phase == "UNRESOLVED":
            return common.RUNTIME_DEGRADED
        if not self._redis_ok or not self._commander_ok or self._cycle_failed:
            return common.RUNTIME_DEGRADED
        # A live link is not proof of a resolved physical capability model.
        return (
            common.RUNTIME_READY
            if self._runner is not None and self._runner.running
            else common.RUNTIME_DEGRADED
        )

    @property
    def health(self) -> tuple[tuple[str, bool], ...]:
        return (
            ("redis", self._redis_ok),
            ("commander", self._commander_ok),
            ("configuration", self._started),
        )

    async def activate_runner(self, runner: EnergyCycleRunner) -> None:
        """Publish READY only after a fully validated engine and command route started."""
        if self._runner is not None or self._commander is None or self._watch is None:
            raise RuntimeError("control dependencies or runner lifecycle unavailable")
        await runner.start()
        self._runner = runner
        self.record("CONTROL_RUNNER_READY", self.config_hash)

    def record(self, code: str, detail: str) -> None:
        self._next_event_id += 1
        self._events.append(RuntimeEvent(str(self._next_event_id), code, detail, datetime.now(UTC)))

    def events(self) -> tuple[RuntimeEvent, ...]:
        return tuple(self._events)

    def metrics(self) -> dict[str, float]:
        result = {
            "redis_dependency_healthy": float(self._redis_ok),
            "commander_dependency_healthy": float(self._commander_ok),
            "configured_devices": float(len(self._prepared.device_config.definitions)),
            "active_control_runner": float(self._runner is not None and self._runner.running),
            "control_runner_failed": float(self._cycle_failed),
            "pending_commander_requests": float(
                self._commander.unresolved_count if self._commander is not None else 0
            ),
            "runtime_events_retained": float(len(self._events)),
        }
        if self._runner is not None:
            result.update(self._runner.metrics())
        return result

    async def open(self, *, identity: str, commander_token: str) -> None:
        dto = self._prepared.dto
        self._watch = WatchHub(
            runtime_instance_id=identity,
            queue_size=dto.service.stream_buffer_size,
            max_subscribers=dto.service.max_subscriptions,
        )
        binding = self._prepared.redis_binding
        password = None
        if binding is not None:
            binding.check_active()
            if binding.credential_ref:
                scheme, _, key = binding.credential_ref.partition(":")
                if (
                    scheme != "env"
                    or not key.isascii()
                    or not key.isidentifier()
                    or not (password := os.getenv(key))
                ):
                    raise ValueError("invalid or unavailable Redis credential reference")
        reader = RedisStateReader(
            dto.service.redis_endpoint,
            timeout_s=dto.service.t_rpc_s,
            password=password,
            db_index=binding.db_index if binding else 0,
        )
        reader.layouts = _layouts(self._prepared, self._redis_points)
        self._redis = reader
        self._commander = CommanderClient(
            dto.service.commander_endpoint,
            token=commander_token,
            timeout_s=dto.service.t_rpc_s,
            journal_path=(
                Path(os.environ.get("WIND_HUB_ENERGY_MANAGER_DATA_DIR", "/app/data/energy-manager"))
                / "commander-pending.sqlite3"
            ),
        )
        await self._commander.open()
        self._commander.manual.observe = self._operation_sample
        self.trials.observe = self._operation_sample
        await self.trials.open()
        self.trials.instance = identity
        self._commander.trials = self.trials
        self._started = True
        self._poll_task = asyncio.create_task(self._poll_loop(), name="energy-dependency-poll")

    async def _start_runner(self) -> None:
        if self._commander is None or self._watch is None:
            raise RuntimeError("control ports are not open")
        prepared = self._prepared
        if not prepared.dto.enabled or self._commander.unresolved:
            return
        for channel in ("p", "q"):
            if self._commander.manual.blocks_automatic(channel):
                self.inputs.isolate_axis(channel)
        engine = prepared.new_engine(
            self.inputs,
            monotonic_anchor=time.monotonic(),
            loaded_at=time.time(),
        )
        self._commander.validate_submission = engine.validate_submission
        runner = EnergyCycleRunner(
            record=self.record,
            read_snapshot=self._read_snapshot,
            read_counts=lambda: (
                len(self._redis_points),
                self._redis.nil_count if self._redis else None,
            ),
            engine=engine,
            inputs=self.inputs,
            mode_signals=prepared.new_signals(),
            watch=self._watch,
            commander=self._commander,
            manual=self._commander.manual,
            trials=self.trials,
            commands=prepared.device_config.commands,
            farm_id=prepared.dto.farm_id,
            farm_units=prepared.farm_units(),
            device_units=prepared.device_units(),
            internal_modes=prepared.internal_modes(),
            targets=self._targets,
        )
        await self.activate_runner(runner)

    async def _poll_loop(self) -> None:
        """只管理生命周期，运行中的数据读取由控制任务独占。"""
        due = time.monotonic()
        while not self._stopping:
            if self._runner is None and self._commander is not None and self._commander.unresolved:
                try:
                    await self._commander.poll_unresolved()
                except (OSError, ValueError, grpc.RpcError, TimeoutError, RuntimeError) as exc:
                    self._last_error = str(exc)
                    self.record("COMMANDER_UNAVAILABLE", str(exc))
            if (
                self.trials.active
                and self._runner
                and (not self._runner.running or not self._redis_ok or not self._commander_ok)
            ):
                await self.end_trials("DEPENDENCY_FAILED")
            if self._runner is not None and not self._runner.running:
                await self._runner.stop()
                self._runner = None
                self._cycle_failed = True
                self.inputs.clear_targets()
                self.record("CONTROL_RUNNER_FAILED", "control task terminated unexpectedly")
            if not self._prepared.dto.enabled and self._runner is not None:
                await self._runner.stop()
                self._runner = None
                self.inputs.clear_targets()
                self.record("CONTROL_RUNNER_PAUSED", "control dependency unavailable")
            elif self._runner is None and self._prepared.dto.enabled and not self._cycle_failed:
                try:
                    await self._start_runner()
                except (OSError, ValueError, grpc.RpcError, TimeoutError, RuntimeError) as exc:
                    self._last_error = str(exc)
                    self.record("CONTROL_ARM_REJECTED", str(exc))
            period = self._prepared.dto.service.control_period_s
            now = time.monotonic()
            due += max(1, int((now - due) / period) + 1) * period
            await asyncio.sleep(max(0, due - now))

    async def _read_snapshot(self, deadline: float) -> dict[tuple[str, str], Sample] | None:
        """调用方持有控制迭代锁，配置切换在同一边界串行生效。"""
        binding = self._prepared.redis_binding
        try:
            if self._redis is None:
                raise RuntimeError("Redis dependency not initialized")
            if binding:
                binding.check_active()
            async with asyncio.timeout(max(0.0, deadline - time.monotonic())):
                if not self._redis_points:
                    await self._redis.ping()
                samples = await self._redis.read(self._redis_points)
            if binding:
                binding.check_active()
            if time.monotonic() >= deadline:
                raise TimeoutError("Redis missed control deadline")
            self._targets.accept_redis(samples, now=time.time())
        except (OSError, ValueError, RuntimeError, EOFError) as exc:
            self._redis_ok = False
            self._last_error = str(exc)
            self.record("REDIS_UNAVAILABLE", str(exc))
            self._readings = {}
            self._targets.accept_redis({}, now=time.time())
            return None
        self._readings = samples
        self._redis_ok = True
        return samples

    def _operation_sample(
        self, operation: str, device: str, revision: str
    ) -> tuple[float, float] | None:
        """只认同配置、经审核、与操作绑定的实时业务量。"""
        prepared = self._prepared
        if prepared.source.config_hash != revision:
            return None
        now = time.time()
        policies = {
            p.id: p
            for p in prepared.source.config.policies
            if p.enabled
            and p.farm_id == prepared.dto.farm_id
            and p.from_ms <= now * 1000
            and (not p.HasField("to_ms") or now * 1000 < p.to_ms)
        }
        policy = policies.get(operation)
        if not policy or policy.object_id != device or policy.kind != "operation":
            return None
        op = policy.operation_spec
        signal = policies.get(op.feedback_role)
        output = policies.get(op.output_role)
        if not signal or not output or signal.kind != "signal" or output.kind != "signal":
            return None
        spec = signal.signal_spec
        if (
            not spec.approved_digest
            or not spec.reviewer_id
            or spec.reviewed_ms <= 0
            or not spec.max_skew_ms
            or spec.device_id != device
            or output.signal_spec.device_id != device
            or spec.point == output.signal_spec.point
            or spec.unit != output.signal_spec.unit
        ):
            return None
        bindings = [
            b
            for b in prepared.dto.point_bindings
            if b.device_id == device
            and b.redis_key
            and b.business_point_id == spec.point
            and b.scope == "DEVICE"
        ]
        if len(bindings) != 1:
            return None
        binding = bindings[0]
        sample = self._readings.get((device, binding.point_role))
        if (
            sample is None
            or not sample.valid_at(now)
            or (now - sample.source_timestamp) * 1000 > spec.max_skew_ms
            or isinstance(sample.value, bool | str)
        ):
            return None
        return sample.source_timestamp, business_number(
            sample.value, control_unit(binding.unit), spec.unit
        )

    async def start_trial(self, request: em.TrialStart) -> em.TrialStatus:
        async with self._read_lock:
            if not self.trial_enabled:
                raise PermissionError("trial writes disabled")
            if not self._runner or not self._commander:
                return await self.trials.start(request, self._prepared, False)
            return await self._runner.start_trial(
                request,
                self._prepared,
                self.state == common.RUNTIME_READY and not self._commander.unresolved,
            )

    async def abort_trial(self, request: em.TrialAbort) -> em.TrialStatus:
        async with self._read_lock:
            if not self.trial_enabled:
                raise PermissionError("trial writes disabled")
            if self._runner:
                return await self._runner.abort_trial(request)
            return await self.trials.abort(request)

    async def end_trials(self, reason: str) -> None:
        if self.trials.active:
            self.trials.stopping = reason
            if self._runner:
                await self._runner.stop()
                self._runner = None
            await self.trials.stop(reason, offline=True)

    async def accept_device_target(
        self,
        *,
        device: str,
        mode: Mode,
        value: float | None,
        source: float,
        expiry: float,
        request_id: str,
        fingerprint: bytes,
        receipt: bytes,
    ) -> bytes:
        async with self._read_lock:
            client = self._commander
            if self.trials.active:
                raise RuntimeError("trial interlock")
            if not client or not self._runner or self.state != common.RUNTIME_READY:
                raise RuntimeError("control runner not ready")
            prepared = self._prepared
            key = (
                "manual-"
                + hashlib.sha256((prepared.dto.service_id + "\0" + request_id).encode()).hexdigest()
            )
            digest = hashlib.sha256(fingerprint).hexdigest()
            previous = client.manual.replay(key, digest)
            if previous is not None:
                return previous
            self.assert_device_binding(device, mode.channel)
            if not prepared.redis_binding:
                raise PermissionError("manual targets require authorized telemetry")
            prepared.redis_binding.check_active()
            (binding,) = [
                b
                for b in prepared.device_config.commands
                if (b.device_id, b.channel) == (device, mode.channel)
            ]
            (point,) = [
                p
                for p in prepared.dto.point_bindings
                if p.device_id == device and p.commander_point_id == binding.point_id
            ]
            policies = {p.id: p for p in prepared.source.config.policies}
            release = value is None
            action = "release" if release else "limit"
            now = int(time.time() * 1000)
            options = []
            for policy in policies.values():
                op = policy.operation_spec
                if (
                    policy.enabled
                    and policy.kind == "operation"
                    and policy.object_id == device
                    and policy.farm_id == prepared.dto.farm_id
                    and op.action == action
                    and policy.from_ms <= now
                    and (not policy.HasField("to_ms") or now < policy.to_ms)
                ):
                    output = policies[op.output_role].signal_spec
                    if output.device_id == device and output.point == point.business_point_id:
                        options.append((policy, output))
            if len(options) != 1:
                raise PermissionError("missing or ambiguous device operation")
            policy, output = options[0]
            op = policy.operation_spec
            if value is None:
                special = prepared.device_config.special_commands.get((device, mode.channel))
                if not special or special.release_setpoint is None or not op.HasField("value"):
                    raise PermissionError("release has no fixed approved mapping")
                value = special.release_setpoint
            raw = business_number(value, binding.unit, output.unit)
            if (op.HasField("value") and raw != op.value) or (
                not op.HasField("value") and not op.minimum <= raw <= op.maximum
            ):
                raise ValueError("manual command violates operation bounds")
            item = ManualRequest(
                device,
                mode.channel,
                policy.id,
                release,
                value,
                source,
                expiry,
                digest,
                op.tolerance,
                receipt,
            )
            await self._runner.manual_target(client, mode, key, item, prepared.source.config_hash)
            self.record(
                "DEVICE_RELEASE" if release else "DEVICE_TARGET", f"{device}:{mode.channel}:{key}"
            )

            return receipt

    def accept_control_target(
        self,
        *,
        mode: Mode,
        target_kind: str,
        value: float,
        now_utc: float,
        source_timestamp: float,
        expires_at: float,
        event_id: str,
        action_active: bool,
        request_id: str = "",
    ) -> None:
        if self.trials.active:
            raise RuntimeError("trial interlock")
        self._targets.accept_grpc(
            mode=mode,
            target_kind=target_kind,
            value=value,
            now_utc=now_utc,
            source_timestamp=source_timestamp,
            expires_at=expires_at,
            event_id=event_id,
            action_active=action_active,
            request_id=request_id,
            endpoint_available=self.state in (common.RUNTIME_READY, common.RUNTIME_DISABLED),
        )
        if self._runner:
            self._runner.wake()
        self.record("TARGET_ACCEPTED", f"{mode.value}:{event_id}")

    def set_service_enabled(self, enabled: bool) -> bool:
        value = self._targets.set_service_enabled(enabled, ready=self.state == common.RUNTIME_READY)
        self.record("SERVICE_CONTROL", f"enabled={value}")
        return value

    def set_mode_enabled(self, mode: Mode, enabled: bool) -> bool:
        if (
            enabled
            and self._commander is not None
            and (self.trials.blocked or self._commander.manual.blocks_automatic(mode.channel))
        ):
            raise RuntimeError("automatic mode requires confirmed manual release")
        value = self._targets.set_mode_enabled(
            mode, enabled, ready=self.state == common.RUNTIME_READY
        )
        if self._runner:
            self._runner.wake()
        self.record("MODE_CONTROL", f"{mode.value}:enabled={value}")
        return value

    def assert_device_binding(self, device_id: str, channel: str) -> None:
        self._targets.assert_device_binding(device_id, channel)

    def set_device_enabled(self, device_id: str, channel: str, enabled: bool) -> bool:
        value = self._targets.set_device_enabled(
            device_id,
            channel,
            enabled,
            ready=self.state == common.RUNTIME_READY,
        )
        if self._runner:
            self._runner.wake()
        self.record("DEVICE_CONTROL", f"{device_id}:{channel}:enabled={value}")
        return value

    async def close(self) -> None:
        await self.end_trials("STOPPED")
        self._stopping = True
        if self._runner is not None:
            await self._runner.stop()
            self._runner = None
        if self._poll_task is not None:
            self._poll_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._poll_task
        if isinstance(self._redis, RedisStateReader):
            self._redis.close()
        # 控制循环已经停止，客户端清理异常不能跳过归档排空和生产端末序。
        try:
            if self._watch is not None:
                await self._watch.close()
        finally:
            if self._commander is not None:
                await self._commander.close()
        if self.trials.opened:
            await self.trials.book.close()
            self.trials.opened = False
        self._started = False
