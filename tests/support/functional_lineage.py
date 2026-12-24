"""离线核对仿真场 EM 输入。两遍读取同一份只读导出，不合并不同运行窗口。"""

from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from collections.abc import Iterator
from pathlib import Path
from typing import Any


def _rows(path: Path, stages: set[str]) -> Iterator[dict[str, Any]]:
    with path.open(encoding="utf8") as stream:
        for line in stream:
            row = json.loads(line)
            if row["farm_id"] != "simulation":
                raise ValueError("unexpected farm")
            if row["stage"] in stages:
                row["info"] = json.loads(row["value"]["value_text"])
                yield row


def lineage(trace: Path, controls: list[Path]) -> Iterator[dict[str, Any]]:
    """以外部命令清单为分母，缺项、重复、错代或样本分片不全均须显式记录。"""
    index: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
    batches: set[tuple[str, str]] = set()
    for row in _rows(trace, {"em_timing"}):
        name = row["signal_id"]
        if name in {"allocation", "inputs", "binding", "submit", "target"}:
            index[name, row["device_id"], row["cycle_id"]].append(row)
        if name == "inputs":
            batches.add((row["info"]["origin"], row["info"]["batch_id"]))
    marks: dict[tuple[str, str], set[str]] = defaultdict(set)
    instances: dict[tuple[str, str, str], set[str]] = defaultdict(set)
    for row in _rows(trace, {"collector_timing", "sink_timing"}):
        key = (row["device_id"], row["cycle_id"])
        if key in batches:
            instances[*key, row["stage"]].add(row["instance_id"])
            allowed = (
                ("T02", "T03", "T04", "T05", "callback_ns")
                if row["stage"] == "collector_timing"
                else ("T06", "T07", "T08", "T09")
            )
            marks[key].update(k for k in allowed if str(row["info"].get(k, "")).isdigit())
    seen: set[str] = set()
    for path in controls:
        with path.open(encoding="utf8") as stream:
            for command in csv.DictReader(stream, delimiter="\t"):
                cmd, device, cycle, request = (
                    command[k] for k in ("command", "device", "cycle", "request")
                )
                if not cmd or cmd in seen:
                    raise ValueError("invalid or duplicate command")
                seen.add(cmd)
                issues: set[str] = set()
                links = []
                try:
                    (binding,) = [
                        r
                        for r in index["binding", device, cycle]
                        if r["command_id"] == cmd and r["request_id"] == request
                    ]
                    axis = binding["info"]["channel"]

                    def select(
                        name: str,
                        dev: str,
                        identity: str,
                        binding: dict[str, Any] = binding,
                        axis: str = axis,
                    ) -> list[dict[str, Any]]:
                        return [
                            r
                            for r in index[name, dev, identity]
                            if r["instance_id"] == binding["instance_id"]
                            and r["config_hash"] == binding["config_hash"]
                            and r["info"]["channel"] == axis
                        ]

                    (submit,) = [
                        r for r in select("submit", device, cycle) if r["request_id"] == request
                    ]
                    if not submit["info"].get("T18"):
                        issues.add("T18")
                    (allocation,) = select("allocation", device, cycle)
                    a = allocation["info"]
                    calc = a["control_cycle_id"]
                    (target,) = select("target", "simulation", calc)
                    stamp = target["info"]["T13"]
                    if (
                        not stamp
                        or not a["target_id"]
                        or target["info"]["target_id"] != a["target_id"]
                    ):
                        raise ValueError("target")
                    snapshots = {(cycle, a.get("input_snapshot_ns", stamp))}
                    if a.get("input_snapshot_ns", stamp) != stamp:
                        snapshots.add((calc, stamp))
                    for identity, at in sorted(snapshots):
                        for dev in (device, "simulation"):
                            inputs = [
                                r["info"]
                                for r in select("inputs", dev, identity)
                                if r["info"]["control_cycle_id"] == calc
                                and r["info"]["T13"] == at
                                and r["info"]["target_id"] == a["target_id"]
                            ]
                            if not inputs:
                                issues.add(dev + "/inputs")
                            groups: dict[tuple[str, str, str, int], list[int]] = defaultdict(list)
                            for x in inputs:
                                origin, batch = x["origin"], x["batch_id"]
                                if dev == "simulation" and origin != "GRID_SIM01":
                                    issues.add("unexpected_grid")
                                key = (origin, batch)
                                groups[origin, batch, x["T10"], x["count"]].append(x["part"])
                                times = {
                                    sample[2] for sample in x["samples"] if sample[1] and sample[2]
                                }
                                if not times or any(not s[1] or not s[2] for s in x["samples"]):
                                    issues.add(origin + "/sample")
                                if len(x["samples"]) != min(16, x["count"] - 16 * x["part"]):
                                    issues.add(origin + "/count")
                                required = {"T04", "T05", "T06", "T07", "T08", "T09"}
                                if "callback_ns" not in marks[key]:
                                    required.update(("T02", "T03"))
                                missing = sorted(required - marks[key])
                                if any(
                                    len(instances[*key, stage]) > 1
                                    for stage in ("collector_timing", "sink_timing")
                                ):
                                    issues.add(origin + "/ambiguous_instance")
                                issues.update(origin + "/" + m for m in missing)
                                links.append(
                                    {
                                        "origin": origin,
                                        "batch": batch,
                                        "snapshot": at,
                                        "samples": x["samples"],
                                        "missing": missing,
                                    }
                                )
                            for (_, _, _, count), parts in groups.items():
                                if count <= 0 or sorted(parts) != list(range((count + 15) // 16)):
                                    issues.add(dev + "/fragments")
                except (KeyError, ValueError, TypeError, IndexError) as exc:
                    issues.add("identity_or_scope/" + type(exc).__name__)
                yield {"command": cmd, "device": device, "issues": sorted(issues), "links": links}
    if not seen:
        raise ValueError("no control evidence")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", type=Path)
    parser.add_argument("controls", nargs="+", type=Path)
    args = parser.parse_args()
    for result in lineage(args.trace, args.controls):
        print(json.dumps(result, ensure_ascii=False))
