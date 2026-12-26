"""隔离场景从真实种子构造有序采集和四类控制。"""

import json
import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

import pytest

from contracts import energy_manager_pb2 as em
from tests.support.functional_agc import target
from tests.support.functional_capture import read_layouts
from tests.support.functional_worlds import prepare

pytestmark = [pytest.mark.cross_module, pytest.mark.functional]


@pytest.mark.parametrize("manager", [False, True])
def test_ordered_world(tmp_path: Path, manager: bool) -> None:
    root = tmp_path / "world"
    prepare(root, manager=manager)
    path = root / "configuration.sqlite3"
    layouts = read_layouts(path)
    assert len(layouts) == 7
    with closing(sqlite3.connect(path)) as db:
        assert not db.execute("PRAGMA foreign_key_check").fetchall()
        assert db.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert db.execute(
            "SELECT DISTINCT collector_id FROM task_collector WHERE enabled"
        ).fetchall() == [("collector",)]
        if manager:
            assert dict(
                db.execute(
                    "SELECT control_mode,count(*) FROM serv_energy_manager_policy "
                    "GROUP BY control_mode"
                )
            ) == {"AGC": 2, "AVC": 2, "PFR": 2, "INR": 2}
        else:
            assert (root / "data.json").exists()
            (raw,) = db.execute("SELECT scenario FROM task_data_generator WHERE enabled").fetchone()
            devices = {
                g["device_id"]
                for g in json.loads(raw)["gateways"]
                if g.get("variable_mapping", {}).get("dcems_work_mode") == "dcems_work_mode"
            }
            assert devices == {"WTG_SIM01", "WTG_I104_SIM", "WTG_ADS_SIM"}
            mapped = [
                m["source_device_id"]
                for (routes,) in db.execute(
                    "SELECT target_mappings FROM task_delivery "
                    "WHERE enabled AND target_mappings IS NOT NULL"
                )
                for m in json.loads(routes)
                if m["variable_id"] == "emsWorkMode" and m["source_point_id"] == "dcems_work_mode"
            ]
            assert sorted(mapped) == sorted(devices)


@pytest.mark.parametrize("kind", ["pfr", "inr"])
def test_frequency_event(kind: str) -> None:
    stamp = datetime.now(UTC)
    first, second = [target(1500, stamp, frequency=kind, event_id="event") for _ in range(2)]
    assert first.request_id != second.request_id
    assert first.action_active and first.event_id == second.event_id == "event"
    assert first.control_mode == (em.CONTROL_MODE_PFR if kind == "pfr" else em.CONTROL_MODE_INR)
    assert getattr(first.target, "p_" + kind + "_kw") == 1500
    with pytest.raises(ValueError):
        target(1500, stamp, frequency=kind)


def test_generator_speed_units(tmp_path: Path) -> None:
    import json
    import math

    from sink_service.application.delivery_point import target_value

    root = tmp_path / "speed"
    prepare(root, manager=False)
    with closing(sqlite3.connect(root / "configuration.sqlite3")) as db:
        rows = db.execute(
            """SELECT protocol,raw_unit FROM pt_point WHERE name='generator_speed'"""
        ).fetchall()
        assert sorted(rows) == [(x, "radian_per_second") for x in ("ads", "iec104", "modbus")]
        mappings = [
            m
            for (raw,) in db.execute(
                "SELECT target_mappings FROM task_delivery "
                "WHERE enabled AND target_mappings IS NOT NULL"
            )
            for m in json.loads(raw)
            if m["variable_id"] == "emsGenRotateSpd"
        ]
        assert len({m["source_device_id"] for m in mappings}) == 3
        for m in mappings:
            assert m["source_point_id"] == "generator_speed"
            assert target_value(2 * math.pi, m["conversion"], "radian_per_second") == pytest.approx(
                60.0
            )
            with pytest.raises(ValueError):
                target_value(2 * math.pi, m["conversion"], "revolution_per_minute")


@pytest.mark.parametrize("kind", ["pfr", "inr"])
def test_internal_mode_binding(tmp_path: Path, kind: str) -> None:
    from configuration_service.infrastructure.persistence.sqlite_repository import (
        ConfigurationReader,
    )
    from contracts import configuration_pb2 as pb
    from core.infrastructure.runtime_config import CurrentRuntimeConfig
    from energy_manager.infrastructure.config.runtime_config import prepare_runtime

    root = tmp_path / "frequency"
    prepare(root, manager=True, internal=kind)
    raw = ConfigurationReader(root / "configuration.sqlite3").get_runtime_config(
        pb.SERVICE_ENERGY_MANAGER, "energy-manager-main"
    )
    plan = prepare_runtime(CurrentRuntimeConfig(config_hash=raw.config_hash, config=raw))
    (mode,) = plan.internal_modes()
    assert mode.mode.value.lower() == kind
    assert plan.farm_units()["f_meas"] == "Hz"
