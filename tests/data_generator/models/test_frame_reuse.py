"""验证同源派生点的数值等价、设备隔离及请求复用边界。"""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import pytest

from data_generator.application.physical_engine import PhysicalEngine
from data_generator.application.simulation import SimulationCoordinator
from tests.data_generator.models.test_iec104_physical_projection import _turbine_scenario

pytestmark = [pytest.mark.module, pytest.mark.reliability]


def test_projection_matches_full_steps(make_params: Any, make_weather_config: Any) -> None:
    scene = _turbine_scenario(make_params, make_weather_config)
    points = {
        f"channel_{i:03d}": {
            "variable_id": "active_power",
            "data_type": "float32",
            "derived": {
                "gain": 0.95 + i / 12500,
                "offset": i * 0.01,
                "amplitude": i * 0.2,
                "period_seconds": 3 + (i % 37) * 0.1,
                "phase": i % 29 * 0.19,
            },
        }
        for i in range(500)
    }
    devices = ("a", "b")
    scene = replace(
        scene,
        devices=devices,
        points={
            (device, name): meta for device in devices for name, meta in reversed(points.items())
        },
        bindings={device: {"device_id": device, "model_ref": "wtg-model"} for device in devices},
    )
    full = PhysicalEngine(scene)
    sim = SimulationCoordinator(scene)
    assert sim.physical is not None and sim._table is not None
    saved: tuple[object, ...] = ()
    initial: tuple[object, ...] = ()
    for index in range(1, 51):
        if index == 6:
            for engine in (full, sim.physical):
                engine.set_inputs("a", {"active_power_setpoint": 1000.0, "control_mode": 1.0})
        reference = full.advance(0.1, index)
        if 4 <= index <= 9:
            sim.physical.advance_state(0.1, index)
            continue
        frames = sim.advance(index, 0.1, 43)
        for device in devices:
            assert frames[device] == tuple(reference[(device, k)] for k in sim.names[device])
        if index == 1:
            saved = frames["a"]
            initial = tuple(reference[("a", k)] for k in sim.names["a"])
        assert saved == initial
    assert sim.physical.last == full.last
    assert sim.physical.inputs["a"] != sim.physical.inputs["b"]
