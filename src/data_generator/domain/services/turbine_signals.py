"""标准调试风机的统计量与辅助测量。状态随设备实例和仿真代次隔离。"""

import math
from collections import deque
from collections.abc import Mapping

from data_generator.domain.model import GeneratorError


class Window:
    """按实际步长加权，启动不足一个窗口时仅使用已采集时段。"""

    def __init__(self, seconds: float) -> None:
        self.seconds = seconds
        self.samples: deque[tuple[float, float, float, float]] = deque()
        self.elapsed = 0.0
        self.integrals = [0.0] * 3

    def add(self, dt: float, wind: float, p: float, q: float) -> tuple[float, float, float]:
        if not math.isfinite(dt) or dt <= 0:
            raise GeneratorError("invalid rolling sample duration")
        self.samples.append((dt, wind, p, q))
        self.elapsed += dt
        for i, value in enumerate((wind, p, q)):
            self.integrals[i] += dt * value
        while self.elapsed > self.seconds:
            length, a, b, c = self.samples.popleft()
            removed = min(length, self.elapsed - self.seconds)
            for i, value in enumerate((a, b, c)):
                self.integrals[i] -= removed * value
            self.elapsed -= removed
            if length > removed:
                self.samples.appendleft((length - removed, a, b, c))
                break
        x, y, z = self.integrals
        return x / self.elapsed, y / self.elapsed, z / self.elapsed


class TurbineSignals:
    """平衡三相、忽略站内线损。油温和机舱温度只用于调试，累计量从本次启动计。"""

    def __init__(self) -> None:
        self.windows = {n: Window(n) for n in (10, 60)}
        self.energy = 0.0
        self.stopped = False
        self.oil: float | None = None
        self.nacelle: float | None = None

    def sample(
        self,
        dt: float,
        outputs: Mapping[str, float | int | bool],
        commands: Mapping[str, float],
        *,
        rated: float,
        minimum_pitch: float,
        ambient: float,
        voltage: float,
    ) -> dict[str, float | int | bool]:
        p, q = outputs["active_power"], outputs["reactive_power"]
        load = min(1.0, max(0.0, p / rated))
        self.energy += max(p, 0.0) * dt / 3600000
        if self.oil is None or self.nacelle is None:
            self.oil = self.nacelle = ambient
        self.oil += (ambient + 35 * load - self.oil) * (-math.expm1(-dt / 600))
        self.nacelle += (ambient + 8 * load - self.nacelle) * (-math.expm1(-dt / 180))
        remote = bool(outputs["remote_control_enabled"])
        limit = outputs["power_limit_setpoint"]
        values: dict[str, float | int | bool] = {
            "minimum_pitch": math.degrees(minimum_pitch),
            "gear_oil_temperature": self.oil,
            "nacelle_temperature": self.nacelle,
            "ambient_temperature": ambient,
            "energy_total": self.energy,
            "converter_voltage": voltage,
            "local_control": not remote,
            "self_limited": limit < rated and outputs["control_mode"] == 2 and remote,
            "local_limited": not remote and outputs["control_mode"] == 2 and limit < rated,
            "remote_limited": remote
            and outputs["control_mode"] == 1
            and outputs["active_power_setpoint"] < rated,
            "limit_stop": self.stopped,
            "automatic_limit": limit if outputs["control_mode"] == 2 and remote else rated,
            "inertia_limit": limit if outputs["control_mode"] == 2 else rated,
            "inertia_target": commands.get("inertia_target", rated),
            "inertia_mode": int(commands.get("inertia_mode", 0)),
            "reactive_blocked": int(commands.get("reactive_blocked", 0)),
            # 采用厂商无效值回落参数，不模拟复位动作。
            "active_ramp": 5.0,
            "reset_pulse": False,
        }
        for pulse in ("start", "stop"):
            values[pulse + "_pulse"] = bool(commands.get(pulse + "_pulse", 0))
        for n, window in self.windows.items():
            w, active, reactive = window.add(dt, outputs["wind_speed"], p, q)
            values[f"wind_speed_avg_{n}s"] = w
            values[f"active_power_avg_{n}s"] = active
            values[f"reactive_power_avg_{n}s"] = reactive
        return values
