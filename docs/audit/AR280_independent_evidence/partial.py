"""在仓库根以 PYTHONPATH=src:. python partial.py 执行。只运行独立站点模型。"""

import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock

from data_generator.application.runtime import GenerationState, Runtime
from tests.cross_module import test_station_industrial as station


async def verify(root):
    station.build(root / "bundle", count=1, simulate_remote=True)
    cfg = station.ConfigurationReader(root / "bundle/candidate/dcems/configuration.sqlite3")
    data = cfg.get_runtime_config(station.pb.SERVICE_DATA_GENERATOR, "data-generator")
    src = station.ConfigSource(data.config_hash, data)
    gp = station.generator_plan(src)
    settings = station.generator_settings(gp, station.generator_shared_domain(src, gp))
    scene = next(iter(settings.scenarios.values()))
    engine = station.PhysicalEngine(scene)
    runtime = Runtime(settings, Mock(), history_reader=Mock())
    state = GenerationState("gen", scene, settings, actual_state="RUNNING", physical_engine=engine)
    runtime.generations["gen"] = state
    runtime._tasks["gen"] = asyncio.create_task(asyncio.sleep(0))
    dev = "WTG_SIM01"
    p = "sim_active_power_setpoint__wtg_sim"
    q = "sim_reactive_power_setpoint__wtg_sim"

    async def send(key, values):
        return await runtime.update_inputs("gen", dev, "gateway", key, key.encode(), values)

    assert await send("pair", {p: 350000.0, q: 1000.0}) == 1
    assert await send("p", {p: 420000.0}) == 1
    assert await send("mode1", {"wtg_inertia_mode": 1}) == 1
    assert await send("mode2", {"wtg_inertia_mode": 0}) == 1
    assert len(state.pending_inputs) == 4
    runtime._install_inputs(state, 1)
    engine.advance(0.05, 1)
    state.completed_step = 1
    for name in ["pair", "p", "mode1", "mode2"]:
        assert await runtime.get_input_execution("gen", "gateway", name) == (
            "PARTIAL" if name == "pair" else "APPLIED",
            1,
        )
    assert engine.inputs[dev]["reactive_power_setpoint"] == 1000.0
    assert engine.inputs[dev]["active_power_setpoint"] == 420000.0
    assert await send("next", {p: 390000.0}) == 2
    runtime._install_inputs(state, 2)
    engine.advance(0.05, 2)
    state.completed_step = 2
    assert engine.inputs[dev]["active_power_setpoint"] == 390000.0
    assert await runtime.get_input_execution("gen", "gateway", "p") == ("APPLIED", 1)
    await runtime._tasks["gen"]
    print("PARTIAL / distinct points / discrete queue / next step OK")


if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        asyncio.run(verify(Path(folder)))
