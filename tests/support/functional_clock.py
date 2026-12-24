"""分层只读采时，记录原始三钟。只诊断，不改变运行时钟或采样判据。"""

import argparse
import csv
import json
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


def capture(path: Path, seconds: int) -> None:
    """单调钟定长观测，独占新文件，缺失原始单调钟时留空。"""
    if seconds < 180:
        raise ValueError("minimum observation is 180 seconds")
    raw = getattr(time, "CLOCK_MONOTONIC_RAW", None)
    with path.open("x", encoding="ascii", newline="", buffering=1) as stream:
        writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
        writer.writerow(["wall_ns", "monotonic_ns", "raw_ns"])
        start = time.monotonic_ns()
        while True:
            wall = time.time_ns()
            mono = time.monotonic_ns()
            writer.writerow([wall, mono, time.clock_gettime_ns(raw) if raw is not None else None])
            if mono - start >= seconds * 10**9:
                break
            time.sleep(0.1)


def diagnose(path: Path, *, begin_ns: int | None = None) -> dict[str, Any]:
    """输出完整跳变区间；100 ms 为诊断标记，不能替代逐槽验收。"""
    with path.open(encoding="ascii") as stream:
        rows = [
            (int(x["wall_ns"]), int(x["monotonic_ns"]), int(x["raw_ns"]) if x["raw_ns"] else None)
            for x in csv.DictReader(stream, delimiter="\t")
        ]
    if len(rows) < 2:
        raise ValueError("incomplete clock evidence")
    if begin_ns is not None:
        # 只取真实时钟样本，不将跳变内的时间按比例插值。
        stop = begin_ns + 600_000_000_000
        if rows[0][0] > begin_ns or rows[-1][0] < stop:
            raise ValueError("clock does not cover requested window")
        if any(b[0] <= a[0] for a, b in zip(rows, rows[1:], strict=False)):
            raise ValueError("ambiguous UTC window after clock regression")
        left = next(i for i, r0 in enumerate(rows) if r0[0] >= begin_ns)
        right = next(i for i, r0 in enumerate(rows) if r0[0] >= stop)
        rows = rows[left : right + 1]
        if len(rows) < 2:
            raise ValueError("window skipped by clock jump")
    jumps = []
    stalls = []
    for i, (a, b) in enumerate(zip(rows, rows[1:], strict=False), 1):
        delta = b[1] - a[1]
        if (
            delta <= 0
            or (a[2] is None) != (b[2] is None)
            or (a[2] is not None and b[2] is not None and b[2] <= a[2])
        ):
            raise ValueError("invalid clock chronology")
        if delta > 300_000_000:
            stalls.append(i)
        skew = b[0] - a[0] - delta
        if b[0] <= a[0] or abs(skew) >= 100_000_000:
            jumps.append([a[0], b[0], delta, skew])
    m = rows[-1][1] - rows[0][1]
    w = rows[-1][0] - rows[0][0]
    first, last = rows[0][2], rows[-1][2]
    r = last - first if last is not None and first is not None else None
    return {
        "samples": len(rows),
        "requested_begin_ns": begin_ns,
        "mono_to_raw": m / r if r else None,
        "wall_minus_mono_ns": w - m,
        "raw_minus_mono_ns": None if r is None else r - m,
        "wall_minus_raw_ns": None if r is None else w - r,
        "scheduled_periods": m / 100_000_000,
        "boundary_error_ns": None
        if begin_ns is None
        else [rows[0][0] - begin_ns, rows[-1][0] - stop],
        "start_ns": rows[0][0],
        "end_ns": rows[-1][0],
        "wall_ns": w,
        "mono_ns": m,
        "raw_ns": r,
        "jumps": jumps,
        "stalls": stalls,
        "review_required": bool(
            jumps
            or stalls
            or (
                begin_ns is not None
                and (rows[0][0] - begin_ns >= 100_000_000 or rows[-1][0] - stop >= 100_000_000)
            )
            or m < 180_000_000_000
            or abs(w - m) >= 100_000_000
            or r is None
            or abs(m - r) >= 100_000_000
        ),
    }


def correlate(report: dict[str, Any], grab: Path) -> list[dict[str, Any]]:
    """按源序保留长间隔和回退，跳变区间仅作交叠证据，不据此自动归因。"""
    previous: dict[str, int] = {}
    gaps = []
    epoch = datetime(1970, 1, 1, tzinfo=UTC)
    with grab.open() as stream:
        for line in stream:
            if not line.startswith("P "):
                continue
            _, sequence, device, instant, _ = line.split(" ", 4)
            delta = datetime.fromisoformat(instant) - epoch
            end = ((delta.days * 86400 + delta.seconds) * 1000000 + delta.microseconds) * 1000
            start = previous.get(device)
            previous[device] = end
            if start is None or 0 < end - start <= 300000000:
                continue
            low, high = sorted((start, end))
            gaps.append(
                {
                    "device": device,
                    "seq": int(sequence),
                    "from_ns": start,
                    "to_ns": end,
                    "gap_us": (end - start) // 1000,
                    "covered": report["start_ns"] <= low and high <= report["end_ns"],
                    "overlap": [
                        i
                        for i, (a, b, *_) in enumerate(report["jumps"])
                        if max(low, min(a, b)) < min(high, max(a, b))
                    ],
                }
            )
    if not previous:
        raise ValueError("empty capture")
    return gaps


def compare_layers(report: dict[str, Any], peer: dict[str, Any]) -> dict[str, Any]:
    """只统计双方共同覆盖的 UTC 区间，不能用同窗代替因果判定。"""
    first = max(report["start_ns"], peer["start_ns"])
    last = min(report["end_ns"], peer["end_ns"])
    if last <= first:
        raise ValueError("no shared clock window")

    def intervals(data: dict[str, Any]) -> list[tuple[int, int]]:
        return [
            (min(a, b), max(a, b))
            for a, b, *_ in data["jumps"]
            if first <= min(a, b) and max(a, b) <= last
        ]

    local, remote = intervals(report), intervals(peer)
    return {
        "common_ns": last - first,
        "local_jumps": len(local),
        "peer_jumps": len(remote),
        "local_with_peer_overlap": sum(
            any(max(a, c) < min(b, d) for c, d in remote) for a, b in local
        ),
        "peer_raw_available": peer["raw_ns"] is not None,
        "peer_review_required": peer["review_required"],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("path", type=Path)
    parser.add_argument("--peer", action="append", type=Path, default=[])
    parser.add_argument("--seconds", type=int)
    parser.add_argument("--grab", type=Path)
    parser.add_argument("--begin-ns", type=int, help="原始 BEGIN 的 UTC 纳秒值，独立计算 600 秒窗")
    args = parser.parse_args()
    if args.seconds is not None:
        capture(args.path, args.seconds)
    report = diagnose(args.path)
    if args.peer:
        report["layers"] = [compare_layers(report, diagnose(path)) for path in args.peer]
        report["review_required"] |= any(layer["peer_jumps"] for layer in report["layers"])
    if args.begin_ns is not None:
        window = diagnose(args.path, begin_ns=args.begin_ns)
        report["window"] = window
        report["review_required"] |= window["review_required"]
    if args.grab:
        report["source_gaps"] = correlate(report, args.grab)
    print(json.dumps(report))
    raise SystemExit(2 if report["review_required"] else 0)
