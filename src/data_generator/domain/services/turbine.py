"""Rigid-drive wind turbine with one electromagnetic torque actuator."""

from __future__ import annotations

import math
from collections.abc import Mapping

from data_generator.domain.model import GeneratorError
from data_generator.domain.services.common import (
    calculate_apparent_quantities,
    calculate_first_order_response,
    clamp,
    get_optional_number,
    require_number,
    validate_finite_outputs,
    validate_positive_parameters,
)
from data_generator.domain.services.weather import Weather


class Turbine:
    """Three pitch states; aerodynamic energy drives the shared rotor inertia."""

    def __init__(self, params: Mapping[str, object]) -> None:
        validate_positive_parameters(
            params,
            "rated_power_w",
            "rated_apparent_power_va",
            "rated_wind_speed_m_s",
            "rated_rotor_speed_rad_s",
            "max_rotor_speed_rad_s",
            "cut_out_speed_m_s",
            "rotor_radius_m",
            "rotor_inertia_kg_m2",
            "generator_inertia_kg_m2",
            "gear_ratio",
            "lambda_opt",
            "cp_opt",
            "generator_efficiency",
            "converter_efficiency",
            "max_generator_torque_nm",
            "torque_tau_s",
            "pitch_tau_s",
            "pitch_rate_rad_s",
            "pitch_speed_gain_s",
            "yaw_tau_s",
            "yaw_rate_rad_s",
        )
        if not (
            0
            <= require_number(params, "cut_in_speed_m_s")
            < require_number(params, "rated_wind_speed_m_s")
            < require_number(params, "cut_out_speed_m_s")
        ):
            raise GeneratorError("invalid turbine wind speed protection thresholds")
        if require_number(params, "rated_apparent_power_va") < require_number(
            params, "rated_power_w"
        ):
            raise GeneratorError("turbine apparent capacity below active rating")
        if require_number(params, "rated_rotor_speed_rad_s") >= require_number(
            params, "max_rotor_speed_rad_s"
        ):
            raise GeneratorError("turbine rated rotor speed must be less than maximum")
        require_number(params, "pitch_power_gain_rad_w", minimum=0)
        require_number(params, "shaft_damping_nm_s_rad", minimum=0)
        self.min_pitch = require_number(params, "pitch_min_rad", minimum=0)
        self.feather = require_number(params, "pitch_feather_rad")
        if self.feather <= self.min_pitch:
            raise GeneratorError("invalid turbine feathering range")
        for key in ("cp_opt", "generator_efficiency", "converter_efficiency"):
            if require_number(params, key) > (16 / 27 if key == "cp_opt" else 1):
                raise GeneratorError(f"invalid turbine efficiency: {key}")
        curve = params.get("cp_curve")
        if not isinstance(curve, list) or len(curve) < 2:
            raise GeneratorError("turbine requires a Cp curve with at least two rows")
        self.cp_curve: list[tuple[float, float]] = []
        for entry in curve:
            if not isinstance(entry, dict):
                raise GeneratorError("invalid turbine Cp curve row")
            lam = require_number(entry, "lambda", minimum=0)
            cp = require_number(entry, "cp", minimum=0)
            if cp > 16 / 27 or (self.cp_curve and lam <= self.cp_curve[-1][0]):
                raise GeneratorError("nonmonotonic or nonphysical turbine Cp curve")
            self.cp_curve.append((lam, cp))
        # 在配置生效时解析常量，模型步进只读取本代的数值快照。
        self.p = {
            key: require_number(params, key)
            for key in (
                "converter_efficiency",
                "cp_opt",
                "cut_in_speed_m_s",
                "cut_out_speed_m_s",
                "gear_ratio",
                "generator_efficiency",
                "generator_inertia_kg_m2",
                "lambda_opt",
                "max_generator_torque_nm",
                "max_rotor_speed_rad_s",
                "pitch_power_gain_rad_w",
                "pitch_rate_rad_s",
                "pitch_speed_gain_s",
                "pitch_tau_s",
                "rated_apparent_power_va",
                "rated_power_w",
                "rated_rotor_speed_rad_s",
                "rotor_inertia_kg_m2",
                "rotor_radius_m",
                "shaft_damping_nm_s_rad",
                "torque_tau_s",
                "yaw_rate_rad_s",
                "yaw_tau_s",
            )
        }
        self.p["reactive_tau_s"] = get_optional_number(params, "reactive_tau_s", 0.5)
        self.p["thermal_capacity_j_per_k"] = get_optional_number(
            params, "thermal_capacity_j_per_k", 1000000.0
        )
        self.p["cooling_w_per_k"] = get_optional_number(params, "cooling_w_per_k", 1000.0)
        rated = require_number(params, "rated_rotor_speed_rad_s")
        radius = require_number(params, "rotor_radius_m")
        rho = get_optional_number(params, "reference_air_density_kg_m3", 1.225)
        if rho <= 0:
            raise GeneratorError("reference air density must be positive")
        lam = rated * radius / require_number(params, "rated_wind_speed_m_s")
        p_available = (
            0.5
            * rho
            * math.pi
            * radius**2
            * self._cp(lam, self.min_pitch)
            * require_number(params, "rated_wind_speed_m_s") ** 3
        )
        if p_available * require_number(params, "generator_efficiency") * require_number(
            params, "converter_efficiency"
        ) < 0.95 * require_number(params, "rated_power_w"):
            raise GeneratorError("turbine rated reference point cannot produce rated power")
        self.omega = get_optional_number(params, "initial_rotor_speed_rad_s", rated)
        self.yaw = get_optional_number(params, "initial_yaw_rad", 0.0)
        self.pitch = [get_optional_number(params, "initial_pitch_rad", self.min_pitch)] * 3
        self.torque = get_optional_number(params, "initial_generator_torque_nm", 0.0)
        self.temperature = get_optional_number(params, "initial_generator_temperature_c", 25.0)
        self.reactive = 0.0
        self.last_power = 0.0
        self.fault = 0

    def _cp(self, lam: float, pitch: float) -> float:
        points = self.cp_curve
        # Extrapolate continuously at the measured Cp-curve edges. A hard zero
        # outside the tabulated TSR interval creates a fictitious power cliff.
        if lam < points[0][0]:
            x0, y0 = points[0]
            x1, y1 = points[1]
        elif lam > points[-1][0]:
            x0, y0 = points[-2]
            x1, y1 = points[-1]
        else:
            x0, y0 = points[0]
            x1, y1 = points[1]
            for left, right in zip(points, points[1:], strict=True):
                if lam <= right[0]:
                    x0, y0 = left
                    x1, y1 = right
                    break
        slope = (y1 - y0) / (x1 - x0)
        if lam < points[0][0]:
            # Do not invent increasing capture toward a stopped rotor.
            slope = max(0.0, slope)
        elif lam > points[-1][0]:
            # The high-TSR tail cannot grow beyond the last measured Cp.
            slope = min(0.0, slope)
        cp = y0 + slope * (lam - x0)
        pitch_factor = clamp(1 - (pitch - self.min_pitch) / (self.feather - self.min_pitch), 0, 1)
        return clamp(cp * pitch_factor, 0, 16 / 27)

    def advance(
        self, dt: float, weather: Weather, controls: Mapping[str, float], voltage: float
    ) -> dict[str, float | int]:
        p = self.p
        n = p["gear_ratio"]
        eta = p["generator_efficiency"] * p["converter_efficiency"]
        rated = p["rated_power_w"]
        rotor_max = p["max_rotor_speed_rad_s"]
        yaw_delta = (weather.wind_direction - self.yaw + math.pi) % (2 * math.pi) - math.pi
        yaw_rate = clamp(
            yaw_delta / p["yaw_tau_s"],
            -p["yaw_rate_rad_s"],
            p["yaw_rate_rad_s"],
        )
        self.yaw = (self.yaw + dt * yaw_rate + math.pi) % (2 * math.pi) - math.pi
        yaw_err = (weather.wind_direction - self.yaw + math.pi) % (2 * math.pi) - math.pi
        wind = weather.wind_speed * max(0, math.cos(yaw_err))
        radius = p["rotor_radius_m"]
        lam = self.omega * radius / max(wind, 0.01)
        cp = self._cp(lam, sum(self.pitch) / 3)
        pa = 0.5 * weather.air_density * math.pi * radius**2 * cp * wind**3
        wind_ok = p["cut_in_speed_m_s"] <= weather.wind_speed < p["cut_out_speed_m_s"]
        # A cut-out or overspeed trip is latched for the Generation's lifetime.
        if weather.wind_speed >= p["cut_out_speed_m_s"] or self.omega > rotor_max:
            self.fault = 1
        active = wind_ok and bool(controls.get("_grid_connected", 1)) and not self.fault
        # 调度上限采用同一风况、偏航、叶尖速比下解除限桨后的潜力。
        # 执行转矩仍由当前桨距的实际捕获功率决定，不能预支尚未捕获的能量。
        unpitched_power = (
            0.5
            * weather.air_density
            * math.pi
            * radius**2
            * self._cp(lam, self.min_pitch)
            * wind**3
        )
        available = min(
            rated,
            unpitched_power * eta,
            p["max_generator_torque_nm"] * n * self.omega * eta,
        )
        captured = min(rated, pa * eta) if active else 0.0
        mode_value = controls.get("control_mode", 0)
        if mode_value not in (0, 1, 2):
            raise GeneratorError("unknown turbine control mode")
        mode = int(mode_value)
        demand = clamp(float(controls.get("active_power_setpoint", rated)), 0, rated)
        limit = clamp(float(controls.get("power_limit_setpoint", rated)), 0, rated)
        requested = captured if mode == 0 else min(captured, demand if mode == 1 else limit)
        inertia = p["rotor_inertia_kg_m2"] + n**2 * p["generator_inertia_kg_m2"]
        if mode == 0:
            k_opt = (
                weather.air_density * math.pi * radius**5 * p["cp_opt"] / (2 * p["lambda_opt"] ** 3)
            )
            torque_target = k_opt * self.omega**2 / n
        else:
            # 仅在高于额定转速时回收多余动能。转矩不能一直紧随气动输入，
            # 否则变桨卸载时电磁转矩也同步减小，阵风累积的转动能无法释放。
            rated_speed = p["rated_rotor_speed_rad_s"]
            excess = 0.5 * inertia * max(0.0, self.omega**2 - rated_speed**2)
            reserve = eta * excess / max(dt, p["torque_tau_s"])
            commanded_power = demand if mode == 1 else limit
            # 低于额定转速时，转子可以短暂吸收变桨滞后产生的富余气动能。
            # 达到额定转速即停止蓄能，保留原超速卸载及保护逻辑。
            room = 0.5 * inertia * max(0.0, rated_speed**2 - self.omega**2)
            absorb = eta * room / max(dt, p["torque_tau_s"])
            electrical = clamp(commanded_power, max(0.0, captured - absorb), captured + reserve)
            torque_target = electrical / max(eta * n * self.omega, 0.01)
        torque_cap = min(p["max_generator_torque_nm"], rated / max(eta * n * self.omega, 0.01))
        if not active or self.fault:
            torque_target = 0.0
        self.torque = clamp(
            calculate_first_order_response(
                self.torque,
                clamp(torque_target, 0, torque_cap),
                dt,
                p["torque_tau_s"],
            ),
            0,
            torque_cap,
        )
        if mode == 0:
            pitch_target = clamp(
                self.min_pitch
                + p["pitch_speed_gain_s"] * max(0, self.omega - p["rated_rotor_speed_rad_s"])
                + p["pitch_power_gain_rad_w"] * max(0, eta * pa - requested),
                self.min_pitch,
                self.feather,
            )
        else:
            # Invert the model's linear pitch reduction of Cp to find the
            # aerodynamic capture needed at the commanded electrical power.
            # 桨距限速期间，转矩受上面的动能余量约束。
            # The tiny mechanical damping naturally slows the rotor during
            # deep curtailment; do not create an artificial nonzero electrical
            # production floor when the requested power is exactly zero.
            # Use the commanded limit, not min(available, limit).
            # Otherwise a unit already feathered to a low output cannot
            # unfeather when dispatch raises the setpoint.
            equilibrium_power = commanded_power / eta
            fraction = clamp(equilibrium_power / max(unpitched_power, 1.0), 0, 1)
            # 反算桨距只平衡稳态功率。阵风中额定转矩受限，须保留转速反馈。
            speed_error = max(0.0, self.omega - p["rated_rotor_speed_rad_s"])
            pitch_target = clamp(
                self.min_pitch
                + (self.feather - self.min_pitch) * (1 - fraction)
                + p["pitch_speed_gain_s"] * speed_error,
                self.min_pitch,
                self.feather,
            )
        if self.fault or not active:
            pitch_target = self.feather
        rates = []
        for i, beta in enumerate(self.pitch):
            rate = clamp(
                (pitch_target - beta) / p["pitch_tau_s"],
                -p["pitch_rate_rad_s"],
                p["pitch_rate_rad_s"],
            )
            self.pitch[i] = clamp(beta + dt * rate, self.min_pitch, self.feather)
            rates.append(rate)
        ta = pa / self.omega if self.omega > 0.01 and active else 0.0
        damping = p["shaft_damping_nm_s_rad"]
        old_omega = self.omega
        # A stopped rotor cannot be driven into negative speed by numerical torque lag.
        max_stopping_torque = max(0.0, (ta - damping * old_omega + inertia * old_omega / dt) / n)
        self.torque = min(self.torque, max_stopping_torque)
        # Enforce the electrical rating on the torque actuator, not on output watts.
        for _ in range(6):
            predicted = old_omega + dt * (ta - n * self.torque - damping * old_omega) / inertia
            if predicted < 0:
                raise GeneratorError("turbine integration would reverse rotor direction")
            if not active or eta * self.torque * n * predicted <= rated:
                break
            self.torque = min(self.torque, rated / (eta * n * max(predicted, 0.01)))
        predicted = old_omega + dt * (ta - n * self.torque - damping * old_omega) / inertia
        if predicted > rotor_max:
            # Protection trips the generator and applies explicit mechanical
            # braking. Avoid clipping angular velocity without an energy sink.
            self.fault = 1
            self.torque = 0.0
            brake = max(
                0.0,
                ta - damping * old_omega - inertia * (rotor_max - old_omega) / dt,
            )
            predicted = old_omega + dt * (ta - damping * old_omega - brake) / inertia
        if predicted < 0:
            raise GeneratorError("turbine integration would reverse rotor direction")
        self.omega = min(predicted, rotor_max)
        # Electrical power always follows the sole executed torque and rotor speed.
        power = eta * self.torque * n * self.omega if active and not self.fault else 0.0
        if power > rated * (1 + 1e-9):
            raise GeneratorError("turbine torque actuator violated electrical power rating")
        self.last_power = power
        q_bound = math.sqrt(max(0, p["rated_apparent_power_va"] ** 2 - power**2))
        q_target = clamp(float(controls.get("reactive_power_setpoint", 0)), -q_bound, q_bound)
        self.reactive = clamp(
            calculate_first_order_response(self.reactive, q_target, dt, p["reactive_tau_s"]),
            -q_bound,
            q_bound,
        )
        loss = (1 - eta) * self.torque * n * self.omega
        heat_capacity = p["thermal_capacity_j_per_k"]
        cooling = p["cooling_w_per_k"]
        if heat_capacity <= 0 or cooling < 0:
            raise GeneratorError("invalid turbine thermal parameters")
        self.temperature += (
            dt * (loss - cooling * (self.temperature - weather.ambient_temperature)) / heat_capacity
        )
        _, current, pf = calculate_apparent_quantities(power, self.reactive, voltage)
        return validate_finite_outputs(
            {
                "wind_speed": weather.wind_speed,
                "effective_wind_speed": wind,
                "yaw_angle": math.degrees(self.yaw),
                "yaw_error": math.degrees(yaw_err),
                "tip_speed_ratio": lam,
                "power_coefficient": cp,
                "pitch_angle_1": math.degrees(self.pitch[0]),
                "pitch_angle_2": math.degrees(self.pitch[1]),
                "pitch_angle_3": math.degrees(self.pitch[2]),
                "pitch_rate_1": math.degrees(rates[0]),
                "pitch_rate_2": math.degrees(rates[1]),
                "pitch_rate_3": math.degrees(rates[2]),
                "sim_rotor_speed": self.omega,
                "sim_generator_speed": n * self.omega,
                "shaft_torque": n * self.torque,
                "aerodynamic_power": pa,
                "aerodynamic_torque": ta,
                "available_power": available if active and not self.fault else 0.0,
                "sim_generator_torque": self.torque,
                "active_power": power,
                "reactive_power": self.reactive,
                "converter_current": current,
                "converter_losses": loss,
                "sim_power_factor": pf,
                "generator_temperature": self.temperature,
                "running_status": int(active and not self.fault),
                "fault_status": self.fault,
                "control_result": 0,
                "control_mode": mode,
                "active_power_setpoint": demand,
                "power_limit_setpoint": limit,
                "reactive_power_setpoint": q_target,
            }
        )
