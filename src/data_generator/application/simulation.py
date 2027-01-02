"""One simulation execution path for physical and random device models."""

from __future__ import annotations

import math
from collections import defaultdict

from data_generator.application.models import generate_values
from data_generator.application.physical_engine import PhysicalEngine
from data_generator.domain.model import GeneratorError, Scalar
from data_generator.domain.scenario import Scenario
from data_generator.domain.services.random import generate as generate_configured_random


class _SensorTable:
    """同源浮点测量的共享系数表，保留每台设备的独立物理输入。"""

    def __init__(
        self,
        variable: str,
        coefficients: tuple[tuple[float, float, float, float, float, float], ...],
    ) -> None:
        self.variable = variable
        self.coefficients = coefficients
        self.noise = [0.0] * len(coefficients)
        self._scratch = [0.0] * len(coefficients)
        self._by_source: dict[float, tuple[Scalar, ...]] = {}

    def render(
        self, results: dict[str, dict[str, float | int]], instant: float
    ) -> dict[str, tuple[Scalar, ...]]:
        """仅在本步源值完全相同时共享不可变元组，不共享模型状态。"""
        noise = self.noise
        for i, (_, _, amplitude, period, phase, _) in enumerate(self.coefficients):
            noise[i] = amplitude * math.sin(2 * math.pi * instant / period + phase)
        frames: dict[str, tuple[Scalar, ...]] = {}
        by_source = self._by_source
        by_source.clear()
        for device, signals in results.items():
            if self.variable not in signals:
                raise GeneratorError(
                    f"physical model does not provide output: {device}.{self.variable}"
                )
            source = float(signals[self.variable])
            values = by_source.get(source) if source else None
            if values is None:
                row = self._scratch
                for i, (gain, offset, _, _, _, limit) in enumerate(self.coefficients):
                    value = source * gain + offset + noise[i]
                    if not math.isfinite(value) or abs(value) > limit:
                        raise GeneratorError("invalid derived physical value")
                    row[i] = value
                values = tuple(row)
                by_source[source] = values
            frames[device] = values
        return frames


def _compile_table(scenario: Scenario, names: dict[str, tuple[str, ...]]) -> _SensorTable | None:
    """只对同一有序点表、同一源和相同转换参数启用共享计算。"""
    if not names:
        return None
    first = next(iter(names))
    points = names[first]
    if not points or any(keys != points for keys in names.values()):
        return None
    variable = scenario.points[first, points[0]].get("variable_id")
    if not variable:
        return None
    coefficients = []
    for point in points:
        meta = scenario.points[first, point]
        if (
            set(meta) != {"data_type", "variable_id", "derived"}
            or meta["variable_id"] != variable
            or meta["data_type"] not in ("float32", "float64")
        ):
            return None
        if any(scenario.points[d, point] is not meta for d in names):
            return None
        c = meta["derived"]
        limit = 3.4028234663852886e38 if meta["data_type"] == "float32" else math.inf
        coefficients.append(
            (
                float(c["gain"]),
                float(c["offset"]),
                float(c["amplitude"]),
                float(c["period_seconds"]),
                float(c["phase"]),
                limit,
            )
        )
    return _SensorTable(variable, tuple(coefficients))


class SimulationCoordinator:
    """Advance a Generation consistently even when scheduler periods are skipped."""

    def __init__(self, scenario: Scenario) -> None:
        self._scenario = scenario
        self.physical = (
            PhysicalEngine(scenario)
            if any(model.get("kind") == "physical" for model in scenario.models.values())
            else None
        )
        self._random_points = {
            key: value
            for key, value in scenario.points.items()
            if isinstance(value.get("model"), dict)
        }

        self._keys: dict[str, list[tuple[str, str]]] = defaultdict(list)
        for key in scenario.points:
            self._keys[key[0]].append(key)
        # Settings 的一对一输出按点名排序，避免每帧都重排。
        for keys in self._keys.values():
            keys.sort()
        self.names = {device: tuple(k[1] for k in keys) for device, keys in self._keys.items()}
        self._table = (
            _compile_table(scenario, self.names)
            if self.physical is not None
            and not self._random_points
            and self.physical.models.keys() == self.names.keys()
            else None
        )

    def advance(self, step: int, interval: float, seed: int) -> dict[str, tuple[Scalar, ...]]:
        """生成最终可交付的设备快照，中间步由调度器只推进状态。"""
        if self.physical is None:
            values = (
                generate_configured_random(step, self._random_points)
                if self._scenario.models
                else generate_values(seed, step, self._scenario.points)
            )
        elif self._table is not None:
            return self._table.render(self.physical.advance_state(interval, step), step * interval)
        else:
            values = self.physical.advance(interval, step)
            if self._random_points:
                values.update(generate_configured_random(step, self._random_points))
        return {device: tuple(map(values.__getitem__, keys)) for device, keys in self._keys.items()}
