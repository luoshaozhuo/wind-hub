"""D10 three-level Storage identity and transformation against true DG recordings."""

from __future__ import annotations

import json
import math
import time
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest

from contracts import storage_service_pb2 as storage
from tests.e2e.reconcile import reconcile_persisted
from tests.e2e.test_storage_operations import physical_history
from tests.e2e.test_three_exit import _storage, _tdengine, _truth

# physical_history 是跨模块 pytest fixture：导入即在本模块注册，供参数注入。
__all__ = ["physical_history"]

pytestmark = [
    pytest.mark.e2e,
    pytest.mark.real_service,
    pytest.mark.docker,
    pytest.mark.slow,
]

LEVELS = {
    "RAW": storage.STORAGE_DATA_LEVEL_RAW,
    "PROTOCOL": storage.STORAGE_DATA_LEVEL_PROTOCOL,
    "BUSINESS": storage.STORAGE_DATA_LEVEL_BUSINESS,
}


@pytest.mark.parametrize("level", tuple(LEVELS))
def test_source_identity_conversion_and_independent_tdengine_persistence(
    live_e2e: dict[str, Any],
    physical_history: tuple[str, Any],
    evidence_dir: Path,
    level: str,
) -> None:
    scenario = live_e2e["storage_levels"][level]
    assert scenario["level"] == level
    assert scenario["source_device_id"] == scenario["storage_device_id"]
    assert scenario["source_point_id"] and scenario["storage_point_id"]
    scale = float(scenario["scale"])
    offset = float(scenario["offset"])
    assert math.isfinite(scale) and math.isfinite(offset) and scale != 0

    generation_id, beginning = physical_history
    source = {
        **live_e2e["generator"],
        "device_id": scenario["source_device_id"],
        "point_id": scenario["source_point_id"],
    }
    config = {
        **live_e2e["storage"],
        "device_id": scenario["storage_device_id"],
        "point_id": scenario["storage_point_id"],
        "data_level": LEVELS[level],
    }
    tdengine = {**live_e2e["tdengine"], "sql": scenario["tdengine_sql"]}
    if level == "RAW":
        assert (config["device_id"], config["point_id"]) == (
            "WTG_SIM01",
            "sim_active_power__wtg_sim",
        )
        config["raw_modbus_float"] = tdengine["raw_modbus_float"] = True
    timeout = time.monotonic() + 90
    result: dict[str, Any] | None = None
    while time.monotonic() < timeout:
        original = _truth(source, generation_id, beginning)
        start = beginning - timedelta(seconds=2)
        end = beginning + timedelta(minutes=3)
        samples = _storage(config, start, end)
        sql_rows = _tdengine(tdengine)
        if not original:
            time.sleep(2)
            continue
        canonical = [
            {
                **item,
                "point_id": scenario["storage_point_id"],
                "value": item["value"] * scale + offset,
            }
            for item in original
        ]
        options = {
            "max_time_error_seconds": float(live_e2e["tolerance"]["storage_seconds"]),
            "relative_value_error": float(live_e2e["tolerance"]["value_relative"]),
        }
        formal = reconcile_persisted(canonical, samples, **options)
        independent = reconcile_persisted(canonical, sql_rows, **options)
        if formal["coverage_fraction"] >= float(scenario["min_coverage"]) and independent[
            "coverage_fraction"
        ] >= float(scenario["min_coverage"]):
            result = {
                "level": level,
                "generation_id": generation_id,
                "source_device": scenario["source_device_id"],
                "source_point": scenario["source_point_id"],
                "storage_point": scenario["storage_point_id"],
                "scale": scale,
                "offset": offset,
                "formal_rpc": formal,
                "independent_tdengine": independent,
            }
            break
        time.sleep(2)
    assert result is not None, (
        f"{level} level not independently persisted with correct physical "
        "identity/value/quality/timestamp mapping"
    )
    (evidence_dir / f"storage-{level.lower()}.json").write_text(
        json.dumps(result, indent=2),
        encoding="utf-8",
    )
