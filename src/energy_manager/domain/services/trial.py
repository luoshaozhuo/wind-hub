"""Continuous entry windows and bounded trial allocations."""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass, replace
from statistics import fmean, pstdev

from energy_manager.domain.entities.device import DeviceState
from energy_manager.domain.services.allocation_planner import AllocationPlanner, AllocationSettings
from energy_manager.domain.services.optimization import Objective


@dataclass(frozen=True, slots=True)
class Criterion:
    signal: str
    lower: float
    upper: float
    seconds: float


class EntryWindow:
    """Require distinct source samples and restart coverage after gaps."""

    def __init__(self, criteria: tuple[Criterion, ...]) -> None:
        if not criteria or len({c.signal for c in criteria}) != len(criteria):
            raise ValueError("missing or duplicate trial criteria")
        if any(
            not c.signal
            or not math.isfinite(c.lower)
            or not math.isfinite(c.upper)
            or c.lower > c.upper
            or not math.isfinite(c.seconds)
            or c.seconds <= 0
            for c in criteria
        ):
            raise ValueError("invalid trial criteria")
        self.criteria = criteria
        self._history: dict[tuple[str, str], deque[tuple[float, float, float]]] = {}
        self._scope: tuple[frozenset[str], str, bool] | None = None

    def observe(
        self,
        states: tuple[DeviceState, ...],
        now: float,
        channel: str = "p",
        step: float = 1,
    ) -> dict[str, dict[str, float]] | None:
        ids = frozenset(s.definition.device_id for s in states)
        scope = (ids, channel, step > 0)
        if self._scope != scope:
            self._history.clear()
            self._scope = scope
        if (
            len(ids) != len(states)
            or channel not in {"p", "q"}
            or not math.isfinite(step)
            or not step
        ):
            self._history.clear()
            raise ValueError("invalid trial scope")
        readings: dict[str, dict[str, float]] = {}
        valid = True
        for state in states:
            device = state.definition.device_id
            values = readings[device] = {}
            for criterion in self.criteria:
                key = criterion.signal
                role = "wind_speed" if key in {"wind_mean", "turbulence", "wind_trend"} else key
                if key == "margin":
                    role = f"{channel}_meas"
                sample = state.signal(role, now)
                value = state.numeric(role, now)
                if key == "margin" and value is not None:
                    bounds = state.p_bounds if channel == "p" else state.q_bounds
                    if bounds is None:
                        value = None
                    else:
                        value = bounds.upper - value if step > 0 else value - bounds.lower
                series = self._history.setdefault((device, key), deque())
                if not sample or value is None or not math.isfinite(value):
                    series.clear()
                    valid = False
                    continue
                ts = sample.source_timestamp
                if series and (
                    ts < series[-1][0]
                    or ts > series[-1][2]
                    or (ts == series[-1][0] and value != series[-1][1])
                ):
                    series.clear()
                if not series or ts > series[-1][0]:
                    series.append((ts, value, ts + sample.valid_for_s))
                while len(series) > 1 and series[1][0] <= ts - criterion.seconds:
                    series.popleft()
                if len(series) < 2 or series[0][0] > ts - criterion.seconds:
                    valid = False
                    continue
                samples = [point[1] for point in series]
                if key == "wind_mean":
                    value = fmean(samples)
                elif key == "turbulence":
                    mean = fmean(samples)
                    value = pstdev(samples) / mean if mean > 0 else math.inf
                elif key == "wind_trend":
                    value = (samples[-1] - samples[0]) / (ts - series[0][0])
                elif any(not criterion.lower <= v <= criterion.upper for v in samples):
                    valid = False
                if not criterion.lower <= value <= criterion.upper:
                    valid = False
                values[key] = value
        return readings if valid and readings else None


def trial_allocation(
    states: tuple[DeviceState, ...],
    channel: str,
    baseline: dict[str, float],
    step: float,
    settings: AllocationSettings,
    parameters: dict[str, float],
    now: float,
) -> dict[str, float]:
    """Reallocate only the confirmed group from its fresh normal allocation."""
    ids = {s.definition.device_id for s in states}
    if (
        not ids
        or len(ids) != len(states)
        or ids != set(baseline)
        or not all(math.isfinite(v) for v in baseline.values())
        or not step
        or not math.isfinite(step)
    ):
        raise ValueError("invalid trial step or membership")
    if parameters:
        if (
            set(parameters) != {"eta"}
            or settings.strategy is not Objective.BALANCED_LOADING
            or not 0 <= parameters["eta"] <= 1
        ):
            raise ValueError("trial parameter not registered for this algorithm")
        settings = replace(settings, eta=parameters["eta"])
    if settings.optimizer_weights is not None:
        settings = replace(
            settings, optimizer_weights={d: settings.optimizer_weights[d] for d in ids}
        )
    target = math.fsum(baseline.values()) + step
    plan = AllocationPlanner().plan(
        channel=channel, requested=target, states=states, now=now, settings=settings
    )
    if abs(plan.unmet) > settings.tolerance or not all(d.participating for d in plan.devices):
        raise ValueError("unavailable trial group or insufficient adjustment margin")
    results = plan.setpoints()
    if set(results) != ids or abs(math.fsum(results.values()) - target) > settings.tolerance:
        raise ValueError("incomplete trial dispatch")
    return results
