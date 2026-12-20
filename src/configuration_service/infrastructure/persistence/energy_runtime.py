"""Assemble the EnergyManager typed DTO from the authoritative Views.

This belongs to Configuration, not the EnergyManager runtime process. Every
read executes inside the caller's SQLite snapshot; invalid references fail
closed without materializing any partial configuration.
"""

from __future__ import annotations

import math
import sqlite3
from typing import cast

from google.protobuf.message import DecodeError, Message

from contracts import energy_manager_config_pb2 as config_pb
from contracts import energy_manager_pb2 as energy_pb

_VALID_TRIGGERS = frozenset(
    {
        config_pb.ENERGY_ALLOCATION_EVENT_TARGET_UPDATED,
        config_pb.ENERGY_ALLOCATION_EVENT_CAPABILITY_CHANGED,
        config_pb.ENERGY_ALLOCATION_EVENT_PERMISSION_CHANGED,
        config_pb.ENERGY_ALLOCATION_EVENT_MODE_CHANGED,
        config_pb.ENERGY_ALLOCATION_EVENT_CONFIG_APPLIED,
    }
)
_MANDATORY_TRIGGERS = frozenset({config_pb.ENERGY_ALLOCATION_EVENT_PERMISSION_CHANGED})


def _rows(db: sqlite3.Connection, sql: str, *args: object) -> list[sqlite3.Row]:
    return list(db.execute(sql, args))


def _one(db: sqlite3.Connection, sql: str, *args: object) -> sqlite3.Row:
    rows = _rows(db, sql, *args)
    if len(rows) != 1:
        raise ValueError("EnergyManager configuration must resolve exactly one resource")
    return rows[0]


def _decode(message: Message, payload: bytes, what: str) -> None:
    if not isinstance(payload, bytes):
        raise ValueError(f"EnergyManager {what} requires binary Protobuf")
    try:
        message.ParseFromString(payload)
    except DecodeError as exc:
        raise ValueError(f"invalid EnergyManager typed {what}") from exc
    canonical = message.SerializeToString(deterministic=True)
    no_unknown = type(message)()
    no_unknown.CopyFrom(message)
    no_unknown.DiscardUnknownFields()
    if canonical != payload or no_unknown.SerializeToString(deterministic=True) != canonical:
        raise ValueError(f"noncanonical or unknown EnergyManager {what} fields")


def _finite(value: float, label: str, *, positive: bool = False) -> None:
    if not math.isfinite(value) or (positive and value <= 0):
        raise ValueError(f"invalid EnergyManager {label}")


def _capability(binding: config_pb.EnergyDeviceBinding) -> None:
    if not binding.HasField("capability"):
        raise ValueError("device has no verified physical capability")
    c = binding.capability
    if c.kind not in (
        config_pb.ENERGY_CAPABILITY_GUARANTEED_RECTANGLE,
        config_pb.ENERGY_CAPABILITY_APPARENT_CIRCLE,
    ):
        raise ValueError("unsupported EnergyManager physical capability")
    if c.policy not in (
        config_pb.ENERGY_CAPABILITY_POLICY_GUARANTEED_RECTANGLE,
        config_pb.ENERGY_CAPABILITY_POLICY_ACTIVE_PRIORITY,
        config_pb.ENERGY_CAPABILITY_POLICY_REACTIVE_PRIORITY,
        config_pb.ENERGY_CAPABILITY_POLICY_RESERVED_CAPACITY,
    ):
        raise ValueError("unsupported capability projection policy")
    if c.kind == config_pb.ENERGY_CAPABILITY_GUARANTEED_RECTANGLE:
        if c.policy != config_pb.ENERGY_CAPABILITY_POLICY_GUARANTEED_RECTANGLE:
            raise ValueError("rectangle requires manufacturer guarantee policy")
        if c.HasField("s_max_kva"):
            raise ValueError("rectangular capability must not silently use circular limit")
    elif not c.HasField("s_max_kva"):
        raise ValueError("circular physical model requires verified apparent capacity")
    for name in ("p_min_kw", "p_max_kw", "q_min_kvar", "q_max_kvar", "filter_p_s", "filter_q_s"):
        _finite(getattr(c, name), name)
    if c.p_min_kw > c.p_max_kw or c.q_min_kvar > c.q_max_kvar:
        raise ValueError("inverted physical capability interval")
    if c.filter_p_s < 0 or c.filter_q_s < 0:
        raise ValueError("negative device filter time")
    for name in ("s_max_kva", "p_rated_kw", "q_rated_kvar"):
        if cast(Message, c).HasField(name):
            _finite(getattr(c, name), name, positive=True)
    for name in ("p_reserve_kw", "q_reserve_kvar", "ramp_p_kw_s", "ramp_q_kvar_s"):
        if cast(Message, c).HasField(name):
            _finite(getattr(c, name), name)
            if getattr(c, name) < 0:
                raise ValueError(f"negative {name}")
    for name in ("p_fixed_kw", "q_fixed_kvar"):
        if cast(Message, c).HasField(name):
            _finite(getattr(c, name), name)
    if c.kind == config_pb.ENERGY_CAPABILITY_APPARENT_CIRCLE:
        # 优先通道保留完整区间，另一通道至少要有一个可行点。
        p_near = max(0.0, c.p_min_kw, -c.p_max_kw)
        q_near = max(0.0, c.q_min_kvar, -c.q_max_kvar)
        if c.policy == config_pb.ENERGY_CAPABILITY_POLICY_ACTIVE_PRIORITY:
            p_required, q_required = max(abs(c.p_min_kw), abs(c.p_max_kw)), q_near
        elif c.policy == config_pb.ENERGY_CAPABILITY_POLICY_REACTIVE_PRIORITY:
            p_required, q_required = p_near, max(abs(c.q_min_kvar), abs(c.q_max_kvar))
        elif c.policy == config_pb.ENERGY_CAPABILITY_POLICY_RESERVED_CAPACITY:
            if not c.HasField("p_reserve_kw") or not c.HasField("q_reserve_kvar"):
                raise ValueError("reservation requires both P and Q")
            p_required, q_required = c.p_reserve_kw, c.q_reserve_kvar
            if p_required < p_near or q_required < q_near:
                raise ValueError("reservation does not intersect physical intervals")
        else:
            raise ValueError("circle requires a compatible projection policy")
        if math.hypot(p_required, q_required) > c.s_max_kva:
            raise ValueError("joint projection exceeds apparent capacity")


def _power_model(binding: config_pb.EnergyDeviceBinding) -> None:
    model = binding.power_model.WhichOneof("model") if binding.HasField("power_model") else None
    dtype = binding.device_type.strip().upper()
    if model == "wind":
        if dtype != "TURBINE":
            raise ValueError("wind model assigned to nonwind device")
        knots = binding.power_model.wind.knots
        if len(knots) < 2:
            raise ValueError("wind power curve has too few knots")
        speed = -math.inf
        for knot in knots:
            _finite(knot.wind_speed_m_s, "wind speed")
            _finite(knot.power_kw, "wind power")
            if knot.wind_speed_m_s < 0 or knot.wind_speed_m_s <= speed or knot.power_kw < 0:
                raise ValueError("wind knots must be increasing and nonnegative")
            speed = knot.wind_speed_m_s
    elif model == "photovoltaic":
        if dtype != "PHOTOVOLTAIC":
            raise ValueError("photovoltaic model assigned to non-PV device")
        pv = binding.power_model.photovoltaic
        for name in ("p_reference_kw", "irradiance_reference_w_m2", "p_ac_limit_kw"):
            _finite(getattr(pv, name), name, positive=True)
        for name in (
            "temperature_reference_c",
            "temperature_coefficient_per_c",
            "temperature_min_c",
            "temperature_max_c",
        ):
            _finite(getattr(pv, name), name)
        if not pv.temperature_min_c < pv.temperature_max_c or not (
            pv.temperature_min_c <= pv.temperature_reference_c <= pv.temperature_max_c
        ):
            raise ValueError("invalid photovoltaic model temperature domain")
    elif model is not None:
        raise ValueError("unknown EnergyManager theoretical power model")


def _command_options(binding: config_pb.EnergyDeviceBinding) -> None:
    for channel, name in (("p", "command_p"), ("q", "command_q")):
        configured = getattr(binding, name)
        policy = getattr(binding, f"dispatch_policy_{channel}").lower()
        if policy not in {"participate", "free", "fixed", "read_only"}:
            raise ValueError("unknown EnergyManager dispatch policy")
        writable = policy != "read_only"
        if not writable and cast(Message, binding).HasField(name):
            raise ValueError("read-only channel must not have write command options")
        if writable and not cast(Message, binding).HasField(name):
            raise ValueError("writable channel lacks command semantics")
        if not writable:
            continue
        if configured.semantic not in (
            config_pb.ENERGY_COMMAND_POWER_TRACKING,
            config_pb.ENERGY_COMMAND_CURTAILMENT_UPPER_LIMIT,
        ) or (channel == "q" and configured.semantic != config_pb.ENERGY_COMMAND_POWER_TRACKING):
            raise ValueError("unsupported P/Q command semantics")
        if configured.measurement_location not in (
            config_pb.ENERGY_MEASUREMENT_DEVICE_TERMINAL,
            config_pb.ENERGY_MEASUREMENT_PLANT_PCC,
        ):
            raise ValueError("unverified command measurement location")
        if configured.HasField("measurement_scale") != configured.HasField("measurement_offset"):
            raise ValueError("command measurement transformation incomplete")
        if configured.HasField("measurement_scale"):
            _finite(configured.measurement_scale, "measurement_scale")
            _finite(configured.measurement_offset, "measurement_offset")
            if configured.measurement_scale == 0:
                raise ValueError("zero measurement transformation scale")


def _pfr_options(mode: config_pb.EnergyControlModeOptions) -> None:
    """在发布配置前拒绝模式错配和不可计算的调频参数。"""
    if mode.HasField("pfr_target_bias"):
        bias = mode.pfr_target_bias
        if mode.mode != energy_pb.CONTROL_MODE_PFR or bias.kind not in (
            config_pb.ENERGY_PFR_BIAS_NONE,
            config_pb.ENERGY_PFR_BIAS_ADD,
            config_pb.ENERGY_PFR_BIAS_MULTIPLY,
        ):
            raise ValueError("invalid PFR bias mode")
        _finite(bias.value, "PFR bias")
        if bias.kind == config_pb.ENERGY_PFR_BIAS_NONE and bias.value != 0:
            raise ValueError("disabled PFR bias must be zero")
    if mode.HasField("pfr_target_rate_limit"):
        if mode.mode != energy_pb.CONTROL_MODE_PFR:
            raise ValueError("PFR rate limit on incompatible mode")
        limits = mode.pfr_target_rate_limit
        _finite(limits.min_sample_interval_s, "PFR sample interval", positive=True)
        for value in (limits.up_1m_kw, limits.down_1m_kw, limits.up_10m_kw, limits.down_10m_kw):
            _finite(value, "PFR rate limit")
            if value < 0:
                raise ValueError("negative PFR rate limit")


def _allocation_options(policy: config_pb.EnergyAllocationPolicyOptions) -> None:
    """校验目标和求解器的组合，避免向运行服务发布无法装载的策略。"""
    if policy.strategy == config_pb.ENERGY_ALLOCATION_OPTIMIZATION:
        opt = policy.optimization
        solvers = {
            config_pb.ENERGY_OPT_MIN_ABSOLUTE_ADJUSTMENT: config_pb.ENERGY_OPT_SOLVER_LP,
            config_pb.ENERGY_OPT_MIN_SQUARED_ADJUSTMENT: config_pb.ENERGY_OPT_SOLVER_QP,
            config_pb.ENERGY_OPT_BALANCED_LOADING: config_pb.ENERGY_OPT_SOLVER_QP,
        }
        if solvers.get(opt.objective) != opt.solver or opt.objective_weights:
            raise ValueError("invalid optimization objective, solver or weights")
        _finite(opt.time_budget_s, "optimization time budget", positive=True)
        if not opt.iteration_limit:
            raise ValueError("optimization iteration limit required")
        balanced = opt.objective == config_pb.ENERGY_OPT_BALANCED_LOADING
        if balanced != opt.HasField("target_loading_ratio"):
            raise ValueError("optimization target ratio does not match objective")
        if balanced:
            _finite(opt.target_loading_ratio, "target loading ratio")
    elif policy.HasField("optimization"):
        raise ValueError("unexpected optimization model")
    if policy.weight_mode not in ("", "equal", "rated", "available", "headroom", "mixed"):
        raise ValueError("invalid allocation weight mode")
    if policy.weight_mode != "mixed":
        if policy.weight_components:
            raise ValueError("unexpected allocation weight components")
        return
    bases: set[int] = set()
    for part in policy.weight_components:
        if (
            part.basis
            not in (
                config_pb.ENERGY_WEIGHT_EQUAL,
                config_pb.ENERGY_WEIGHT_RATED,
                config_pb.ENERGY_WEIGHT_AVAILABLE,
                config_pb.ENERGY_WEIGHT_HEADROOM,
            )
            or part.basis in bases
            or not math.isfinite(part.coefficient)
            or not 0 <= part.coefficient <= 1 + 1e-9
        ):
            raise ValueError("invalid mixed allocation weight")
        bases.add(part.basis)
    if not math.isclose(math.fsum(p.coefficient for p in policy.weight_components), 1.0):
        raise ValueError("mixed allocation weights must sum to one")


def _mode_key(mode: int) -> str:
    if mode == energy_pb.CONTROL_MODE_UNSPECIFIED:
        raise ValueError("EnergyManager control mode is unspecified")
    name = energy_pb.ControlMode.Name(cast("energy_pb.ControlMode.ValueType", mode))
    return name.removeprefix("CONTROL_MODE_")


def _channel_key(channel: int) -> str:
    if channel == energy_pb.CONTROL_CHANNEL_UNSPECIFIED:
        raise ValueError("EnergyManager control channel is unspecified")
    name = energy_pb.ControlChannel.Name(cast("energy_pb.ControlChannel.ValueType", channel))
    return name.removeprefix("CONTROL_CHANNEL_")


def _direction_key(direction: int) -> str:
    if direction == config_pb.ENERGY_DIRECTION_UNSPECIFIED:
        raise ValueError("EnergyManager allocation direction is unspecified")
    name = config_pb.EnergyDirection.Name(cast("config_pb.EnergyDirection.ValueType", direction))
    return name.removeprefix("ENERGY_DIRECTION_")


def _positive(value: float, what: str) -> None:
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"invalid positive EnergyManager {what}")


def assemble_energy_manager(
    db: sqlite3.Connection, service_id: str
) -> config_pb.EnergyManagerRuntimeConfig:
    """Build one type-safe, referenced and farm-scoped EnergyManager snapshot."""
    service = _one(db, "SELECT * FROM serv_energy_manager_view WHERE id=?", service_id)
    farm_id = str(service["farm_id"])
    result = config_pb.EnergyManagerRuntimeConfig(
        service_id=service_id,
        farm_id=farm_id,
        enabled=bool(service["enabled"]) and bool(service["farm_enabled"]),
    )
    service_options = result.service
    for field in ("bind_host", "redis_endpoint", "commander_endpoint"):
        value = service[field]
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"missing EnergyManager Service field: {field}")
        setattr(service_options, field, value)
    service_options.port = int(service["port"])
    if not 1 <= service_options.port <= 65535:
        raise ValueError("invalid EnergyManager gRPC port")
    for field in ("t_config_rpc_s", "t_send_s", "t_rpc_s", "t_query_s", "t_state_s"):
        value = float(service[field])
        _positive(value, field)
        setattr(service_options, field, value)
    for field in ("batch_size", "stream_buffer_size", "max_subscriptions"):
        value = int(service[field])
        if value <= 0:
            raise ValueError(f"invalid EnergyManager capacity: {field}")
        setattr(service_options, field, value)
    _decode(
        service_options.startup_control_policy,
        service["startup_control_policy"],
        "startup policy",
    )

    mode_names: set[str] = set()
    for row in _rows(
        db,
        "SELECT * FROM serv_energy_manager_mode_view " "WHERE service_id=? ORDER BY control_mode",
        service_id,
    ):
        mode_option = result.control_modes.add()
        _decode(mode_option, row["options"], "control mode")
        name = _mode_key(mode_option.mode)
        if name != row["control_mode"] or name in mode_names:
            raise ValueError("EnergyManager mode key differs from typed payload")
        if mode_option.channel == energy_pb.CONTROL_CHANNEL_UNSPECIFIED:
            raise ValueError("EnergyManager mode channel is unspecified")
        _pfr_options(mode_option)
        if mode_option.enabled:
            if mode_option.target_source == config_pb.ENERGY_TARGET_SOURCE_INTERNAL:
                if (
                    name not in {"INR", "PVR"}
                    or mode_option.target_kind != ("rocof" if name == "INR" else "voltage")
                    or not math.isfinite(mode_option.filter.activation_threshold)
                    or mode_option.filter.activation_threshold <= 0
                    or not math.isfinite(mode_option.filter.release_threshold)
                    or not 0
                    <= mode_option.filter.release_threshold
                    < mode_option.filter.activation_threshold
                ):
                    raise ValueError("invalid internal EnergyManager activation")
                if name == "PVR":
                    if (
                        not mode_option.HasField("internal_reference_voltage_v")
                        or not math.isfinite(mode_option.internal_reference_voltage_v)
                        or mode_option.internal_reference_voltage_v <= 0
                    ):
                        raise ValueError("internal PVR requires verified reference voltage")
                elif mode_option.HasField("internal_reference_voltage_v"):
                    raise ValueError("INR cannot declare voltage reference")
            elif mode_option.HasField("internal_reference_voltage_v"):
                raise ValueError("unexpected internal voltage reference")
            _positive(mode_option.cycle_s, "mode cycle")
            _positive(mode_option.input_validity_s, "input validity")
            _positive(mode_option.target_max_age_s, "target age")
            if mode_option.target_source == config_pb.ENERGY_TARGET_SOURCE_UNSPECIFIED:
                raise ValueError("EnergyManager mode target source is unspecified")
            if mode_option.control_law == config_pb.ENERGY_CONTROL_LAW_UNSPECIFIED:
                raise ValueError("EnergyManager mode control law is unspecified")
        mode_names.add(name)
    if result.enabled and not mode_names:
        raise ValueError("enabled EnergyManager requires configured control modes")

    policies: set[tuple[str, str, str]] = set()
    policy_cycles: dict[tuple[str, str], float] = {}
    for row in _rows(
        db,
        "SELECT * FROM serv_energy_manager_policy_view "
        "WHERE service_id=? ORDER BY control_mode,channel,direction",
        service_id,
    ):
        policy = result.allocation_policies.add()
        _decode(policy, row["options"], "allocation policy")
        mode, channel, direction = (
            _mode_key(policy.control_mode),
            _channel_key(policy.channel),
            _direction_key(policy.direction),
        )
        key = (mode, channel, direction)
        if (
            mode != row["control_mode"]
            or channel != row["channel"]
            or direction != row["direction"]
            or key in policies
            or mode not in mode_names
        ):
            raise ValueError("EnergyManager policy keys or references are invalid")
        if policy.strategy == config_pb.ENERGY_ALLOCATION_STRATEGY_UNSPECIFIED:
            raise ValueError("EnergyManager allocation strategy is unspecified")
        _allocation_options(policy)
        _positive(policy.cycle_s, "allocation cycle")
        pair = (mode, channel)
        known_cycle = policy_cycles.get(pair)
        if known_cycle is not None and known_cycle != policy.cycle_s:
            raise ValueError("up and down EnergyManager cycles differ on one channel")
        policy_cycles[pair] = policy.cycle_s
        triggers = list(policy.event_triggers)
        if len(triggers) != len(set(triggers)):
            raise ValueError("duplicate EnergyManager allocation event triggers")
        if any(trigger not in _VALID_TRIGGERS for trigger in triggers):
            raise ValueError("undeclared EnergyManager allocation event trigger")
        if not _MANDATORY_TRIGGERS.issubset(triggers):
            raise ValueError("mandatory EnergyManager safety trigger is disabled")
        policies.add(key)

    devices: dict[str, sqlite3.Row] = {}
    for row in _rows(
        db,
        "SELECT * FROM serv_energy_manager_device_view " "WHERE service_id=? ORDER BY device_id",
        service_id,
    ):
        binding = result.device_bindings.add()
        _decode(binding, row["options"], "device binding")
        ident = str(row["device_id"])
        if ident in devices or ident != binding.device_id:
            raise ValueError("EnergyManager device binding identity mismatch")
        device = _one(db, "SELECT * FROM inst_device_view WHERE id=?", ident)
        if (
            device["farm_id"] != farm_id
            or binding.farm_id != farm_id
            or binding.model_id != device["model_id"]
        ):
            raise ValueError("EnergyManager device/model crosses the Service Farm")
        model = _one(db, "SELECT device_type FROM dev_model WHERE id=?", binding.model_id)
        authoritative_type = str(model["device_type"]).strip()
        if not authoritative_type or binding.device_type:
            # The persisted options never duplicate the authoritative model type.
            # Runtime DTO projection is performed only after FK validation.
            raise ValueError("device type must be projected from authoritative dev_model")
        binding.device_type = authoritative_type
        _capability(binding)
        _power_model(binding)
        _command_options(binding)
        devices[ident] = device

    bindings: set[tuple[str, str, str, str]] = set()
    for row in _rows(
        db,
        "SELECT * FROM serv_energy_manager_point_view " "WHERE service_id=? ORDER BY id",
        service_id,
    ):
        point = result.point_bindings.add()
        _decode(point, row["options"], "point binding")
        ident = str(row["device_id"] or "")
        scope = str(row["scope"])
        if (
            point.scope != scope
            or point.device_id != ident
            or point.point_role != row["point_role"]
            or _channel_key(point.channel) != row["channel"]
        ):
            raise ValueError("EnergyManager point identity differs from typed payload")
        if point.commander_point_id and (
            scope != "DEVICE"
            or point.channel not in (energy_pb.CONTROL_CHANNEL_P, energy_pb.CONTROL_CHANNEL_Q)
            or not point.expected_commander_revision
        ):
            raise ValueError("invalid writable Commander mapping")
        if scope == "DEVICE" and ident not in devices:
            raise ValueError("EnergyManager point references an unbound device")
        if scope == "FARM" and ident:
            raise ValueError("Farm-level EnergyManager point has a device")
        if point.valid_for_s:
            _positive(point.valid_for_s, "point freshness")
        binding_key = (scope, ident, point.point_role, str(row["channel"]))
        if binding_key in bindings:
            raise ValueError("duplicate EnergyManager point role binding")
        bindings.add(binding_key)
        if point.business_point_id:
            business_point = _one(
                db,
                "SELECT dtype,unit FROM pt_business_point WHERE name=?",
                point.business_point_id,
            )
            if point.data_type != business_point["dtype"] or point.unit != business_point["unit"]:
                raise ValueError("EnergyManager point type or unit mismatch")
            if scope == "DEVICE":
                dev = devices[ident]
                point_row = db.execute(
                    "SELECT 1 FROM pt_table_view WHERE table_name=? "
                    "AND business_point_name=? LIMIT 1",
                    (dev["point_table_name"], point.business_point_id),
                ).fetchone()
                if point_row is None:
                    raise ValueError("EnergyManager point not present in device PointTable")
    for binding in result.device_bindings:
        for channel, numeric in (
            ("p", energy_pb.CONTROL_CHANNEL_P),
            ("q", energy_pb.CONTROL_CHANNEL_Q),
        ):
            if getattr(binding, f"dispatch_policy_{channel}").lower() == "read_only":
                continue
            matches = [
                p
                for p in result.point_bindings
                if p.device_id == binding.device_id
                and p.channel == numeric
                and p.commander_point_id
            ]
            if len(matches) != 1:
                raise ValueError("every writable channel requires one Commander point")
    for row in _rows(
        db, "SELECT * FROM serv_energy_trial_view WHERE service_id=? ORDER BY id", service_id
    ):
        plan = result.trial_plans.add()
        _decode(plan, row["options"], "trial plan")
        if plan.plan_id != row["id"] or plan.enabled != bool(row["enabled"]):
            raise ValueError("EnergyManager trial plan identity or permission mismatch")
        _validate_trial(plan, result)
    return result


def _validate_trial(
    plan: config_pb.TrialPlan, runtime: config_pb.EnergyManagerRuntimeConfig
) -> None:
    """发布前核对试验范围和最坏情况下的轮次总耗时。"""
    channel = _channel_key(plan.channel)
    if channel not in {"P", "Q"}:
        raise ValueError("trial requires a single control channel")
    writable = {
        device.device_id
        for device in runtime.device_bindings
        if getattr(device, f"dispatch_policy_{channel.lower()}").lower() != "read_only"
    }
    if (
        not plan.device_ids
        or len(set(plan.device_ids)) != len(plan.device_ids)
        or not set(plan.device_ids) <= writable
    ):
        raise ValueError("invalid trial device selection")
    algorithms = {
        config_pb.EnergyAllocationStrategy.Name(policy.strategy).removeprefix("ENERGY_ALLOCATION_")
        for policy in runtime.allocation_policies
        if policy.channel == plan.channel
    }
    if plan.algorithm_id not in algorithms:
        raise ValueError("trial algorithm is not configured for this channel")
    durations = (plan.max_wait_ms, plan.hold_ms, plan.recovery_ms)
    if (
        not plan.cases
        or not plan.repeats
        or not all(durations)
        or sum(durations) * len(plan.cases) * plan.repeats > plan.total_budget_ms
    ):
        raise ValueError("invalid trial duration or budget")
    for case in plan.cases:
        if (
            not math.isfinite(case.step)
            or not case.step
            or case.unit != ("kW" if channel == "P" else "kvar")
        ):
            raise ValueError("invalid trial step or unit")
        direction = (
            config_pb.ENERGY_DIRECTION_UP if case.step > 0 else config_pb.ENERGY_DIRECTION_DOWN
        )
        mode = energy_pb.CONTROL_MODE_AGC if channel == "P" else energy_pb.CONTROL_MODE_AVC
        matches = [
            p
            for p in runtime.allocation_policies
            if p.channel == plan.channel and p.direction == direction and p.control_mode == mode
        ]
        if len(matches) != 1 or (
            config_pb.EnergyAllocationStrategy.Name(matches[0].strategy)
            != "ENERGY_ALLOCATION_" + plan.algorithm_id
        ):
            raise ValueError("trial mode, algorithm or direction unavailable")
        units = {
            "wind_mean": "m/s",
            "wind_trend": "m/s²",
            "turbulence": "1",
            "pitch_angle": "deg",
            "p_meas": "kW",
            "margin": case.unit,
        }
        signals: set[str] = set()
        for bound in case.entry_ranges:
            if (
                not bound.signal.strip()
                or bound.signal in signals
                or units.get(bound.signal) != bound.unit
                or bound.window_ms >= plan.max_wait_ms
                or not bound.window_ms
                or not math.isfinite(bound.lower)
                or not math.isfinite(bound.upper)
                or bound.lower > bound.upper
            ):
                raise ValueError("invalid trial entry range")
            signals.add(bound.signal)
        if signals != units.keys():
            raise ValueError("missing trial entry signals")
        parameters: set[str] = set()
        for setting in case.settings:
            if (
                setting.parameter_id != "eta"
                or matches[0].optimization.objective != config_pb.ENERGY_OPT_BALANCED_LOADING
                or plan.algorithm_id != "OPTIMIZATION"
                or setting.unit != "1"
                or not 0 <= setting.value <= 1
                or setting.parameter_id in parameters
                or not math.isfinite(setting.value)
            ):
                raise ValueError("invalid trial parameter")
            parameters.add(setting.parameter_id)
