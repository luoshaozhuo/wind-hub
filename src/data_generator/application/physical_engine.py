"""Deterministic coordinator; device equations stay in separate modules."""

from __future__ import annotations

import math
from collections.abc import Mapping

from data_generator.application.output_mapping import dcems_work_mode, encode_iec104_physical
from data_generator.domain.model import GeneratorError, Scalar, validate_scalar
from data_generator.domain.scenario import Scenario
from data_generator.domain.services.bess import BESS
from data_generator.domain.services.common import (
    get_optional_number,
    require_mapping,
    require_number,
)
from data_generator.domain.services.grid import Grid
from data_generator.domain.services.ppc import PPC
from data_generator.domain.services.pv import PV
from data_generator.domain.services.station import StationDispatch
from data_generator.domain.services.turbine import Turbine
from data_generator.domain.services.turbine_signals import TurbineSignals
from data_generator.domain.services.weather import Weather, WeatherModel


class PhysicalEngine:
    """One engine per Generation; instances and random state never cross generations."""

    def __init__(self, scenario: Scenario) -> None:
        self.scenario = scenario
        self.auxiliary: dict[str, TurbineSignals] = {}
        self.weather = {
            name: WeatherModel(name, require_mapping(raw, f"weather.{name}"))
            for name, raw in scenario.weather.items()
        }
        self.models: dict[str, Turbine | PV | BESS | Grid | PPC] = {}
        self.kinds: dict[str, str] = {}
        self.params: dict[str, Mapping[str, object]] = {}
        self.weather_refs: dict[str, str] = {}
        self.controller_modes: dict[str, str] = {}
        self.inputs: dict[str, dict[str, float]] = {}
        self.last: dict[str, dict[str, float | int]] = {}
        self._ppc_ids: list[str] = []
        self.dispatch: StationDispatch | None = None
        self._peers: set[str] = set()
        self._grid_ids: list[str] = []
        factories: Mapping[str, type[Turbine | PV | BESS | Grid | PPC]] = {
            "wtg": Turbine,
            "pv": PV,
            "bess": BESS,
            "grid": Grid,
            "ppc": PPC,
        }
        for device in sorted(scenario.devices):
            binding = scenario.bindings.get(device)
            if not isinstance(binding, Mapping):
                raise GeneratorError(f"physical scenario device binding absent: {device}")
            model_ref = binding.get("model_ref")
            raw = scenario.models.get(str(model_ref))
            if raw is None:
                raise GeneratorError(f"physical model reference missing: {model_ref}")
            definition = require_mapping(raw, f"models.{model_ref}")
            if definition.get("kind") == "random":
                continue
            if definition.get("kind") != "physical":
                raise GeneratorError("unsupported configured model kind")
            kind = str(definition.get("device_kind"))
            if kind == "dispatch":
                self._peers.add(device)
                continue
            factory = factories.get(kind)
            if factory is None:
                raise GeneratorError(f"unsupported physical model kind: {kind}")
            params = require_mapping(definition.get("parameters"), f"models.{model_ref}.parameters")
            instance = factory(params)
            self.models[device] = instance
            self.kinds[device] = kind
            self.params[device] = params
            self.inputs[device] = {}
            self.controller_modes[device] = str(definition.get("controller_mode", "local"))
            if self.controller_modes[device] not in {"local", "ppc"}:
                raise GeneratorError("invalid model control ownership")
            if "simulate_remote" in params:
                if (
                    kind != "wtg"
                    or type(params["simulate_remote"]) is not bool
                    or self.controller_modes[device] != "local"
                ):
                    raise GeneratorError("invalid simulated remote configuration")
                self.auxiliary[device] = TurbineSignals()
                if params["simulate_remote"]:
                    self.inputs[device].update(control_mode=1.0, remote_control_enabled=1.0)
            if kind in {"wtg", "pv", "bess"}:
                weather_ref = definition.get("weather_ref")
                if not isinstance(weather_ref, str) or weather_ref not in self.weather:
                    raise GeneratorError(f"missing physical weather reference: {device}")
                self.weather_refs[device] = weather_ref
            elif kind == "grid":
                self._grid_ids.append(device)
                if "dispatch_steps" in params:
                    self.dispatch = StationDispatch(params["dispatch_steps"])
            else:
                self._ppc_ids.append(device)
            self.last[device] = {
                "active_power": 0.0,
                "reactive_power": 0.0,
                "rated_apparent_power": (
                    get_optional_number(params, "rated_apparent_power_va", 0.0)
                    if kind == "wtg"
                    else get_optional_number(params, "inverter_rated_apparent_power_va", 0.0)
                    if kind == "pv"
                    else (
                        get_optional_number(params, "pcs_rated_apparent_power_va", 0.0)
                        if params.get("reactive_support_enabled")
                        else 0.0
                    )
                    if kind == "bess"
                    else 0.0
                ),
            }
        if len(self._grid_ids) > 1 or len(self._ppc_ids) > 1:
            raise GeneratorError("one grid equivalent and one PPC per physical scenario")
        if self._peers and not self.dispatch:
            raise GeneratorError("dispatch device requires a schedule")
        if self.dispatch and self._ppc_ids:
            raise GeneratorError("conflicting plant controllers")
        controlled: set[str] = set()
        for ppc_id in self._ppc_ids:
            ppc = self.models[ppc_id]
            if not isinstance(ppc, PPC) or any(
                self.kinds.get(device_id) not in {"wtg", "pv", "bess"} for device_id in ppc.devices
            ):
                raise GeneratorError(
                    "PPC participants must be physical generation or storage devices"
                )
            controlled.update(ppc.devices)
        for device, mode in self.controller_modes.items():
            if self.kinds[device] not in {"wtg", "pv", "bess"}:
                continue
            if (mode == "ppc") != (device in controlled):
                raise GeneratorError("PPC device control ownership does not match participation")
            if (
                mode == "ppc"
                and self.kinds[device] == "bess"
                and self.params[device].get("control_strategy") != "power_demand"
            ):
                raise GeneratorError("PPC BESS power dispatch requires power_demand strategy")
        self.last_grid: dict[str, float | int] = {
            "grid_frequency": 50.0,
            "grid_voltage": 690.0,
            "frequency_nominal": 50.0,
        }
        if self._grid_ids:
            grid = self.params[self._grid_ids[0]]
            self.last_grid = {
                "grid_frequency": require_number(grid, "nominal_frequency_hz"),
                "grid_voltage": require_number(grid, "nominal_voltage_v"),
                "frequency_nominal": require_number(grid, "nominal_frequency_hz"),
            }

    def set_inputs(self, device: str, values: Mapping[str, float]) -> None:
        """Stage-3 RPC may call this only after authorization and atomic validation."""
        if device not in self.models:
            raise GeneratorError("unknown physical device")
        candidate: dict[str, float] = {}
        for key, value in values.items():
            if type(value) not in (int, float):
                raise GeneratorError("model input must be numeric")
            candidate[key] = float(validate_scalar(float(value), "float64"))
        self.inputs[device].update(candidate)

    def set_weather_inputs(self, weather_id: str, values: Mapping[str, float]) -> None:
        """Apply a previously validated batch to one shared weather state."""
        weather = self.weather.get(weather_id)
        if weather is None:
            raise GeneratorError("weather reference not found")
        if "wind_speed_mean" in values:
            weather.mean = values["wind_speed_mean"]
        if "turbulence_intensity" in values:
            weather.turbulence = values["turbulence_intensity"]
        if "wind_direction" in values:
            weather.direction = math.radians(values["wind_direction"])

    def _device_capacity(self, device: str) -> tuple[float, float]:
        p = self.params[device]
        kind = self.kinds[device]
        if kind == "wtg":
            return 0.0, require_number(p, "rated_power_w")
        if kind == "pv":
            return 0.0, require_number(p, "inverter_rated_power_w")
        return (
            -require_number(p, "pcs_rated_active_power_w"),
            require_number(p, "pcs_rated_active_power_w"),
        )

    def advance_state(self, dt: float, step: int) -> dict[str, dict[str, float | int]]:
        """Weather once, PPC from previous feedback, devices, then present-step grid."""
        if dt <= 0 or step < 1:
            raise GeneratorError("invalid physical step")
        climates: dict[str, Weather] = {
            name: model.advance(dt, step * dt) for name, model in sorted(self.weather.items())
        }
        dispatch: dict[str, dict[str, float]] = {}
        results: dict[str, dict[str, float | int]] = {}
        for device in self._ppc_ids:
            ppc = self.models[device]
            if not isinstance(ppc, PPC):
                raise GeneratorError("invalid PPC model instance")
            limits = {name: self._device_capacity(name) for name in ppc.devices}
            dispatch, results[device] = ppc.advance(
                dt, self.last, self.last_grid, self.inputs[device], limits
            )
        grid_online = all(
            int(self.inputs[device].get("grid_connected", 1)) == 1 for device in self._grid_ids
        )
        voltage = float(self.last_grid.get("grid_voltage", 690.0))
        if voltage <= 0:
            voltage = 690.0
        for device in sorted(self.models):
            kind = self.kinds[device]
            if kind not in {"wtg", "pv", "bess"}:
                continue
            instance = self.models[device]
            controls = dict(self.inputs[device])
            controls["_grid_connected"] = float(grid_online)
            if self.controller_modes[device] == "ppc":
                if device not in dispatch:
                    raise GeneratorError("PPC control configured but no assignment was delivered")
                controls.update(dispatch[device])
                if kind == "wtg":
                    controls["control_mode"] = 1.0
            if device in self.auxiliary:
                auxiliary = self.auxiliary[device]
                if controls.get("stop_pulse") == 1:
                    auxiliary.stopped = True
                elif (
                    controls.get("start_pulse") == 1
                    and controls.get("remote_control_enabled") == 1
                    and not controls.get("maintenance_mode")
                    and not controls.get("test_mode")
                ):
                    auxiliary.stopped = False
                for pulse in ("start_pulse", "stop_pulse"):
                    self.inputs[device].pop(pulse, None)
                if auxiliary.stopped:
                    controls["_grid_connected"] = 0.0
                if controls.get("inertia_mode", 0) == 1 and "inertia_target" in controls:
                    controls["active_power_setpoint"] = controls["inertia_target"]
                if controls.get("reactive_blocked", 0) == 1:
                    controls["reactive_power_setpoint"] = float(
                        self.last[device].get("reactive_power_setpoint", 0)
                    )
            climate = climates[self.weather_refs[device]]
            if isinstance(instance, Turbine | PV | BESS):
                results[device] = instance.advance(dt, climate, controls, voltage)
            if isinstance(instance, Turbine):
                # 控制权与恒功率运行模式分开建模。新一轮仿真默认就地，必须显式切换远方。
                state = results[device]
                maintenance = bool(controls.get("maintenance_mode", 0))
                testing = bool(controls.get("test_mode", 0))
                state.update(
                    # 原始写寄存器独立于惯量覆盖和无功闭锁后的生效值。
                    active_request=self.inputs[device].get(
                        "active_power_setpoint", state["active_power_setpoint"]
                    ),
                    reactive_request=self.inputs[device].get(
                        "reactive_power_setpoint", state["reactive_power_setpoint"]
                    ),
                    dcems_work_mode=dcems_work_mode(
                        fault=bool(state["fault_status"]),
                        maintenance=maintenance,
                        online=bool(self._grid_ids) and grid_online,
                        running=bool(state["running_status"]),
                        power=state["active_power"],
                    ),
                    fault_active=bool(state["fault_status"]),
                    maintenance_mode=maintenance,
                    grid_connected=bool(self._grid_ids) and grid_online,
                    test_mode=testing,
                    remote_control_enabled=controls.get("remote_control_enabled") == 1,
                    active_control_enabled=(
                        bool(state["running_status"])
                        and state["control_mode"] == 1
                        and not maintenance
                        and not testing
                    ),
                    reactive_control_enabled=(
                        bool(state["running_status"])
                        and bool(self._grid_ids)
                        and grid_online
                        and not maintenance
                        and not testing
                    ),
                    external_reactive_control=self.controller_modes[device] == "ppc",
                    external_active_control=self.controller_modes[device] == "ppc",
                )
                if device in self.auxiliary:
                    state["local_active_enabled"] = not state["remote_control_enabled"] and bool(
                        state["active_control_enabled"]
                    )
                    state.update(
                        self.auxiliary[device].sample(
                            dt,
                            state,
                            controls,
                            rated=require_number(instance.p, "rated_power_w"),
                            minimum_pitch=instance.min_pitch,
                            ambient=climate.ambient_temperature,
                            voltage=voltage,
                        )
                    )
        participants = [
            results[d] for d in sorted(results) if self.kinds[d] in {"wtg", "pv", "bess"}
        ]
        for device in self._grid_ids:
            grid = self.models[device]
            if not isinstance(grid, Grid):
                raise GeneratorError("invalid grid model instance")
            grid_controls = dict(self.inputs[device])
            upstream = self.dispatch.values(step * dt) if self.dispatch else {}
            if upstream:
                # 先剥离电网字段；已安装的显式输入只覆盖本代同名物理量。
                for key in ("grid_frequency_input", "grid_voltage_source"):
                    grid_controls.setdefault(key, float(upstream.pop(key)))
            results[device] = grid.advance(dt, participants, grid_controls)
            for peer in self._peers:
                results[peer] = upstream
            self.last_grid = {
                **results[device],
                "frequency_nominal": require_number(self.params[device], "nominal_frequency_hz"),
            }
        for device, result in results.items():
            self.last[device] = {**self.last.get(device, {}), **result}
        return results

    def advance(self, dt: float, step: int) -> dict[tuple[str, str], Scalar]:
        """推进一次模型并投影通用点表。"""
        results = self.advance_state(dt, step)
        final: dict[tuple[str, str], Scalar] = {}
        for (device, point), metadata in self.scenario.points.items():
            if device not in self.models and device not in self._peers:
                continue
            output = results.get(device, {})
            output_key = str(metadata.get("variable_id") or point)
            if output_key not in output:
                raise GeneratorError(f"physical model does not provide output: {device}.{point}")
            kind = str(metadata["data_type"])
            value = output[output_key]
            # 场站时序以 kW、kvar 表示功率，IEC104 物理量编码器接收 W、var。
            # Modbus 调度点直接输出现场量，电压、功率因数和状态保持原值。
            if (
                device in self._peers
                and ("iec104_float" in metadata or "iec104_scaled" in metadata)
                and output_key
                in {
                    "agc_target",
                    "avc_reactive_target",
                    "central_active_target",
                    "central_reactive_target",
                    "pfr_target",
                    "pfr_increment",
                    "inr_target",
                    "pvr_reactive_target",
                }
            ):
                value = float(value) * 1000
            derived = metadata.get("derived")
            if derived is not None:
                # Each channel follows the actual turbine state; a deterministic
                # sensor perturbation provides distinct, reproducible readings.
                # This is not an independent turbine or a fabricated Kafka row.
                value = (
                    float(value) * float(derived["gain"])
                    + float(derived["offset"])
                    + float(derived["amplitude"])
                    * math.sin(
                        2 * math.pi * (step * dt) / float(derived["period_seconds"])
                        + float(derived["phase"])
                    )
                )
            final[(device, point)] = validate_scalar(encode_iec104_physical(value, metadata), kind)
        return final
