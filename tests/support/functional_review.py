"""离线对齐 EM 受理有效期、分配上限和并网点遥测。仅作诊断，不签发通过。"""

from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path
from statistics import fmean
from typing import Any

from tests.support.functional_agc import DEVICES


def _stamp(value: str) -> float:
    instant = datetime.fromisoformat(value)
    if instant.tzinfo is None:
        raise ValueError("missing timezone")
    return instant.timestamp()


def review(log: Path, grab: Path, *, avc: bool = False) -> dict[str, Any]:
    orders: dict[str, dict[str, Any]] = {}
    scopes: dict[str, dict[str, Any]] = {}
    intervals: list[tuple[float, float, float]] = []
    unresolved: dict[str, str] = {}
    allocations: dict[str, dict[str, Any]] = {}
    malformed = 0
    cutoff = float("inf")
    disarmed = False
    with log.open(encoding="utf8") as stream:
        for line in stream:
            try:
                frame = json.loads(line)
            except json.JSONDecodeError:
                malformed += 1
                continue
            kind, data = frame["kind"], frame["data"]
            if kind == "scope_order":
                scopes[data["request_id"]] = data
            elif kind == "scope" and data.get("accepted"):
                scope = scopes.get(data["request_id"])
                if scope and bool(scope.get("enabled")) == bool(data.get("effective_enabled")):
                    scopes.pop(data["request_id"])
                    disarmed = scope["scope"] == "CONTROL_SCOPE_SERVICE" and not scope.get(
                        "enabled"
                    )
                    if disarmed:
                        cutoff = _stamp(data["processed_at"])
            elif kind == "order":
                orders[data["request_id"]] = data
            elif kind == "receipt" and data.get("accepted") and data.get("target_valid"):
                order = orders.pop(data["request_id"])
                start, end = _stamp(data["processed_at"]), _stamp(order["expires_at"])
                if (
                    order["target"] != data["accepted_target"]
                    or end <= start
                    or (intervals and start <= intervals[-1][0])
                ):
                    raise ValueError("invalid target receipt or chronology")
                intervals.append((start, end, order["target"]["q_avc_kvar" if avc else "p_agc_kw"]))
            elif kind == "control_execution":
                update = data["data"]
                for item in update["items"]:
                    if (
                        item["progress"] == "COMMAND_PROGRESS_APPLIED"
                        and item.get("io_settled")
                        and item.get("outcome") == "CONFIRMED_SUCCESS"
                    ):
                        unresolved.pop(item["command_id"], None)
                    else:
                        unresolved[item["command_id"]] = update["cycle_id"]
            elif (
                kind == "device_control"
                and (a := data["data"].get("allocation"))
                and allocations.setdefault(a["cycle_id"], a) != a
            ):
                raise ValueError("conflicting allocation")

    def active(t: float) -> float | None:
        for start, end, target in reversed(intervals):
            if t >= start:
                return target if t < min(end, cutoff) else None
        return None

    levels = (300, -300, 0) if avc else (1500, 2250, 1200)
    unit = "kvar" if avc else "kw"
    grid_point = "sim_reactive_power__grid_sim" if avc else "sim_active_power__grid_sim"
    grid: dict[int, list[tuple[float, float]]] = {k: [] for k in levels}
    bad = 0
    with grab.open(encoding="utf8") as capture:
        for line in capture:
            if not line.startswith("V "):
                continue
            _, _, device, body = line.split(" ", 3)
            if device != "GRID_SIM01":
                continue
            point = json.loads(body)
            if point["point_id"] != grid_point:
                continue
            t = _stamp(point["sample_time"])
            power = active(t)
            if power is not None:
                if point["quality"] == "good":
                    grid[int(power)].append((t, point["value"] / 1000))
                else:
                    bad += 1
    # 同值续期仅在有效期连续时合并，重新出现的阶跃必须独立计算。
    windows: list[tuple[float, float, float]] = []
    for index, (start, end, level) in enumerate(intervals):
        stop = min(end, cutoff, intervals[index + 1][0] if index + 1 < len(intervals) else end)
        if stop <= start:
            continue
        if windows and windows[-1][1] == start and windows[-1][2] == level:
            start = windows.pop()[0]
        windows.append((start, stop, level))
    tracking = []
    for start, stop, level in windows:
        points = [(t, v) for t, v in grid[int(level)] if start <= t < stop]
        errors = [abs(v - level) for _, v in points]
        tail = [v for t, v in points if t >= stop - 5]
        tracking.append(
            {
                "start": start,
                "end": stop,
                f"target_{unit}": level,
                "samples": len(points),
                f"mae_{unit}": fmean(errors) if errors else None,
                f"max_error_{unit}": max(errors, default=None),
                "tail_samples": len(tail),
                f"tail_grid_{unit}": fmean(tail) if tail else None,
            }
        )
    stages = []
    for k in levels:
        limits = []
        for a in allocations.values():
            if active(_stamp(a["snapshot_at"])) != k:
                continue
            rows = a["allocations"]
            if len(rows) != 3 or {r["device_id"] for r in rows} != set(DEVICES):
                raise ValueError("incomplete turbine allocation")
            if avc:
                bound = "q_lower_kvar" if k < 0 else "q_upper_kvar"
                limits.append(sum(r[bound] for r in rows))
            else:
                limits.append(sum(r.get("p_upper_kw", 0) for r in rows))
        ends = [
            min(end, cutoff, intervals[i + 1][0] if i + 1 < len(intervals) else end)
            for i, (_, end, target) in enumerate(intervals)
            if target == k
        ]
        last = next(((start, stop) for start, stop, level in reversed(windows) if level == k), None)
        tail = [v for t, v in grid[k] if last and max(last[0], last[1] - 5) <= t < last[1]]
        stages.append(
            {
                f"target_{unit}": k,
                "receipts": len(ends),
                "cycles": len(limits),
                ("above_target" if k < 0 else "below_target"): sum(
                    (x > k if k < 0 else x < k) for x in limits
                ),
                (f"mean_lower_{unit}" if k < 0 else f"mean_upper_{unit}"): fmean(limits)
                if limits
                else None,
                "tail_samples": len(tail),
                f"tail_grid_{unit}": fmean(tail) if tail else None,
            }
        )
    return {
        "stages": stages,
        "tracking_windows": tracking,
        "invalid_samples": bad,
        "malformed_lines": malformed,
        "unconfirmed_requests": sorted([*orders, *scopes]),
        "unresolved_commands": unresolved,
        "disarm_confirmed": disarmed,
        "expiry_intervals": [
            {
                "previous_start": a[0],
                "expiry": a[1],
                "next_start": b[0],
                "gap_ms": (b[0] - a[1]) * 1000,
            }
            for a, b in zip(intervals, intervals[1:], strict=False)
            if b[0] > a[1]
        ],
        "expiry_gaps": sum(b[0] > a[1] for a, b in zip(intervals, intervals[1:], strict=False)),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("log", type=Path)
    parser.add_argument("grab", type=Path)
    parser.add_argument("--avc", action="store_true")
    parser.add_argument("--clock", type=Path)
    args = parser.parse_args()
    result = review(args.log, args.grab, avc=args.avc)
    if args.clock:
        from tests.support.functional_clock import diagnose

        clocks = diagnose(args.clock)
        for gap in result["expiry_intervals"]:
            begin = round(gap["previous_start"] * 1e9)
            end = round(gap["next_start"] * 1e9)
            gap["covered"] = clocks["start_ns"] <= begin and clocks["end_ns"] >= end
            gap["jumps"] = [
                i
                for i, (a, b, *_) in enumerate(clocks["jumps"])
                if max(begin, min(a, b)) < min(end, max(a, b))
            ]
    print(json.dumps(result, allow_nan=False))
