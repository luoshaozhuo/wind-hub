"""应用层设备状态更新：按有效源样本构建不可变领域快照。"""

from __future__ import annotations

import math
from collections import defaultdict
from types import MappingProxyType

from energy_manager.domain.entities.device import (
    DeviceDefinition,
    DeviceState,
)
from energy_manager.domain.exceptions import DeviceStateError
from energy_manager.domain.services.filters import FirstOrderFilter
from energy_manager.domain.services.power_models import (
    PowerModelError,
    WindPowerCurve,
)
from energy_manager.domain.value_objects.device import (
    DeviceType,
    Interval,
    Sample,
)


class DeviceStateUpdater:
    """按设备缓存最新原始样本，在状态槽产生一致快照。"""

    def __init__(self) -> None:
        self._latest: dict[str, dict[str, Sample]] = defaultdict(dict)
        self._revisions: dict[str, int] = {}
        self._filters: dict[tuple[str, str], FirstOrderFilter] = {}

    def ingest(self, device_id: str, role: str, sample: Sample) -> bool:
        if not device_id or not role:
            raise DeviceStateError("device/role missing")
        if not math.isfinite(sample.source_timestamp):
            return False
        incoming = self._latest[device_id]
        previous = incoming.get(role)
        if previous is not None and sample.source_timestamp <= previous.source_timestamp:
            return False
        incoming[role] = sample
        return True

    def discard(self, device_id: str, role: str) -> None:
        self._latest[device_id].pop(role, None)
        self._filters.pop((device_id, role), None)

    def build(
        self,
        definition: DeviceDefinition,
        *,
        now: float,
        pending_p: Interval | None = None,
        pending_q: Interval | None = None,
    ) -> DeviceState:
        if not math.isfinite(now):
            raise DeviceStateError("invalid state timestamp")
        signals = dict(self._latest.get(definition.device_id, ()))
        diagnostics: list[str] = []
        for role, filtered_role, tau in (
            ("p_meas", "p_filt", definition.t_p_filt),
            ("q_meas", "q_filt", definition.t_q_filt),
        ):
            sample = signals.get(role)
            key = (definition.device_id, role)
            filt = self._filters.get(key)
            if filt is None:
                filt = self._filters[key] = FirstOrderFilter(tau)
            if sample is None or not sample.valid_at(now) or isinstance(sample.value, bool | str):
                filt.reset()
                continue
            previous = filt.state
            if previous is not None and sample.source_timestamp < previous.source_timestamp:
                diagnostics.append(f"BACKWARD_SOURCE_TIMESTAMP:{role}")
                filt.reset()
                continue
            if previous is None or sample.source_timestamp > previous.source_timestamp:
                result = filt.update(float(sample.value), sample.source_timestamp)
            else:
                result = previous
            signals[filtered_role] = Sample(
                result.value, result.source_timestamp, "GOOD", sample.valid_for_s
            )
        # 可用功率优先来自有效设备报告；理论功率单独保留。
        observed_avail = signals.get("p_avail_rep")
        if observed_avail is not None and observed_avail.valid_at(now):
            if isinstance(observed_avail.value, bool | str) or observed_avail.value < 0:
                diagnostics.append("INVALID_AVAILABLE_POWER_REPORT")
            else:
                signals["p_avail"] = observed_avail
        model = definition.power_model
        if model is not None:
            try:
                if isinstance(model, WindPowerCurve):
                    wind = signals.get("wind_speed")
                    if wind is None or not wind.valid_at(now) or isinstance(wind.value, bool | str):
                        raise PowerModelError("wind measurement invalid")
                    p_th = model.theoretical(float(wind.value))
                    model_timestamp = wind.source_timestamp
                    model_valid_for = wind.valid_for_s
                else:
                    irradiance = signals.get("irradiance")
                    temperature = signals.get("module_temperature")
                    if (
                        irradiance is None
                        or temperature is None
                        or not irradiance.valid_at(now)
                        or not temperature.valid_at(now)
                        or isinstance(irradiance.value, bool | str)
                        or isinstance(temperature.value, bool | str)
                    ):
                        raise PowerModelError("PV inputs invalid")
                    p_th = model.theoretical(float(irradiance.value), float(temperature.value))
                    model_timestamp = min(irradiance.source_timestamp, temperature.source_timestamp)
                    model_valid_for = min(irradiance.valid_for_s, temperature.valid_for_s)
                signals["p_th"] = Sample(p_th, model_timestamp, "GOOD", model_valid_for)
                if "p_avail" not in signals:
                    gamma = signals.get("gamma_p")
                    if isinstance(model, WindPowerCurve) and model.contains_internal_derating:
                        estimate = p_th
                    elif (
                        gamma is not None
                        and gamma.valid_at(now)
                        and not isinstance(gamma.value, bool | str)
                        and 0 <= gamma.value <= 1
                        and definition.p_rated is not None
                    ):
                        estimate = min(p_th, float(gamma.value) * definition.p_rated)
                        model_timestamp = min(model_timestamp, gamma.source_timestamp)
                        model_valid_for = min(model_valid_for, gamma.valid_for_s)
                    else:
                        estimate = None
                    if estimate is not None:
                        signals["p_avail"] = Sample(
                            estimate, model_timestamp, "GOOD", model_valid_for
                        )
            except PowerModelError as exc:
                diagnostics.append(f"UNVERIFIED_POWER_MODEL:{exc}")
        p_bounds: Interval | None = None
        q_bounds: Interval | None = None
        try:
            initial_p, initial_q = definition.capability.rectangle(
                definition.capability_policy,
                p_reserve=definition.p_reserve,
                q_reserve=definition.q_reserve,
            )
            p_bounds = initial_p.intersect(Interval(definition.p_lo, definition.p_hi))
            q_bounds = initial_q.intersect(Interval(definition.q_lo, definition.q_hi))
            # 有效设备报告值只可收紧物理及控制区间，不推断额定可用功率。
            for role, channel, side in (
                ("p_min_rep", "p", "lower"),
                ("p_max_rep", "p", "upper"),
                ("p_avail", "p", "upper"),
                ("q_min_rep", "q", "lower"),
                ("q_max_rep", "q", "upper"),
            ):
                report = signals.get(role)
                if report is None or not report.valid_at(now):
                    continue
                if isinstance(report.value, bool | str):
                    raise DeviceStateError(f"invalid numeric capability report: {role}")
                bound = float(report.value)
                current = p_bounds if channel == "p" else q_bounds
                narrowed = current.intersect(
                    Interval(bound, max(bound, current.upper))
                    if side == "lower"
                    else Interval(min(bound, current.lower), bound)
                )
                if channel == "p":
                    p_bounds = narrowed
                else:
                    q_bounds = narrowed
            if definition.device_type.upper() in {DeviceType.TURBINE, DeviceType.PHOTOVOLTAIC} and (
                (available := signals.get("p_avail")) is None or not available.valid_at(now)
            ):
                raise DeviceStateError("generation available power unverified")
            if definition.device_type == DeviceType.ENERGY_STORAGE:
                charge = signals.get("p_ch_max")
                discharge = signals.get("p_dis_max")
                if (
                    charge is None
                    or discharge is None
                    or not charge.valid_at(now)
                    or not discharge.valid_at(now)
                    or isinstance(charge.value, bool | str)
                    or isinstance(discharge.value, bool | str)
                    or charge.value < 0
                    or discharge.value < 0
                ):
                    raise DeviceStateError("storage charge/discharge permissions unverified")
                p_bounds = p_bounds.intersect(
                    Interval(-float(charge.value), float(discharge.value))
                )
        except DeviceStateError as exc:
            p_bounds = q_bounds = None
            diagnostics.append(str(exc))
        # 状态与在途范围必须联合可行；不以执行已受理替代实际达到。
        if p_bounds is not None and q_bounds is not None:
            p_possible = (
                Interval(
                    min(p_bounds.lower, pending_p.lower),
                    max(p_bounds.upper, pending_p.upper),
                )
                if pending_p is not None
                else p_bounds
            )
            q_possible = (
                Interval(
                    min(q_bounds.lower, pending_q.lower),
                    max(q_bounds.upper, pending_q.upper),
                )
                if pending_q is not None
                else q_bounds
            )
            if not all(
                definition.capability.contains(p, q)
                for p in (p_possible.lower, p_possible.upper)
                for q in (q_possible.lower, q_possible.upper)
            ):
                diagnostics.append("UNSAFE_PQ_TRANSITION")
                p_bounds = q_bounds = None
        # 当前实际运行点已超出物理能力时不发放常规控制许可。
        if p_bounds is not None and q_bounds is not None:
            measured_p = signals.get("p_meas")
            measured_q = signals.get("q_meas")
            if (
                measured_p is not None
                and measured_q is not None
                and measured_p.valid_at(now)
                and measured_q.valid_at(now)
                and not isinstance(measured_p.value, bool | str)
                and not isinstance(measured_q.value, bool | str)
                and not definition.capability.contains(
                    float(measured_p.value), float(measured_q.value)
                )
            ):
                diagnostics.append("ACTUAL_OUTSIDE_PHYSICAL_CAPABILITY")
                p_bounds = q_bounds = None
        revision = self._revisions.get(definition.device_id, 0) + 1
        self._revisions[definition.device_id] = revision
        remote = (
            signals.get("local_state_rep") is not None
            and signals["local_state_rep"].valid_at(now)
            and signals["local_state_rep"].value == "REMOTE"
        )
        local = signals.get("local_state_rep")
        locally_owned = local is not None and local.valid_at(now) and local.value == "LOCAL"

        def owner_for(channel: str) -> str:
            external = signals.get("p_external" if channel == "p" else "q_external")
            if locally_owned:
                return "LOCAL"
            if external is not None and external.valid_at(now):
                if external.value is True:
                    return "EXTERNAL"
                if external.value is False and remote:
                    return "ENERGY_MANAGER"
            return "UNKNOWN"

        return DeviceState(
            definition=definition,
            signals=MappingProxyType(signals),
            state_revision=revision,
            state_timestamp=now,
            p_bounds=p_bounds,
            q_bounds=q_bounds,
            owner_p=owner_for("p"),
            owner_q=owner_for("q"),
            diagnostics=tuple(diagnostics),
            pending_p=pending_p,
            pending_q=pending_q,
        )
