"""D10 three-level Storage identity and transformation against true DG recordings."""

from __future__ import annotations

import json
import math
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from contracts import storage_service_pb2 as storage
from tests.e2e.reconcile import reconcile_fault_slots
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
    assert float(scenario["min_coverage"]) == 1.0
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
    tdengine = {
        **live_e2e["tdengine"],
        "sql": scenario["tdengine_sql"],
        "quality_point_index": scenario["quality_point_index"],
    }
    if level == "RAW":
        assert (config["device_id"], config["point_id"]) == (
            "WTG_SIM01",
            "sim_active_power__wtg_sim",
        )
        config["raw_modbus_float"] = tdengine["raw_modbus_float"] = True
    # 以已持久化的协议级预热槽固定相位。只选一次观察窗，不能后移跳过坏槽。
    start = datetime.now(UTC)
    baseline = _storage(live_e2e["storage"], beginning, start)
    assert baseline, "missing protocol warmup anchor"
    anchor = max(item["time"] for item in baseline)
    end = start + timedelta(seconds=10)
    timeout = time.monotonic() + 90
    result: dict[str, Any] | None = None
    last_comparison: dict[str, Any] = {}
    original: list[dict[str, Any]] = []
    samples: list[dict[str, Any]] = []
    time.sleep(10)
    while time.monotonic() < timeout:
        original = _truth(source, generation_id, beginning)
        samples = _storage(config, start, end)
        # TDengine 首条记录落库时创建对应等级的表，空结果等到超时仍为失败。
        if not original or not samples:
            time.sleep(2)
            continue
        sql_rows = _tdengine(tdengine)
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
        formal, independent = (
            reconcile_fault_slots(
                canonical,
                rows,
                anchor=anchor,
                start=start,
                end=end,
                max_time_error_seconds=options["max_time_error_seconds"],
                relative_value_error=options["relative_value_error"],
            )
            for rows in (samples, sql_rows)
        )
        last_comparison = {"rpc": formal, "sql": independent, "sql_count": len(sql_rows)}
        if all(
            check["coverage_fraction"] == 1.0
            and not check["duplicate_persisted"]
            and not check["off_grid"]
            and check["expected_slots"] == 100
            for check in (formal, independent)
        ):
            assert {(r["time"], r["value"]) for r in samples if start <= r["time"] < end} == {
                (r["time"], r["value"]) for r in sql_rows if start <= r["time"] < end
            }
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
    if result is None:
        diagnostic = {
            "level": level,
            "start": start,
            "end": end,
            "anchor": anchor,
            "source": len(original),
            "rpc": len(samples),
            "last_comparison": last_comparison,
        }
        (evidence_dir / f"storage-{level.lower()}-failure.json").write_text(
            json.dumps(diagnostic, default=str), encoding="utf-8"
        )
    assert result is not None, (
        f"{level} level not independently persisted with correct physical "
        "identity/value/quality/timestamp mapping"
    )
    (evidence_dir / f"storage-{level.lower()}.json").write_text(
        json.dumps(result, indent=2),
        encoding="utf-8",
    )
