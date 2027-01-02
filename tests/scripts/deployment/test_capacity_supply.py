"""从发行库派生容量配置，校验 G1 映射和实际采集范围。"""

import json
import sqlite3
from pathlib import Path

import pytest

from configuration_service.infrastructure.persistence.sqlite_repository import ConfigurationReader
from contracts import configuration_pb2 as pb
from core.application.runtime_config_model import ConfigSource
from industrial_gateway.infrastructure.redis_input import GatewayInput
from industrial_gateway.infrastructure.runtime import GatewayRuntime
from industrial_gateway.infrastructure.runtime_config import build_gateway_runtime
from tests.support.prepare_e2e_supply import create

pytestmark = [pytest.mark.module, pytest.mark.functional]


@pytest.mark.parametrize("count", [10, 30, 100, 300])
def test_capacity_power_sources(tmp_path: Path, count: int) -> None:
    output = tmp_path / "capacity.db"
    create(
        Path(__file__).resolve().parents[3] / "deploy/windhub_configuration.sqlite3", output, count
    )
    with sqlite3.connect(output) as db:
        assert not db.execute("PRAGMA foreign_key_check").fetchall()
        devices = {
            row[0]
            for row in db.execute(
                "SELECT id FROM inst_device WHERE enabled=1 AND model_id='wtg_capacity'"
            )
        }
        points = {
            row[0]
            for row in db.execute(
                "SELECT point_name FROM pt_member WHERE table_name='modbus_wtg_capacity'"
            )
        }
        assert (len(devices), len(points)) == (count, 500)
        [(raw,)] = db.execute(
            "SELECT target_mappings FROM task_delivery WHERE id='gateway_meter_capacity' "
            "AND enabled=1 AND retired=0 AND collector_task_id='simulation:wtg_capacity'"
        )
        mappings = json.loads(raw)
        assert len(mappings) == 2
        assert {item["variable_id"]: item.get("conversion", "") for item in mappings} == {
            "sim_active_power__wtg_sim": "",
            "emsPowAct": "w_to_kw",
        }
        for item in mappings:
            assert item["source_device_id"] in devices
            assert item["source_point_id"] in points

    response = ConfigurationReader(output).get_runtime_config(pb.SERVICE_GATEWAY, "gateway-g1")
    runtime = build_gateway_runtime(ConfigSource(response.config_hash, response))
    assert all(not server.settings.control.enabled for server in runtime.servers.values())
    assert all(server.settings.control.simulation is None for server in runtime.servers.values())
    assert not any(c.caller_id == "generator" for c in runtime.service.security.callers)
    (source,) = [
        s for s in response.gateway.inputs if s.mapping.delivery_id == "gateway_meter_capacity"
    ]
    bound = GatewayInput(GatewayRuntime(runtime), source, response.config_hash)
    assert len(bound.keys) == 1 and bound.keys[0].endswith(":WTG_CAP001:cap_sensor_001")
    assert [(i, name, conversion) for i, name, conversion, _ in bound.targets] == [
        (0, "sim_active_power__wtg_sim", ""),
        (0, "emsPowAct", "w_to_kw"),
    ]


@pytest.mark.parametrize("count,width", [(200, 500), (100, 500), (66, 500), (200, 30)])
def test_random_source_is_independent(tmp_path: Path, count: int, width: int) -> None:
    from collector.infrastructure.runtime_config import collector_plan

    output = tmp_path / "random.db"
    create(
        Path(__file__).resolve().parents[3] / "deploy/windhub_configuration.sqlite3",
        output,
        count,
        random_host="127.0.0.1",
        fields=width,
    )
    reader = ConfigurationReader(output)
    dto = reader.get_runtime_config(pb.SERVICE_COLLECTOR, "collector")
    devices = collector_plan(dto).devices
    assert len(devices) == count
    assert {d.device.endpoint.port for d in devices} == set(range(16000, 16000 + count))
    assert all(
        d.device.endpoint.host == "127.0.0.1"
        and len(d.point_ids) == width
        and d.interval == 0.1
        and d.task_id == "simulation:wtg_capacity"
        for d in devices
    )
    assert {r.task_id for r in dto.collector.redis_sources} == {"simulation:wtg_capacity"}
    for kind, name in ((pb.SERVICE_SINK, "sink-main"), (pb.SERVICE_STORAGE, "storage-main")):
        assert reader.get_runtime_config(kind, name).config_hash == dto.config_hash
    with sqlite3.connect(output) as db:
        assert not db.execute(
            "SELECT 1 FROM task_gateway WHERE device_id LIKE 'WTG_CAP%'"
        ).fetchall()
        assert not db.execute(
            "SELECT 1 FROM task_data_generator WHERE id LIKE '%:capacity-%'"
        ).fetchall()
        assert db.execute(
            "SELECT COUNT(*) FROM task_delivery WHERE enabled AND NOT retired "
            "AND collector_task_id='simulation:wtg_capacity' AND sink_id='history_kafka'"
        ).fetchone() == (1,)


@pytest.mark.parametrize(
    "count,width,host", [(30, 500, "127.0.0.1"), (66, 30, "127.0.0.1"), (200, 30, "0.0.0.0")]
)
def test_invalid_random_source_is_rejected(count: int, width: int, host: str) -> None:
    from tests.support.fast_random_plc import validate

    with pytest.raises(ValueError):
        validate(count, width, host)
