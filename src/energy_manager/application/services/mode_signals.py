"""五类控制模式各自的测量滤波及 RoCoF 数据准备。

只处理已经声明单位及测点来源的源信号；时间和质量无效时不把最后
滤波值冒充本轮有效反馈。模式间绝不共用滤波器历史。
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass

from energy_manager.application.dto.control_input import Mode
from energy_manager.domain.services.filters import FrequencyDerivative, SignalError
from energy_manager.domain.services.signal_processing import (
    LowPassOperator,
    SignalPipeline,
    SignalValue,
)
from energy_manager.domain.value_objects.device import Sample


class MeasurementError(ValueError):
    """模式输入测量不满足有效期、质量或源时标契约。"""


@dataclass(frozen=True, slots=True)
class ModeSignalConfig:
    mode: Mode
    p_time_s: float
    q_time_s: float
    u_time_s: float
    f_time_s: float
    rocof_time_s: float

    def __post_init__(self) -> None:
        if not all(
            math.isfinite(value) and value >= 0
            for value in (
                self.p_time_s,
                self.q_time_s,
                self.u_time_s,
                self.f_time_s,
                self.rocof_time_s,
            )
        ):
            raise MeasurementError("invalid independent mode filter time constants")


@dataclass(frozen=True, slots=True)
class ModeSignalSnapshot:
    mode: Mode
    signals: Mapping[str, Sample]

    def values_at(self, now: float) -> dict[str, float]:
        """仅公布在当前 UTC 时刻仍有效的数值，缺失字段不返回 0。"""
        return {
            name: float(value.value)
            for name, value in self.signals.items()
            if value.valid_at(now) and not isinstance(value.value, bool | str)
        }


class ModeSignalBank:
    """每个模式每个测点独立滤波，因源时标重复不发生第二次更新。"""

    def __init__(self, configs: tuple[ModeSignalConfig, ...]) -> None:
        self._config = {config.mode: config for config in configs}
        if len(configs) != len(self._config):
            raise MeasurementError("duplicate mode signal configuration")
        self._filters = {
            (config.mode, role): SignalPipeline((LowPassOperator(tau),))
            for config in configs
            for role, tau in (
                ("p_meas", config.p_time_s),
                ("q_meas", config.q_time_s),
                ("u_meas", config.u_time_s),
                ("f_meas", config.f_time_s),
            )
        }
        self._last: dict[tuple[Mode, str], SignalValue] = {}
        self._raw: dict[tuple[Mode, str], float] = {}
        self._derivatives = {
            config.mode: FrequencyDerivative(config.rocof_time_s) for config in configs
        }

    def reset(self, mode: Mode | None = None) -> None:
        modes = tuple(self._config) if mode is None else (mode,)
        for target in modes:
            for key, pipeline in self._filters.items():
                if key[0] is target:
                    pipeline.reset()
                    self._last.pop(key, None)
                    self._raw.pop(key, None)
            if target in self._derivatives:
                self._derivatives[target].reset()

    def reset_power(self, axis: str) -> None:
        """来源时钟独立，切换时清除该轴各模式的滤波历史。"""
        for mode in self._config:
            key = (mode, axis + "_meas")
            self._filters[key].reset()
            self._last.pop(key, None)
            self._raw.pop(key, None)

    def prepare(
        self,
        mode: Mode,
        incoming: Mapping[str, Sample],
        *,
        now: float,
    ) -> ModeSignalSnapshot:
        if mode not in self._config or not math.isfinite(now):
            raise MeasurementError("unknown mode or invalid time")
        results: dict[str, Sample] = {}
        for role, output, unit in (
            ("p_meas", "p_filt", "kW"),
            ("q_meas", "q_filt", "kvar"),
            ("u_meas", "u_filt", "V"),
            ("f_meas", "f_filt", "Hz"),
        ):
            sample = incoming.get(role)
            key = (mode, role)
            pipeline = self._filters[key]
            if sample is None or not sample.valid_at(now) or isinstance(sample.value, bool | str):
                pipeline.reset()
                self._last.pop(key, None)
                self._raw.pop(key, None)
                if role == "f_meas":
                    self._derivatives[mode].reset()
                continue
            previous = self._last.get(key)
            if previous is not None and sample.source_timestamp < previous.source_timestamp:
                # 拒绝乱序观测，不允许其清空较新有效采样的历史。
                raise MeasurementError(f"backward source timestamp for {role}")
            if previous is not None and sample.source_timestamp == previous.source_timestamp:
                if float(sample.value) != self._raw[key]:
                    raise MeasurementError(f"conflicting duplicate sample for {role}")
                filtered = previous
            else:
                filtered = pipeline.apply(
                    SignalValue(float(sample.value), sample.source_timestamp, unit)
                )
                self._last[key] = filtered
                self._raw[key] = float(sample.value)
            results[output] = Sample(
                filtered.value, sample.source_timestamp, "GOOD", sample.valid_for_s
            )
            if role == "f_meas" and (
                previous is None or sample.source_timestamp > previous.source_timestamp
            ):
                try:
                    derivative = self._derivatives[mode].update(
                        filtered.value, sample.source_timestamp
                    )
                except SignalError as exc:
                    raise MeasurementError("invalid frequency derivative input") from exc
                if derivative is not None:
                    results["df_dt_filt"] = Sample(
                        derivative.value,
                        sample.source_timestamp,
                        "GOOD",
                        sample.valid_for_s,
                    )
            elif role == "f_meas":
                derivative = self._derivatives[mode].state
                if derivative is not None:
                    results["df_dt_filt"] = Sample(
                        derivative.value,
                        derivative.source_timestamp,
                        "GOOD",
                        sample.valid_for_s,
                    )
        return ModeSignalSnapshot(mode, results)
