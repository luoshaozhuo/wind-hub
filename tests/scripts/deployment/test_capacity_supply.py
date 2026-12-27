"""从发行库派生容量配置，校验 G1 映射和实际采集范围。"""

import json
import sqlite3
from pathlib import Path

import pytest

from configuration_service.infrastructure.persistence.sqlite_repository import ConfigurationReader
from contracts import configuration_pb2 as pb
from core.application.runtime_config_model import ConfigSource
from sink_service.infrastructure.realtime_runtime import CurrentSinkRealtime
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

    response = ConfigurationReader(output).get_runtime_config(pb.SERVICE_SINK, "sink-main")
    runtime = CurrentSinkRealtime(ConfigSource(response.config_hash, response))
    assert runtime._routes["gateway_meter_capacity"] == {
        ("WTG_CAP001", "cap_sensor_001"): [
            ("sim_active_power__wtg_sim", ""),
            ("emsPowAct", "w_to_kw"),
        ]
    }
