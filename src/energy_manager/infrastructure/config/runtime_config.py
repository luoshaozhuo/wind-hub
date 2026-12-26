"""Compile the authoritative Configuration DTO into a safe runtime boundary.

Model references without a typed definition cannot authorize field control.
This layer never reads SQLite or interprets unknown model IDs heuristically.
"""

from __future__ import annotations

import math
import time
from dataclasses import dataclass

from contracts import energy_manager_config_pb2 as cfg
from contracts import energy_manager_pb2 as em
from contracts.frequency_control import validate_frequency_options
from core.infrastructure.runtime_config import CurrentRuntimeConfig
from energy_manager.application.dto.control_input import (
    Mode,
    ModeAuthorization,
    Source,
)
from energy_manager.application.services.control_cycle import (
    ActiveConfig,
    CalculationConfig,
    ControlCalculator,
)
from energy_manager.application.services.control_engine import ControlEngine, EngineSettings
from energy_manager.application.services.mode_signals import ModeSignalBank, ModeSignalConfig
from energy_manager.application.services.runtime_slots import TaskSchedule
from energy_manager.application.use_cases.control_input import ControlInputManager
from energy_manager.application.use_cases.control_targets import (
    FAST_MODES,
    REDIS_TARGET_ROLES,
    TargetRoute,
)
from energy_manager.application.use_cases.internal_targets import InternalModeOptions
from energy_manager.domain.services.allocation_planner import AllocationSettings
from energy_manager.domain.services.control_law import ControllerParameters, Law
from energy_manager.domain.services.optimization import Objective
from energy_manager.domain.services.pfr_target_constraints import (
    BiasKind,
    PfrBias,
    PfrRateLimits,
)
from energy_manager.domain.services.power_allocation import (
    AllocationStrategy,
    WeightBasis,
)
from energy_manager.infrastructure.business_units import control_unit
from energy_manager.infrastructure.config.device_config import CompiledDevices, compile_devices


class RuntimeConfigError(ValueError):
    """Config is incomplete or cannot prove a safe active control route."""


_MODES = {
    em.CONTROL_MODE_AGC: Mode.AGC,
    em.CONTROL_MODE_PFR: Mode.PFR,
    em.CONTROL_MODE_INR: Mode.INR,
    em.CONTROL_MODE_AVC: Mode.AVC,
    em.CONTROL_MODE_PVR: Mode.PVR,
}
_SOURCES = {
    cfg.ENERGY_TARGET_SOURCE_GRPC: Source.GRPC,
    cfg.ENERGY_TARGET_SOURCE_REDIS: Source.REDIS,
    cfg.ENERGY_TARGET_SOURCE_INTERNAL: Source.INTERNAL,
}
_LAWS = {
    cfg.ENERGY_CONTROL_LAW_DIRECT: Law.DIRECT,
    cfg.ENERGY_CONTROL_LAW_P: Law.P,
    cfg.ENERGY_CONTROL_LAW_PI: Law.PI,
    cfg.ENERGY_CONTROL_LAW_PID: Law.PID,
}


@dataclass(frozen=True, slots=True)
class RedisBinding:
    db_index: int
    key_prefix: str
    credential_ref: str
    from_ms: int
    to_ms: int

    def check_active(self) -> None:
        if not self.from_ms <= time.time_ns() // 1_000_000 < self.to_ms:
            raise RuntimeConfigError("Redis binding outside its validity period")


def _redis_binding(source: CurrentRuntimeConfig) -> RedisBinding | None:
    dto = source.config.energy_manager
    policies = {p.id: p for p in source.config.policies}
    if len(policies) != len(source.config.policies):
        raise RuntimeConfigError("duplicate EnergyManager policies")
    active: list[RedisBinding] = []
    declared = False
    now = time.time_ns() // 1_000_000
    for policy in policies.values():
        if not policy.HasField("binding_spec"):
            continue
        b = policy.binding_spec
        resource = policies.get(b.resource_id)
        if (
            resource is None
            or not resource.HasField("resource_spec")
            or b.consumer != dto.service_id
            or policy.farm_id != dto.farm_id
            or resource.farm_id != dto.farm_id
        ):
            raise RuntimeConfigError("unresolved EnergyManager resource")
        r = resource.resource_spec
        if r.kind != "redis" or not r.sink_id:
            continue
        declared = True
        if (
            not resource.enabled
            or not policy.enabled
            or b.access != "read"
            or not r.delivery_id
            or not r.HasField("db_index")
            or not r.key_prefix.strip()
        ):
            raise RuntimeConfigError("invalid EnergyManager Redis read permission")
        start = max(resource.from_ms, policy.from_ms)
        end = min(v.to_ms if v.HasField("to_ms") else 2**63 for v in (resource, policy))
        if start <= now < end:
            active.append(RedisBinding(r.db_index, r.key_prefix, b.credential_ref, start, end))
    if not declared:
        if any(point.redis_key for point in dto.point_bindings):
            raise RuntimeConfigError("Redis measurements require an explicit resource binding")
        return None
    if len(active) != 1:
        raise RuntimeConfigError("expected one effective realtime Redis binding")
    binding = active[0]
    prefix = f"{binding.key_prefix}:{dto.farm_id}:"
    for point in dto.point_bindings:
        if point.redis_key and not point.redis_key.startswith(prefix):
            raise RuntimeConfigError("Redis point outside authorized key prefix")
    return binding


@dataclass(frozen=True, slots=True)
class PreparedRuntime:
    redis_binding: RedisBinding | None
    source: CurrentRuntimeConfig
    dto: cfg.EnergyManagerRuntimeConfig
    authorizations: tuple[ModeAuthorization, ...]
    control_options: tuple[CalculationConfig, ...]
    schedule: TaskSchedule
    allocation: dict[tuple[Mode, str, str], AllocationSettings]
    device_config: CompiledDevices
    signal_options: tuple[ModeSignalConfig, ...]

    def internal_modes(self) -> tuple[InternalModeOptions, ...]:
        return tuple(
            InternalModeOptions(
                mode=_MODES[item.mode],
                input_validity_s=item.input_validity_s,
                target_max_age_s=item.target_max_age_s,
                activation_threshold=item.filter.activation_threshold,
                release_threshold=item.filter.release_threshold,
                frequency_hz=item.internal_reference_frequency_hz,
                gain_kw_per_hz=item.internal_droop_kw_per_hz,
                deadband_hz=item.filter.deadband if item.mode == em.CONTROL_MODE_PFR else 0.0,
                internal_reference_voltage_v=(
                    item.internal_reference_voltage_v
                    if item.HasField("internal_reference_voltage_v")
                    else None
                ),
            )
            for item in self.dto.control_modes
            if item.enabled
            and item.mode in (em.CONTROL_MODE_PFR, em.CONTROL_MODE_INR, em.CONTROL_MODE_PVR)
            and item.target_source == cfg.ENERGY_TARGET_SOURCE_INTERNAL
        )

    def target_routes(self) -> tuple[TargetRoute, ...]:
        return tuple(
            TargetRoute(
                mode=_MODES[item.mode],
                source=_SOURCES[item.target_source],
                target_kind=item.target_kind,
                validity_s=item.input_validity_s,
                require_permit=any(
                    p.scope == "FARM" and p.point_role == _MODES[item.mode].value + "_permit"
                    for p in self.dto.point_bindings
                ),
                redis_role=(
                    REDIS_TARGET_ROLES[_MODES[item.mode]][item.target_kind][0]
                    if item.target_source == cfg.ENERGY_TARGET_SOURCE_REDIS
                    else ""
                ),
            )
            for item in self.dto.control_modes
            if item.enabled
        )

    def new_signals(self) -> ModeSignalBank:
        return ModeSignalBank(self.signal_options)

    def new_engine(
        self,
        inputs: ControlInputManager,
        *,
        monotonic_anchor: float,
        loaded_at: float,
    ) -> ControlEngine:
        return ControlEngine(
            settings=EngineSettings(
                active_config=self.active(loaded_at),
                schedule=self.schedule,
                devices=self.device_config.definitions,
                allocation=self.allocation,
                special_commands=self.device_config.special_commands,
            ),
            inputs=inputs,
            calculator=self.new_calculator(),
            monotonic_anchor=monotonic_anchor,
        )

    def farm_units(self) -> dict[str, str]:
        return {
            point.point_role: control_unit(point.unit)
            for point in self.dto.point_bindings
            if point.scope == "FARM" and point.redis_key
        }

    def device_units(self) -> dict[tuple[str, str], str]:
        return {
            (point.device_id, point.point_role): control_unit(point.unit)
            for point in self.dto.point_bindings
            if point.scope == "DEVICE" and point.redis_key
        }

    def new_inputs(self) -> ControlInputManager:
        initial = self.dto.service.startup_control_policy
        enabled = {_MODES[item.mode]: item.enabled for item in initial.modes if item.mode in _MODES}
        inputs = ControlInputManager(
            self.authorizations,
            service_allowed=self.dto.enabled,
            startup_service_enabled=initial.service_enabled,
            startup_modes=enabled,
        )
        for binding in initial.devices:
            channel = {
                em.CONTROL_CHANNEL_P: "p",
                em.CONTROL_CHANNEL_Q: "q",
            }.get(binding.channel)
            if channel is None or binding.device_id not in {
                item.device_id for item in self.dto.device_bindings
            }:
                raise RuntimeConfigError("invalid startup device permission")
            inputs.set_device_enabled(binding.device_id, channel, binding.enabled)
        return inputs

    def new_calculator(self) -> ControlCalculator:
        return ControlCalculator(self.control_options)

    def active(self, loaded_at: float) -> ActiveConfig:
        return ActiveConfig(self.source.config_hash, loaded_at)


def _positive(value: float, what: str) -> float:
    if not math.isfinite(value) or value <= 0:
        raise RuntimeConfigError(f"{what} must be finite and positive")
    return value


def prepare_runtime(source: CurrentRuntimeConfig) -> PreparedRuntime:
    if source.config.WhichOneof("config") != "energy_manager":
        raise RuntimeConfigError("incorrect Configuration service DTO")
    dto = source.config.energy_manager
    if not dto.service_id or not dto.farm_id or not dto.HasField("service"):
        raise RuntimeConfigError("missing EnergyManager service identity")
    service = dto.service
    if not service.redis_endpoint or not service.commander_endpoint:
        raise RuntimeConfigError("missing runtime dependencies")
    if not 1 <= service.port <= 65535:
        raise RuntimeConfigError("invalid runtime management port")
    for name in ("t_config_rpc_s", "t_rpc_s", "t_send_s", "t_query_s", "t_state_s"):
        _positive(getattr(service, name), name)
    if not service.stream_buffer_size or not service.max_subscriptions or not service.batch_size:
        raise RuntimeConfigError("invalid resource capacity")

    authorizations: list[ModeAuthorization] = []
    controllers: list[CalculationConfig] = []
    cycles: dict[str, float] = {}
    configured: set[Mode] = set()
    for item in dto.control_modes:
        mode = _MODES.get(item.mode)
        if mode is None or mode in configured:
            raise RuntimeConfigError("unknown or duplicate control mode")
        configured.add(mode)
        try:
            validate_frequency_options(item)
        except ValueError as exc:
            raise RuntimeConfigError(str(exc)) from exc
        channel = (
            "p"
            if item.channel == em.CONTROL_CHANNEL_P
            else ("q" if item.channel == em.CONTROL_CHANNEL_Q else "")
        )
        if channel != mode.channel:
            raise RuntimeConfigError("incorrect control mode channel")
        if not item.enabled:
            continue
        source_kind = _SOURCES.get(item.target_source)
        law = _LAWS.get(item.control_law)
        if source_kind is None or law is None:
            raise RuntimeConfigError("undeclared mode input source or controller")
        _positive(item.input_validity_s, "input_validity_s")
        _positive(item.target_max_age_s, "target_max_age_s")
        _positive(item.cycle_s, "control cycle")
        if not item.target_kind:
            raise RuntimeConfigError("control target kind required")
        if source_kind is Source.REDIS:
            mapping = REDIS_TARGET_ROLES.get(mode, {})
            target_role = mapping.get(item.target_kind)
            if target_role is None:
                raise RuntimeConfigError("unsupported Redis mode or target kind")
            role, unit = target_role
            required = {role: unit}
            permit = mode.value + "_permit"
            if mode in FAST_MODES:
                required.update(
                    {mode.value + "_active": "1", mode.value + "_event_id": "1", permit: "1"}
                )
            elif any(x.scope == "FARM" and x.point_role == permit for x in dto.point_bindings):
                required[permit] = "1"
            keys: set[str] = set()
            for binding_role, expected_unit in required.items():
                matches = [
                    p
                    for p in dto.point_bindings
                    if p.scope == "FARM" and not p.device_id and p.point_role == binding_role
                ]
                if len(matches) != 1:
                    raise RuntimeConfigError(
                        "Redis target must have exactly one verified Farm point"
                    )
                point = matches[0]
                if (
                    not point.redis_key
                    or point.commander_point_id
                    or control_unit(point.unit) != expected_unit
                    or point.channel
                    not in (
                        em.CONTROL_CHANNEL_BOTH,
                        em.CONTROL_CHANNEL_P if mode.channel == "p" else em.CONTROL_CHANNEL_Q,
                    )
                    or not math.isfinite(point.valid_for_s)
                    or point.valid_for_s <= 0
                ):
                    raise RuntimeConfigError("invalid industrial binding: " + binding_role)
                keys.add(point.redis_key)
            if len(keys) != len(required) or len({k.rsplit(":", 1)[0] for k in keys}) != 1:
                raise RuntimeConfigError("industrial mode must use distinct points from one device")
        if not math.isfinite(item.filter.time_constant_s) or item.filter.time_constant_s < 0:
            raise RuntimeConfigError("invalid mode signal filter")
        if source_kind is Source.INTERNAL:
            expected = {Mode.PFR: "increment", Mode.INR: "rocof", Mode.PVR: "voltage"}
            if mode not in expected or item.target_kind != expected[mode]:
                raise RuntimeConfigError("unsupported internal target generator")
            if (
                not math.isfinite(item.filter.activation_threshold)
                or not math.isfinite(item.filter.release_threshold)
                or item.filter.activation_threshold <= 0
                or not 0 <= item.filter.release_threshold < item.filter.activation_threshold
            ):
                raise RuntimeConfigError("internal trigger requires positive hysteresis")
            if mode is Mode.PVR:
                if (
                    not item.HasField("internal_reference_voltage_v")
                    or not math.isfinite(item.internal_reference_voltage_v)
                    or item.internal_reference_voltage_v <= 0
                ):
                    raise RuntimeConfigError("internal PVR requires a verified voltage reference")
            elif item.HasField("internal_reference_voltage_v"):
                raise RuntimeConfigError("frequency modes cannot carry internal voltage reference")
        elif item.HasField("internal_reference_voltage_v"):
            raise RuntimeConfigError("unexpected internal voltage reference")
        # Each enabled mode owns its own fixed target cycle, even when P/Q
        # priorities select only one mode at any given control instant.
        cycles[mode.value] = item.cycle_s
        p = item.law_params
        params = ControllerParameters(
            kp=p.kp,
            ki=p.ki if p.HasField("ki") else 0,
            kd=p.kd if p.HasField("kd") else 0,
            output_lower=p.output_lower if p.HasField("output_lower") else None,
            output_upper=p.output_upper if p.HasField("output_upper") else None,
            derivative_filter_time_s=(
                p.derivative_filter_time_s if p.HasField("derivative_filter_time_s") else 0
            ),
            anti_windup_policy=p.anti_windup_policy or "conditional",
        )
        bias = None
        limits = None
        if item.HasField("pfr_target_bias"):
            if mode is not Mode.PFR:
                raise RuntimeConfigError("PFR bias on a non-PFR mode")
            kind = {
                cfg.ENERGY_PFR_BIAS_NONE: BiasKind.NONE,
                cfg.ENERGY_PFR_BIAS_ADD: BiasKind.ADD,
                cfg.ENERGY_PFR_BIAS_MULTIPLY: BiasKind.MULTIPLY,
            }.get(item.pfr_target_bias.kind)
            value = item.pfr_target_bias.value
            if kind is None or not math.isfinite(value):
                raise RuntimeConfigError("invalid PFR bias")
            if kind is BiasKind.NONE and value != 0:
                raise RuntimeConfigError("disabled PFR bias must have zero value")
            bias = PfrBias(kind=kind, value=value)
        if item.HasField("pfr_target_rate_limit"):
            if mode is not Mode.PFR:
                raise RuntimeConfigError("PFR variation limits on a non-PFR mode")
            target_limit = item.pfr_target_rate_limit
            limits = PfrRateLimits(
                up_1m=target_limit.up_1m_kw,
                down_1m=target_limit.down_1m_kw,
                up_10m=target_limit.up_10m_kw,
                down_10m=target_limit.down_10m_kw,
                min_sample_interval_s=target_limit.min_sample_interval_s,
            )
        authorizations.append(
            ModeAuthorization(
                mode=mode,
                allowed=True,
                source=source_kind,
                validity_s=item.input_validity_s,
                target_max_age_s=item.target_max_age_s,
            )
        )
        controllers.append(
            CalculationConfig(
                mode=mode,
                law=law,
                params=params,
                pfr_target_mode=item.pfr_target_mode,
                k_agc_set=item.k_agc_set,
                inr_baseline_mode=item.inr_baseline_mode or "event_locked",
                k_j=item.k_j,
                k_u=item.k_u,
                k_qu=item.k_qu,
                q_direction=item.q_direction,
                epsilon=item.filter.deadband,
                pfr_bias=bias,
                pfr_rate_limits=limits,
            )
        )
    device_config = compile_devices(dto)
    allocation: dict[tuple[Mode, str, str], AllocationSettings] = {}
    policies: dict[tuple[Mode, str], float] = {}
    directions: dict[tuple[Mode, str], set[int]] = {}
    triggers: dict[str, frozenset[str]] = {}
    for policy in dto.allocation_policies:
        mode = _MODES.get(policy.control_mode)
        channel = (
            "p"
            if policy.channel == em.CONTROL_CHANNEL_P
            else "q"
            if policy.channel == em.CONTROL_CHANNEL_Q
            else ""
        )
        if mode not in configured or channel != mode.channel:
            raise RuntimeConfigError("allocation policy mode/channel mismatch")
        if policy.direction not in (cfg.ENERGY_DIRECTION_UP, cfg.ENERGY_DIRECTION_DOWN):
            raise RuntimeConfigError("allocation policy requires direction")
        if policy.strategy == cfg.ENERGY_ALLOCATION_STRATEGY_UNSPECIFIED:
            raise RuntimeConfigError("unspecified allocation strategy")
        _positive(policy.cycle_s, "allocation cycle")
        key = (mode, channel)
        if key in policies and policies[key] != policy.cycle_s:
            raise RuntimeConfigError("direction cycle mismatch")
        flags = frozenset(policy.event_triggers)
        if len(flags) != len(policy.event_triggers) or not flags.issubset({1, 2, 3, 4, 5}):
            raise RuntimeConfigError("invalid or repeated allocation trigger")
        names = frozenset(
            cfg.EnergyAllocationEventTrigger.Name(flag).removeprefix("ENERGY_ALLOCATION_EVENT_")
            for flag in flags
        )
        if triggers.setdefault(mode.value, names) != names:
            raise RuntimeConfigError("direction trigger mismatch")
        policies[key] = policy.cycle_s
        directions.setdefault(key, set()).add(policy.direction)
        direction = "up" if policy.direction == cfg.ENERGY_DIRECTION_UP else "down"
        if not math.isfinite(policy.tolerance) or policy.tolerance <= 0:
            raise RuntimeConfigError("allocation requires positive numerical tolerance")
        if policy.baseline_source != "measured":
            raise RuntimeConfigError("unverified allocation baseline source")
        strategy: AllocationStrategy | Objective | None
        if policy.strategy == cfg.ENERGY_ALLOCATION_EQUAL:
            matching = {
                "equal_power": AllocationStrategy.EQUAL_POWER,
                "equal_increment": AllocationStrategy.EQUAL_INCREMENT,
            }
            strategy = matching.get(policy.equal_mode)
        elif policy.strategy == cfg.ENERGY_ALLOCATION_PROPORTIONAL:
            matching = {
                "proportional_power": AllocationStrategy.PROPORTIONAL_POWER,
                "proportional_increment": AllocationStrategy.PROPORTIONAL_INCREMENT,
            }
            strategy = matching.get(policy.proportional_mode)
        elif policy.strategy == cfg.ENERGY_ALLOCATION_PRIORITY:
            strategy = AllocationStrategy.PRIORITY
        elif policy.strategy == cfg.ENERGY_ALLOCATION_OPTIMIZATION:
            if not policy.HasField("optimization"):
                raise RuntimeConfigError("optimization requires an explicit model")
            opt = policy.optimization
            objective = {
                cfg.ENERGY_OPT_MIN_ABSOLUTE_ADJUSTMENT: Objective.MIN_ABSOLUTE_ADJUSTMENT,
                cfg.ENERGY_OPT_MIN_SQUARED_ADJUSTMENT: Objective.MIN_SQUARED_ADJUSTMENT,
                cfg.ENERGY_OPT_BALANCED_LOADING: Objective.BALANCED_LOADING,
            }.get(opt.objective)
            required_solver = (
                cfg.ENERGY_OPT_SOLVER_LP
                if objective is Objective.MIN_ABSOLUTE_ADJUSTMENT
                else cfg.ENERGY_OPT_SOLVER_QP
            )
            if objective is None or opt.solver != required_solver or opt.objective_weights:
                raise RuntimeConfigError("unverified optimizer objective or solver")
            _positive(opt.time_budget_s, "optimization time budget")
            if opt.iteration_limit == 0:
                raise RuntimeConfigError("optimizer iteration limit required")
            if objective is Objective.BALANCED_LOADING:
                if not opt.HasField("target_loading_ratio"):
                    raise RuntimeConfigError("balanced loading requires a target ratio")
                if not math.isfinite(opt.target_loading_ratio):
                    raise RuntimeConfigError("invalid target loading ratio")
            elif opt.HasField("target_loading_ratio"):
                raise RuntimeConfigError("target loading ratio on incompatible objective")
            strategy = objective
        else:
            strategy = None
        if strategy is None:
            raise RuntimeConfigError("allocation strategy/model is not registered")
        if policy.strategy != cfg.ENERGY_ALLOCATION_OPTIMIZATION and policy.HasField(
            "optimization"
        ):
            raise RuntimeConfigError("unexpected optimization model for basic allocation")
        try:
            basis = WeightBasis(policy.weight_mode or "equal")
        except ValueError as exc:
            raise RuntimeConfigError("unsupported allocation weight mode") from exc
        mixed_weights: dict[WeightBasis, float] | None = None
        if basis is WeightBasis.MIXED:
            mixed_weights = {}
            weight_mapping: dict[int, WeightBasis] = {
                cfg.ENERGY_WEIGHT_EQUAL: WeightBasis.EQUAL,
                cfg.ENERGY_WEIGHT_RATED: WeightBasis.RATED,
                cfg.ENERGY_WEIGHT_AVAILABLE: WeightBasis.AVAILABLE,
                cfg.ENERGY_WEIGHT_HEADROOM: WeightBasis.HEADROOM,
            }
            for component in policy.weight_components:
                key_basis = weight_mapping.get(int(component.basis))
                weight = component.coefficient
                if (
                    key_basis is None
                    or key_basis in mixed_weights
                    or not math.isfinite(weight)
                    or weight < 0
                ):
                    raise RuntimeConfigError("invalid mixed allocation weight component")
                mixed_weights[key_basis] = weight
            if not mixed_weights or not math.isclose(
                math.fsum(mixed_weights.values()), 1.0, rel_tol=1e-9, abs_tol=1e-9
            ):
                raise RuntimeConfigError("mixed allocation weights must sum to one")
        elif policy.weight_components:
            raise RuntimeConfigError("unexpected weight components for non-mixed allocation")
        allocation[(mode, channel, direction)] = AllocationSettings(
            strategy=strategy,
            tolerance=policy.tolerance,
            weight_basis=basis,
            mixed_weights=mixed_weights,
            optimizer_weights=(
                {item.device_id: 1.0 for item in device_config.definitions}
                if isinstance(strategy, Objective)
                else None
            ),
            eta=(
                policy.optimization.target_loading_ratio
                if isinstance(strategy, Objective) and strategy is Objective.BALANCED_LOADING
                else None
            ),
            iteration_limit=(
                policy.optimization.iteration_limit
                if isinstance(strategy, Objective)
                else policy.iteration_limit or 128
            ),
            redistribute_enabled=policy.redistribute_enabled,
            adjustment_window_s=policy.cycle_s,
            time_budget_s=(
                policy.optimization.time_budget_s if isinstance(strategy, Objective) else None
            ),
        )
    for mode, channel in [(item.mode, item.mode.channel) for item in authorizations]:
        if directions.get((mode, channel)) != {cfg.ENERGY_DIRECTION_UP, cfg.ENERGY_DIRECTION_DOWN}:
            raise RuntimeConfigError("enabled control mode requires two allocation directions")
    schedule = TaskSchedule(
        state_s=_positive(service.t_state_s, "state cycle"),
        target_p_s=1.0,
        target_q_s=1.0,
        allocation_p_s=1.0,
        allocation_q_s=1.0,
        mode_target_s=cycles,
        triggers=triggers,
        mode_allocation_s={mode.value: period for (mode, _channel), period in policies.items()},
        send_s=service.t_send_s,
        query_s=service.t_query_s,
    )
    return PreparedRuntime(
        redis_binding=_redis_binding(source),
        source=source,
        dto=dto,
        authorizations=tuple(authorizations),
        control_options=tuple(controllers),
        schedule=schedule,
        allocation=allocation,
        device_config=device_config,
        signal_options=tuple(
            ModeSignalConfig(
                mode=_MODES[item.mode],
                p_time_s=item.filter.time_constant_s,
                q_time_s=item.filter.time_constant_s,
                u_time_s=item.filter.time_constant_s,
                f_time_s=item.filter.time_constant_s,
                rocof_time_s=item.filter.time_constant_s,
            )
            for item in dto.control_modes
            if item.enabled
        ),
    )
