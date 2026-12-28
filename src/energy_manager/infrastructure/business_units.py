"""EM 控制量的固定计算单位与业务点单位 ID、符号的对应关系。"""

from __future__ import annotations

from core.domain import Quantity, Unit, convert_value


def _units() -> dict[str, Unit]:
    units: dict[str, Unit] = {}
    for quantity, name, symbol in (
        ("active_power", "watt", "W"),
        ("reactive_power", "var", "var"),
        ("electric_voltage", "volt", "V"),
        ("frequency", "hertz", "Hz"),
        ("frequency_rate", "hertz_per_second", "Hz/s"),
        ("dimensionless", "none", "1"),
    ):
        prefixes = [("", "", 1.0)]
        if symbol in {"W", "var", "V"}:
            prefixes.extend([("kilo", "k", 1e3), ("mega", "M", 1e6)])
        if symbol in {"Hz", "Hz/s"}:
            prefixes.append(("milli", "m", 1e-3))
        for prefix, short, scale in prefixes:
            unit = Unit(prefix + name, short + symbol, Quantity(quantity), scale)
            units[unit.unit_id] = units[unit.symbol] = unit
    return units


_UNITS = _units()


_CONTROL = {
    "active_power": "kW",
    "reactive_power": "kvar",
    "electric_voltage": "V",
    "frequency": "Hz",
    "frequency_rate": "Hz/s",
    "dimensionless": "1",
}
_ALIASES = {"meter_per_second": "m/s", "degree": "deg", "°": "deg"}


def control_unit(unit: str) -> str:
    """把配置中的业务单位映射到控制算法的单位。"""
    if unit not in _UNITS:
        return _ALIASES.get(unit, unit)
    return _CONTROL[_UNITS[unit].quantity.quantity_id]


def business_number(value: float, source: str, target: str) -> float:
    """只适配业务单位，不重复应用设备点表的比例和偏移。"""
    if source not in _UNITS or target not in _UNITS:
        raise ValueError("unsupported EM business unit")
    return convert_value(value, _UNITS[source], _UNITS[target])
