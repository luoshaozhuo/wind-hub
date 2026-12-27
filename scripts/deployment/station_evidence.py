"""离线复核双场评价输入和厂商发送值，不替代执行回执或评价结论。"""

from __future__ import annotations

import argparse
import csv
import gzip
import json
import math
from bisect import bisect_right
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any


def assess(folder: Path) -> dict[str, Any]:
    start = json.loads((folder / "summary.json").read_bytes())["start_ns"] / 1e9
    data: dict[str, list[tuple[float, float, str]]] = defaultdict(list)
    with gzip.open(folder / "values.tsv.gz", "rt") as stream:
        for _, device, point, stamp, _, value, quality in csv.reader(stream, delimiter="\t"):
            if point == "sim_demand_feedback" and device.startswith("WTG"):
                data[device].append(
                    (datetime.fromisoformat(stamp).timestamp() - start, float(value), quality)
                )
    if not data:
        raise ValueError("missing turbine demand feedback")
    windows = []
    for device, series in sorted(data.items()):
        series.sort()
        for offset in (1, 170, 310, 420):
            rows = [r for r in series if offset <= r[0] < offset + 106]
            if (
                len(rows) != 1060
                or any(row[2] != "good" or not math.isfinite(row[1]) for row in rows)
                or any(
                    abs(b[0] - a[0] - 0.1) > 0.000002 for a, b in zip(rows, rows[1:], strict=False)
                )
            ):
                raise ValueError(f"incomplete demand evidence {device}/{offset}")
            changes = [abs(b[1] - a[1]) for a, b in zip(rows, rows[1:], strict=False)]
            windows.append(
                {
                    "device": device,
                    "start_s": offset,
                    "changes": sum(d != 0 for d in changes),
                    "over_100kw": sum(d > 100000 for d in changes),
                    "peak_w": max(changes),
                }
            )
    result: dict[str, Any] = {"windows": windows}
    if not (folder / "adoption.tsv.gz").exists():
        return result
    signals: dict[str, list[tuple[float, str]]] = defaultdict(list)
    with gzip.open(folder / "inputs.tsv.gz", "rt") as stream:
        for _, _, device, point, ns, raw, q in csv.reader(stream, delimiter="\t"):
            if (
                device == "FAST01"
                and point in {"pfr_active", "pfr_target", "pfr_event_id"}
                and q == "good"
            ):
                signals[point].append((int(ns) / 1e9 - start, raw))
    for items in signals.values():
        items.sort()
    observations = []
    with gzip.open(folder / "adoption.tsv.gz", "rt") as stream:
        for row in csv.DictReader(stream, delimiter="\t"):
            if float(row["adopted_P"]) != 1050:
                continue
            t = float(row["offset_s"])
            evidence: dict[str, Any] = {"offset_s": t, "send_kw": float(row["send_P"])}
            for name in ("pfr_active", "pfr_target", "pfr_event_id"):
                items = signals[name]
                index = bisect_right(items, t, key=lambda item: item[0]) - 1
                evidence[name] = (
                    items[index][1] if index >= 0 and t - items[index][0] <= 0.1 else None
                )
            observations.append(evidence)
    result["adopted_1050"] = observations
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    print(json.dumps(assess(parser.parse_args().folder), indent=2, allow_nan=False))
