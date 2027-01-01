"""One-to-one physical sample reconciliation; never count one row repeatedly.

Source time, physical point identity, quality and numeric value must agree.
Suitable for reliable Kafka->TDengine and recovery coverage accounting.
"""

from __future__ import annotations

import argparse
import json
import math
import struct
from collections import Counter
from collections.abc import Sequence
from datetime import datetime, timedelta
from pathlib import Path
from statistics import median
from typing import Any


def execution_windows(samples: Sequence[dict[str, Any]], anchor: datetime) -> list[list[int]]:
    """按实际时标归集执行步，保留窗内顺序、空窗及重复取证错误。"""
    width = timedelta(milliseconds=100)
    windows: list[list[int]] = []
    previous = None
    for row in sorted(samples, key=lambda item: item["sequence"]):
        step = row["sequence"]
        stamp = row["time"]
        if stamp < anchor:
            continue
        if previous is not None and (step != previous[0] + 1 or stamp < previous[1]):
            raise ValueError("missing, duplicate or out-of-order execution step")
        slot = (stamp - anchor) // width
        while len(windows) <= slot:
            windows.append([])
        windows[slot].append(step)
        previous = step, stamp
    return windows


def reconcile_persisted(
    source: Sequence[dict[str, Any]],
    persisted: Sequence[dict[str, Any]],
    *,
    max_time_error_seconds: float,
    relative_value_error: float,
) -> dict[str, Any]:
    if not 0 <= max_time_error_seconds <= 1:
        raise ValueError("physical Storage time tolerance must be <= 1 second")
    if not 0 <= relative_value_error <= 0.1:
        raise ValueError("relative numeric tolerance must be <= 10 percent")
    if not source:
        raise ValueError("source truth set must not be empty")

    keys = ("device_id", "point_id", "quality")
    for sample in (*source, *persisted):
        assert all(isinstance(sample[k], str) and sample[k] for k in keys)
        assert isinstance(sample["time"], datetime) and sample["time"].tzinfo is not None
        assert isinstance(sample["value"], int | float) and math.isfinite(sample["value"])

    truth = sorted(source, key=lambda item: item["time"])
    seen_rows: set[tuple[Any, ...]] = set()
    indexed: list[dict[str, Any]] = []
    duplicates = 0
    for row in persisted:
        identity = (*[row[k] for k in keys], row["time"], row["value"])
        if identity in seen_rows:
            duplicates += 1
            continue
        seen_rows.add(identity)
        indexed.append(row)

    unused = set(range(len(indexed)))
    matched = 0
    unmatched: list[dict[str, Any]] = []
    for truth_row in truth:
        candidates = [
            (abs((indexed[pos]["time"] - truth_row["time"]).total_seconds()), pos)
            for pos in unused
            if all(indexed[pos][key] == truth_row[key] for key in keys)
            and abs((indexed[pos]["time"] - truth_row["time"]).total_seconds())
            <= max_time_error_seconds
            and math.isclose(
                indexed[pos]["value"],
                truth_row["value"],
                rel_tol=relative_value_error,
                abs_tol=0.001,
            )
        ]
        if not candidates:
            unmatched.append(truth_row)
            continue
        _, selected = min(candidates)
        unused.remove(selected)
        matched += 1

    def nearest(item: dict[str, Any]) -> dict[str, Any] | None:
        same = (
            row
            for row in indexed
            if row["device_id"] == item["device_id"] and row["point_id"] == item["point_id"]
        )
        row = min(same, key=lambda r: abs(r["time"] - item["time"]), default=None)
        if row is None:
            return None
        return {
            "time": row["time"].isoformat(),
            "delta_ms": (row["time"] - item["time"]).total_seconds() * 1000,
            "quality": row["quality"],
            "value": row["value"],
        }

    assert matched + len(unmatched) == len(truth)
    return {
        "truth_count": len(truth),
        "persisted_count": len(indexed),
        "matched": matched,
        "missing": len(unmatched),
        "unmatched_persisted": len(unused),
        "duplicate_persisted": duplicates,
        "coverage_fraction": matched / len(truth),
        "missing_examples": [
            {
                "device_id": item["device_id"],
                "point_id": item["point_id"],
                "source_time": item["time"].isoformat(),
                "nearest_observation": nearest(item),
                "value": item["value"],
                "quality": item["quality"],
            }
            for item in unmatched[:20]
        ],
    }


def poll_acceptance(
    frequency_hz: int, planned: int, outcomes: Sequence[int | str]
) -> dict[str, int | bool]:
    """单个正常主窗。逐计划槽输入校验完成延时（纳秒），或已证实的跳过、失败。"""
    if frequency_hz not in (5, 10) or planned <= 0 or len(outcomes) != planned:
        raise ValueError("invalid or incomplete poll window")
    period = 1_000_000_000 // frequency_hz
    late = skipped = failed = over_100_ms = 0
    for elapsed in outcomes:
        if elapsed == "skipped":
            skipped += 1
        elif elapsed == "failed":
            failed += 1
        elif type(elapsed) is int and elapsed >= 0:
            late += elapsed >= period
            over_100_ms += elapsed >= 100_000_000
        else:
            raise ValueError("missing or invalid poll evidence")
    missed = late + skipped + failed
    return {
        "planned": planned,
        "timely": planned - missed,
        "late": late,
        "skipped": skipped,
        "failed": failed,
        "at_least_100_ms": over_100_ms,
        "passed": missed * 1000 <= planned,
    }


SLOT_PERIOD = timedelta(milliseconds=100)


def acquisition_window(
    anchor: datetime, start: datetime, end: datetime, max_time_error_seconds: float
) -> tuple[set[datetime], float]:
    """固定相位、窗口与容差，采集取证和历史核对共用。"""
    period = SLOT_PERIOD
    first = anchor + ((start - anchor) // period) * period
    if first < start:
        first += period
    expected = set()
    while first < end:
        expected.add(first)
        first += period
    if not expected:
        raise ValueError("empty acquisition window")
    if not 0 <= max_time_error_seconds <= 1:
        raise ValueError("invalid storage tolerance")
    tolerance = min(max_time_error_seconds, 0.020)
    return expected, tolerance


def align_acquired(
    acquired: Sequence[dict[str, Any]], anchor: datetime, expected: set[datetime], tolerance: float
) -> dict[datetime, dict[str, Any]]:
    """只允许同一窗口内的合格帧逐槽出现一次。"""
    period = SLOT_PERIOD
    captured: dict[datetime, dict[str, Any]] = {}
    for sample in acquired:
        stamp = sample["time"]
        slot = anchor + ((stamp - anchor + period / 2) // period) * period
        if slot not in expected:
            continue
        assert abs((stamp - slot).total_seconds()) <= tolerance, "采集时标越界"
        assert slot not in captured and sample["quality"] == "GOOD", "重复采集或坏质量"
        captured[slot] = sample
    return captured


def reconcile_fault_slots(
    source: Sequence[dict[str, Any]],
    persisted: Sequence[dict[str, Any]],
    *,
    anchor: datetime,
    start: datetime,
    end: datetime,
    max_time_error_seconds: float,
    relative_value_error: float,
    acquired: Sequence[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """D12 十赫兹，按故障前的实时相位展开应采槽，逐槽检查历史值与独立源。"""
    period = SLOT_PERIOD
    if not anchor < start < end or not source:
        raise ValueError("invalid fault window or empty recording")
    expected, tolerance = acquisition_window(anchor, start, end, max_time_error_seconds)
    # 先按固定相位归槽。相邻周期即使漂入墙钟窗口也不能冒充正式槽。
    aligned = []
    off_grid = []
    for row in persisted:
        stamp = row["time"]
        slot = anchor + ((stamp - anchor + period / 2) // period) * period
        if abs((stamp - slot).total_seconds()) > tolerance:
            if slot in expected or start <= stamp < end:
                off_grid.append(stamp.isoformat())
        elif slot in expected:
            aligned.append((slot, row))
    counts = Counter(slot for slot, _ in aligned)
    unique = [row for slot, row in aligned if counts[slot] == 1 and row["quality"] == "GOOD"]
    # 有独立采集帧时，容差只用于计划归槽。模型相位不参与实际行键核对。
    if acquired is not None:
        captured = align_acquired(acquired, anchor, expected, tolerance)
        missing = expected - captured.keys()
        assert not missing, f"采集槽缺失 {len(missing)}，首缺 {min(missing).isoformat()}"
        reference = list(captured.values())
    else:
        reference = list(source)

    comparison = (
        reconcile_persisted(
            unique,
            reference,
            max_time_error_seconds=0 if acquired is not None else tolerance,
            relative_value_error=relative_value_error,
        )
        if unique
        else {"matched": 0}
    )
    matched = comparison["matched"]
    return {
        "phase_anchor": anchor.isoformat(),
        # DG 不与采集锁相。保留相邻步原值，供区别相位偏移、旧值和实际缺行。
        "adjacent_source_steps": _adjacent_steps(source, unique),
        "expected_slots": len(expected),
        "persisted_count": len(aligned) + len(off_grid),
        "slot_samples": [
            (slot.isoformat(), row["time"].isoformat(), row["value"], row["quality"])
            for slot, row in sorted(aligned, key=lambda pair: pair[0])
        ],
        "matched": matched,
        "missing": len(expected) - matched,
        "missing_slots": [s.isoformat() for s in sorted(expected - counts.keys())],
        "duplicate_persisted": sum(v - 1 for v in counts.values()),
        "off_grid": len(off_grid),
        "off_grid_times": off_grid,
        "coverage_fraction": matched / len(expected),
        "value_check": comparison,
    }


def _adjacent_steps(
    source: Sequence[dict[str, Any]], samples: Sequence[dict[str, Any]]
) -> list[dict[str, Any]]:
    """仅作诊断。保留同点采样前后两步，不对邻步补配或计入命中。"""
    from bisect import bisect_right

    groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for row in source:
        groups.setdefault((row["device_id"], row["point_id"]), []).append(row)
    for rows in groups.values():
        rows.sort(key=lambda row: row["time"])
    result = []
    for sample in samples:
        rows = groups.get((sample["device_id"], sample["point_id"]), [])
        index = bisect_right(rows, sample["time"], key=lambda row: row["time"])
        result.append(
            {
                "device": sample["device_id"],
                "point": sample["point_id"],
                "sample": sample["time"].isoformat(),
                "steps": [
                    (
                        row["time"].isoformat(),
                        (sample["time"] - row["time"]).total_seconds() * 1000,
                        row["value"],
                        row["quality"],
                    )
                    for row in rows[max(0, index - 1) : index + 1]
                ],
            }
        )
    return result


def _float32_timing(
    truth: list[dict[str, Any]], accepted: list[dict[str, Any]], limit: float
) -> dict[str, Any]:
    """单设备单点 Modbus 诊断。只配对双方均唯一的寄存器值，不能替代时标验收。"""

    def index(rows: list[dict[str, Any]]) -> dict[bytes, list[datetime]]:
        stamps: dict[bytes, list[datetime]] = {}
        for row in rows:
            if row["quality"] == "GOOD":
                stamps.setdefault(struct.pack(">f", row["value"]), []).append(row["time"])
        return stamps

    source = index(truth)
    received = index(accepted)
    differences = sorted(
        (received[key][0] - times[0]).total_seconds()
        for key, times in source.items()
        if len(times) == 1 and len(received.get(key, [])) == 1
    )
    return {
        "unique_pairs": len(differences),
        "outside_tolerance": sum(abs(d) > limit for d in differences),
        "min_delta_ms": differences[0] * 1000 if differences else None,
        "max_delta_ms": differences[-1] * 1000 if differences else None,
        "median_delta_ms": median(differences) * 1000 if differences else None,
        "unpaired_dg": len(truth) - len(differences),
        "unpaired_accepted": len(accepted) - len(differences),
    }


def reconcile_fault_evidence(
    directory: Path, *, max_time_error_seconds: float, relative_value_error: float
) -> dict[str, Any]:
    """离线复核独立观察器的单设备单点窗口，不以 DG 步数代替可靠批次数。"""

    def read(name: str) -> Any:
        return json.loads((directory / name).read_text(encoding="utf-8"))

    ids = read("ids.json")
    rows = read("rows.json")
    target = read("target.json")
    summary = read("summary.json")
    assert len(target) == summary["accepted"] and len(rows["dg"]) == summary["dg"]
    assert ids["source"] == summary["source"] and ids["source"] > 0
    batches_ok = (
        ids["source"] == ids["kafka"]
        and not ids["duplicates"]
        and not ids["identity_conflict"]
        and not ids["missing"]
    )
    for group in ("dg", "td", "rpc"):
        for row in rows[group]:
            row["time"] = datetime.fromisoformat(row["time"])
    identities = {(r["device_id"], r["point_id"]) for r in rows["dg"]}
    assert len(identities) == 1
    ((device, point),) = identities
    accepted = []
    sample_ids: set[str] = set()
    for stamp, source, record in target.values():
        (item,) = source
        assert datetime.fromisoformat(item["sample_time"]) == datetime.fromisoformat(stamp)
        assert (
            item["point_id"] == point and item["sample_id"] and item["sample_id"] not in sample_ids
        )
        sample_ids.add(item["sample_id"])
        if not record:
            batches_ok = False
        else:
            (stored,) = record[3]
            if any(
                item[field] != stored[field]
                for field in ("sample_id", "point_id", "quality", "value")
            ) or datetime.fromisoformat(record[2]) != datetime.fromisoformat(stamp):
                batches_ok = False
        if item["quality"] == "good":
            accepted.append(
                {
                    "device_id": device,
                    "point_id": point,
                    "quality": "GOOD",
                    "value": item["value"],
                    "time": datetime.fromisoformat(stamp),
                }
            )
    assert len(accepted) == summary["good"]
    physical = reconcile_persisted(
        rows["dg"],
        accepted,
        max_time_error_seconds=max_time_error_seconds,
        relative_value_error=relative_value_error,
    )
    physical["float32_timing"] = _float32_timing(rows["dg"], accepted, max_time_error_seconds)
    outputs = {}
    for group in ("td", "rpc"):
        if not accepted:
            outputs[group] = {
                "status": "FAIL" if rows[group] else "NO_VALID_SAMPLE",
                "observed": len(rows[group]),
            }
            continue

        # SQL 文本为 float32 的十进制表示，回转到同一位宽后逐样本精确核对。
        def key(r: dict[str, Any]) -> tuple[Any, ...]:
            return (
                r["device_id"],
                r["point_id"],
                r["time"],
                r["quality"],
                struct.pack(">f", r["value"]),
            )

        expected = Counter(map(key, accepted))
        actual = Counter(map(key, rows[group]))
        outputs[group] = {
            "status": "PASS" if expected == actual else "FAIL",
            "matched": sum((expected & actual).values()),
            "extra": sum((actual - expected).values()),
        }
    return {
        "case": summary["case"],
        "dg_to_collector": physical,
        "accepted_good": len(accepted),
        "source_batches": ids["source"],
        "js_to_kafka": "PASS" if batches_ok else "FAIL",
        "persistent_target": outputs,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="复核 D12 独立观察器的分段证据")
    parser.add_argument("directory", type=Path)
    parser.add_argument("--seconds", type=float, required=True)
    parser.add_argument("--relative", type=float, required=True)
    args = parser.parse_args()
    print(
        json.dumps(
            reconcile_fault_evidence(
                args.directory,
                max_time_error_seconds=args.seconds,
                relative_value_error=args.relative,
            ),
            indent=2,
        )
    )
