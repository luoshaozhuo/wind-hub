"""D12 三等级历史记录与同代次 Collector 原始采集帧逐槽核对。"""

from __future__ import annotations

import asyncio
import json
import math
import os
import struct
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import nats
import pytest

from contracts import acquisition_frame as frame
from contracts import storage_service_pb2 as storage
from contracts.ordered_values import micros
from tests.e2e.capacity_coverage import watermark
from tests.e2e.reconcile import (
    SLOT_PERIOD,
    acquisition_window,
    align_acquired,
    reconcile_fault_slots,
)
from tests.e2e.test_storage_operations import physical_history
from tests.e2e.test_three_exit import _modbus_float, _storage, _tdengine, _truth
from tests.support.functional_capture import read_layouts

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
    physical_history: tuple[str, datetime],
    evidence_dir: Path,
    level: str,
) -> None:
    _observe_levels(live_e2e, physical_history, evidence_dir, (level,))


def test_three_levels_share_physical_sample_times(
    live_e2e: dict[str, Any], physical_history: tuple[str, datetime], evidence_dir: Path
) -> None:
    """同一代次同时对账，不能用三个独立运行的成功代替。"""
    joint = evidence_dir / "joint"
    joint.mkdir(exist_ok=True)
    _observe_levels(live_e2e, physical_history, joint, tuple(LEVELS))


def _configuration(live_e2e: dict[str, Any], level: str) -> tuple[dict[str, Any], ...]:
    scenario = live_e2e["storage_levels"][level]
    assert scenario["level"] == level
    assert float(scenario["min_coverage"]) == 1.0
    assert scenario["source_device_id"] == scenario["storage_device_id"]
    assert scenario["source_point_id"] and scenario["storage_point_id"]
    scale = float(scenario["scale"])
    offset = float(scenario["offset"])
    assert math.isfinite(scale) and math.isfinite(offset) and scale != 0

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
    return source, config, tdengine


async def _capture(
    config: dict[str, Any],
    layout: frame.Layout,
    after: int,
    point: str,
    left: datetime,
    right: datetime,
) -> tuple[int, list[dict[str, Any]]]:
    """独立读取固定水位后的可靠流。以实际返回的 Modbus 寄存器复核协议值。"""
    client = await nats.connect(os.environ[config["url_env"]], allow_reconnect=False)
    rows: list[dict[str, Any]] = []
    try:
        js = client.jetstream()
        stream = config["stream"]
        state = (await js.stream_info(stream)).state
        assert state.first_seq <= after + 1 and state.last_seq >= after, "源流缺页或重置"
        for start in range(after + 1, state.last_seq + 1, 32):
            ids = range(start, min(start + 32, state.last_seq + 1))
            messages = await asyncio.gather(*(js.get_msg(stream, seq=i) for i in ids))
            for i, msg in zip(ids, messages, strict=True):
                assert msg.seq == i and msg.subject and msg.data
                if msg.subject != config["subject"]:
                    continue
                batch = frame.decode(
                    msg.subject,
                    msg.data,
                    layout,
                    mode="reliable",
                    max_samples=65535,
                    max_bytes=16777216,
                )
                assert msg.headers and msg.headers.get("Nats-Msg-Id") == batch.batch_id
                if not left <= batch.sample_time < right:
                    continue
                item = batch.samples[layout.names.index(point)]
                assert item.point_id == point and item.sample_time == batch.sample_time
                assert item.raw_payload_hex and item.quality == "good"
                value = _modbus_float(item.raw_payload_hex)
                assert value == item.value, "原始寄存器与协议解码不符"
                rows.append(
                    {
                        "seq": i,
                        "batch_id": batch.batch_id,
                        "route": msg.subject,
                        "point_table_id": batch.point_table_id,
                        "device_id": batch.device_id,
                        "point_id": point,
                        "time": item.sample_time,
                        "quality": "GOOD",
                        "raw": item.raw_payload_hex,
                        "value": value,
                    }
                )
    finally:
        await client.close()
    return state.last_seq, rows


async def _collect_window(
    route: dict[str, Any],
    layout: frame.Layout,
    after: int,
    point: str,
    anchor: datetime,
    start: datetime,
    end: datetime,
    tolerance: float,
    deadline: float,
    evidence: Path,
) -> list[dict[str, Any]]:
    """只补读新增序号，迟到不能替换已收样本，永久缺失保留明细。"""
    expected, limit = acquisition_window(anchor, start, end, tolerance)
    rows: list[dict[str, Any]] = []
    cursor = after
    while True:
        cursor, delta = await _capture(
            route, layout, cursor, point, start - 2 * SLOT_PERIOD, end + 2 * SLOT_PERIOD
        )
        rows.extend(delta)
        if delta or cursor == after:
            evidence.write_text(json.dumps(rows, default=str), encoding="utf-8")
        observed = align_acquired(rows, anchor, expected, limit)
        missing = expected - observed.keys()
        if not missing:
            return rows
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            evidence.with_suffix(".missing.json").write_text(
                json.dumps(
                    {
                        "initial_seq": after,
                        "last_seq": cursor,
                        "subject": route["subject"],
                        "missing_slots": [t.isoformat() for t in sorted(missing)],
                    }
                ),
                encoding="utf-8",
            )
            raise AssertionError(f"采集槽缺失 {len(missing)}，首缺 {min(missing).isoformat()}")
        await asyncio.sleep(min(1.0, remaining))


def _observe_levels(
    live_e2e: dict[str, Any],
    physical_history: tuple[str, datetime],
    evidence_dir: Path,
    levels: tuple[str, ...],
) -> None:
    generation_id, beginning = physical_history
    settings = {level: _configuration(live_e2e, level) for level in levels}
    source = settings[levels[0]][0]
    assert all(item[0] == source for item in settings.values())
    # 只固定一次相位和正式窗口，前后各两个周期只用于取证。
    route = live_e2e["nats"]
    layout = read_layouts(Path(live_e2e["acquisition_database"]))[route["subject"]]
    after = asyncio.run(watermark(route))
    start = datetime.now(UTC)
    baseline = _storage(live_e2e["storage"], beginning, start)
    assert baseline, "missing protocol warmup anchor"
    anchor = max(item["time"] for item in baseline)
    end = start + 100 * SLOT_PERIOD
    left, right = start - 2 * SLOT_PERIOD, end + 2 * SLOT_PERIOD
    window = {
        "generation_id": generation_id,
        "start": start,
        "end": end,
        "anchor": anchor,
        "query_start": left,
        "query_end": right,
        "levels": levels,
        "source_device": source["device_id"],
        "source_point": source["point_id"],
        "wind_farm_id": live_e2e["storage"]["wind_farm_id"],
        "tolerance_seconds": min(0.020, float(live_e2e["tolerance"]["storage_seconds"])),
    }
    (evidence_dir / f"window-{levels[0].lower()}.json").write_text(
        json.dumps(window, default=str), encoding="utf-8"
    )
    for _, _, tdengine in settings.values():
        # 供给脚本的最新 2048 行会随重试移动，改为与 RPC 一致的固定取证区间。
        base, order, _ = tdengine["sql"].partition(" ORDER BY ")
        assert order and " WHERE " in base, "unexpected qualification SQL"
        tdengine["sql"] = (
            f"{base} AND ts >= {micros(left)} AND ts < {micros(right)} ORDER BY ts ASC"
        )
    timeout = time.monotonic() + 90
    time.sleep(max(0, (right - datetime.now(UTC)).total_seconds()))
    captured = asyncio.run(
        _collect_window(
            route,
            layout,
            after,
            source["point_id"],
            anchor,
            start,
            end,
            float(live_e2e["tolerance"]["storage_seconds"]),
            timeout,
            evidence_dir / f"acquired-{levels[0].lower()}.json",
        )
    )
    attempt = 0
    results: dict[str, Any] = {}
    comparisons: dict[str, Any] = {}
    while time.monotonic() < timeout:
        attempt += 1
        original = _truth(source, generation_id, beginning)
        if not original:
            time.sleep(2)
            continue
        prefix = f"{levels[0].lower()}-{attempt:03d}"
        (evidence_dir / f"{prefix}-source.json").write_text(
            json.dumps(original, default=str), encoding="utf-8"
        )
        for level, (_, config, tdengine) in settings.items():
            if level in results:
                continue
            scenario = live_e2e["storage_levels"][level]
            tag = f"{prefix}-{level.lower()}"
            samples = _storage(
                config, left, right, capture=evidence_dir / f"{tag}-rpc.jsonl", include_invalid=True
            )
            # 同一窗口内原样保留 SQL 返回行，包括质量无效的记录。
            sql_rows = _tdengine(
                tdengine, capture=evidence_dir / f"{tag}-sql.json", include_invalid=True
            )
            canonical = [
                {
                    **item,
                    "point_id": scenario["storage_point_id"],
                    "value": item["value"] * float(scenario["scale"]) + float(scenario["offset"]),
                }
                for item in original
            ]
            formal, independent = (
                reconcile_fault_slots(
                    canonical,
                    rows,
                    acquired=[
                        {
                            **row,
                            "value": row["value"] * float(scenario["scale"])
                            + float(scenario["offset"]),
                        }
                        for row in captured
                    ]
                    if level == "BUSINESS"
                    else captured,
                    anchor=anchor,
                    start=start,
                    end=end,
                    max_time_error_seconds=float(live_e2e["tolerance"]["storage_seconds"]),
                    relative_value_error=float(live_e2e["tolerance"]["value_relative"]),
                )
                for rows in (samples, sql_rows)
            )
            if level == "RAW":
                # 所有 RAW 读取均由 4 字节有限单精度解码。重新打包以区分符号零及微小差异。
                registers = {row["time"]: bytes.fromhex(row["raw"]) for row in captured}
                for check in (formal, independent):
                    for _, stamp, value, quality in check["slot_samples"]:
                        if quality == "GOOD":
                            assert registers[datetime.fromisoformat(stamp)] == struct.pack(
                                ">f", value
                            )
            comparisons[level] = {
                "rpc": formal,
                "sql": independent,
                "sql_count": len(sql_rows),
                "tag": tag,
            }
            (evidence_dir / f"{tag}-comparison.json").write_text(
                json.dumps(comparisons[level]), encoding="utf-8"
            )
            if all(
                check["coverage_fraction"] == 1.0
                and not check["duplicate_persisted"]
                and not check["off_grid"]
                and check["expected_slots"] == 100
                for check in (formal, independent)
            ):
                assert formal["slot_samples"] == independent["slot_samples"]
                results[level] = {
                    "level": level,
                    "generation_id": generation_id,
                    "source_device": scenario["source_device_id"],
                    "source_point": scenario["source_point_id"],
                    "storage_point": scenario["storage_point_id"],
                    "scale": float(scenario["scale"]),
                    "offset": float(scenario["offset"]),
                    "formal_rpc": formal,
                    "independent_tdengine": independent,
                    "tag": tag,
                }
        if len(results) == len(levels):
            break
        time.sleep(2)
    for level in levels:
        if level not in results:
            diagnostic = {**window, "level": level, "last_comparison": comparisons.get(level)}
            (evidence_dir / f"storage-{level.lower()}-failure.json").write_text(
                json.dumps(diagnostic, default=str), encoding="utf-8"
            )
        else:
            (evidence_dir / f"storage-{level.lower()}.json").write_text(
                json.dumps(results[level], indent=2), encoding="utf-8"
            )
    assert (
        results.keys() == settings.keys()
    ), f"unverified levels: {settings.keys() - results.keys()}"
    timestamps = {
        tuple((slot, stamp) for slot, stamp, _, _ in result["formal_rpc"]["slot_samples"])
        for result in results.values()
    }
    assert len(timestamps) == 1, "three levels disagree on actual sample times"
