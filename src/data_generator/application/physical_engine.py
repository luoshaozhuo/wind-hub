"""Deterministic coordinator; device equations stay in separate modules."""

from __future__ import annotations

import math
from collections.abc import Mapping

from data_generator.application.model.bess import BESS
from data_generator.application.model.common import (
    get_optional_number,
    is_real_number,
    require_mapping,
    require_number,
)
from data_generator.application.model.grid import Grid
from data_generator.application.model.ppc import PPC
from data_generator.application.model.pv import PV
from data_generator.application.model.turbine import Turbine
from data_generator.application.model.weather import Weather, WeatherModel
from data_generator.domain.model import GeneratorError, Scalar, validate_scalar
from data_generator.domain.scenario import Scenario


def _encode_iec104_physical(value: Scalar, metadata: Mapping[str, object]) -> Scalar:
    """Encode SI model output using the point's native IEC104 measurement type."""
    scaled = metadata.get("iec104_scaled")
    floating = metadata.get("iec104_float")
    if scaled is not None or floating is not None:
        kind = "scaled" if scaled is not None else "floating"
        encoding = scaled if scaled is not None else floating
        if not isinstance(encoding, Mapping):
            raise GeneratorError(f"IEC104 {kind} measurement encoding is invalid")
        scale, offset = encoding.get("scale"), encoding.get("offset")
        if (
            not is_real_number(value)
            or not is_real_number(scale)
            or not is_real_number(offset)
            or not math.isfinite(value)
            or not math.isfinite(scale)
            or not math.isfinite(offset)
            or scale == 0
        ):
            raise GeneratorError(f"IEC104 {kind} measurement requires finite numeric encoding")
        raw = (value - offset) / scale
        if not math.isfinite(raw):
            raise GeneratorError(f"IEC104 {kind} measurement is not finite")
        if scaled is not None:
            if not -32768 <= raw <= 32767:
                raise GeneratorError("IEC104 scaled measurement outside signed 16-bit range")
            return round(raw)
        return raw
    if metadata.get("iec104_single") is True:
        if type(value) is bool:
            return value
        if type(value) is int and value in (0, 1):
            return bool(value)
        raise GeneratorError("IEC104 single-point measurement requires boolean state")
    return value


class PhysicalEngine:
    """One engine per Generation; instances and random state never cross generations."""

    def __init__(self, scenario: Scenario) -> None:
        self.scenario = scenario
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
            if kind in {"wtg", "pv", "bess"}:
                weather_ref = definition.get("weather_ref")
                if not isinstance(weather_ref, str) or weather_ref not in self.weather:
                    raise GeneratorError(f"missing physical weather reference: {device}")
                self.weather_refs[device] = weather_ref
            elif kind == "grid":
                self._grid_ids.append(device)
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

    def advance(self, dt: float, step: int) -> dict[tuple[str, str], Scalar]:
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
            climate = climates[self.weather_refs[device]]
            if isinstance(instance, Turbine | PV | BESS):
                results[device] = instance.advance(dt, climate, controls, voltage)
            if isinstance(instance, Turbine):
                # 控制权与恒功率运行模式分开建模。新一轮仿真默认就地，必须显式切换远方。
                state = results[device]
                maintenance = bool(controls.get("maintenance_mode", 0))
                testing = bool(controls.get("test_mode", 0))
                state.update(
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
                    external_active_control=self.controller_modes[device] == "ppc",
                )
        participants = [
            results[d] for d in sorted(results) if self.kinds[d] in {"wtg", "pv", "bess"}
        ]
        for device in self._grid_ids:
            grid = self.models[device]
            if not isinstance(grid, Grid):
                raise GeneratorError("invalid grid model instance")
            results[device] = grid.advance(dt, participants, self.inputs[device])
            self.last_grid = {
                **results[device],
                "frequency_nominal": require_number(self.params[device], "nominal_frequency_hz"),
            }
        for device, result in results.items():
            self.last[device] = {**self.last.get(device, {}), **result}
        final: dict[tuple[str, str], Scalar] = {}
        for (device, point), metadata in self.scenario.points.items():
            if device not in self.models:
                continue
            output = results.get(device, {})
            output_key = str(metadata.get("variable_id") or point)
            if output_key not in output:
                raise GeneratorError(f"physical model does not provide output: {device}.{point}")
            kind = str(metadata["data_type"])
            value = output[output_key]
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
            final[(device, point)] = validate_scalar(_encode_iec104_physical(value, metadata), kind)
        return final
