"""离线核对仿真场风机有功、无功设定与独立反馈。报文关联只提供候选证据。"""

import argparse
import json
import math
import struct
from bisect import bisect_left
from collections import Counter, defaultdict
from collections.abc import Iterator
from datetime import UTC, datetime
from itertools import pairwise
from pathlib import Path
from typing import Any

import msgspec

from contracts.redis_frame import Definition, Layout

WINDOW = 100_000_000
REGISTERS = {1: "readback_active", 5: "readback_reactive"}
Key = tuple[str, str]
Sample = tuple[int, bytes | None]


def _ns(text: str) -> int:
    value = datetime.fromisoformat(text)
    if value.utcoffset() is None:
        raise ValueError("缺少时区")
    delta = value - datetime(1970, 1, 1, tzinfo=UTC)
    return (delta.days * 86400 + delta.seconds) * 10**9 + delta.microseconds * 1000


def _float(value: Any) -> bytes | None:
    if type(value) not in (int, float) or not math.isfinite(value):
        return None
    return struct.pack(">f", value)


def _lines(path: Path) -> Iterator[Any]:
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            yield json.loads(line)


def _writes(path: Path) -> dict[Key, list[Sample]]:
    """仅解读标准风机场独立、完整的 FC16 单浮点请求。分片或合并报文不推测。"""
    writes: dict[Key, list[Sample]] = defaultdict(list)
    seen = set()
    with path.open() as stream:
        for row in stream:
            parts = row.split()
            if len(parts) != 9:
                continue
            packet = bytes.fromhex(parts[8])
            if (
                len(packet) != 17
                or packet[2:8] != bytes.fromhex("0000000b0110")
                or packet[10:13] != b"\x00\x02\x04"
            ):
                continue
            port = int(parts[5])
            index = 1 if port == 15321 else port - 15400
            point = REGISTERS.get(int.from_bytes(packet[8:10], "big"))
            token = tuple(parts[2:7])
            if not point or not (port == 15321 or 2 <= index <= 50) or token in seen:
                continue
            seen.add(token)
            writes[f"WTG_SIM{index:02}", point].append((int(parts[0]), packet[-4:]))
    return writes


def classify(
    start: int,
    wire: int,
    value: bytes,
    model: list[Sample],
    reads: list[tuple[int, int, bytes]],
    *,
    next_accept: int | None = None,
) -> tuple[str, int, int, int]:
    """首个模型步必须发生变化，模型之后的有效独立采集与可读时刻均须在窗内。"""
    end = start + WINDOW
    if next_accept is not None and wire >= next_accept:
        return "SUPERSEDED", 0, 0, 0
    if not start <= wire < end:
        return "NO_UNIQUE_WRITE", 0, 0, 0
    for (prev, old), (at, new) in pairwise(model):
        if not prev < wire <= at:
            continue
        if old is None or new is None:
            return "INVALID_MODEL", at, 0, 0
        if old == value:
            return "PREEXISTING", at, 0, 0
        if at >= end:
            return "LATE_MODEL", at, 0, 0
        if next_accept is not None and at >= next_accept:
            return "SUPERSEDED", at, 0, 0
        if new != value:
            return "DIFFERENT_NEXT_STEP", at, 0, 0
        for sampled, visible, actual in reads:
            if at <= sampled <= visible and actual == value:
                if next_accept is not None and visible >= next_accept:
                    return "SUPERSEDED_READ", at, sampled, visible
                return ("OBSERVED" if visible < end else "LATE_READ"), at, sampled, visible
        return "NO_READ", at, 0, 0
    return "MISSING_MODEL_BOUNDARY", 0, 0, 0


def first_sample(slots: list[int], changed: int, accepted: int, sampled: int) -> tuple[int, str]:
    """首个受理帧与首个相符帧分开，缺观察证据不能推断设备返回旧值。"""
    pos = bisect_left(slots, changed)
    if not changed or pos == len(slots):
        return 0, "NO_SLOT"
    first = slots[pos]
    if first >= accepted + WINDOW:
        return first, "FIRST_LATE"
    if not sampled:
        return first, "NO_MATCH"
    if sampled < first:
        raise ValueError("相符帧缺少首采记录")
    return first, "FIRST_MATCH" if first == sampled else "LATER_MATCH"


def _slots(path: Path) -> dict[str, list[int]]:
    slots: dict[str, list[int]] = defaultdict(list)
    with path.open() as stream:
        for line in stream:
            parts = line.split()
            if parts and parts[0] == "accept":
                rows = slots[parts[1]]
                at = int(parts[2]) * 1000
                if rows and at <= rows[-1]:
                    raise ValueError("同一设备受理帧时标未推进")
                rows.append(at)
    return slots


def audit(folder: Path, manifest: Path) -> Iterator[dict[str, Any]]:
    """输入单次运行目录和同场绑定。保留全部窗内受理，不外推上游计划。"""
    begin, finish = _lines(folder / "clock")
    start, end = begin[0], finish[0]
    if begin[2] != "begin" or finish[2] != "end" or not start < end:
        raise ValueError("计量窗口无效")
    launched, stopped = _lines(folder / "generation")
    if not (
        launched[2]["accepted"]
        and stopped[2]["accepted"]
        and stopped[2]["actualState"] == "STOPPED"
        and launched[0] <= start < end <= stopped[0]
    ):
        raise ValueError("计量窗不属于单一运行代")
    generation = launched[2]["generationId"]
    obs = folder / "obs"
    slots = _slots(obs / "slots")
    deliveries: dict[tuple[str, int], dict[str, Any]] = {}
    evidence = obs / f"{generation}-gateway.jsonl"
    if evidence.exists():
        for entry in _lines(evidence):
            token = (entry["device_id"], entry["sequence"])
            if (
                entry["generation_id"] != generation
                or token in deliveries
                or not _ns(entry["produced_at"]) <= entry["started_ns"] <= entry["returned_ns"]
            ):
                raise ValueError("分发凭证跨代、重复或时标倒置")
            deliveries[token] = entry
    steps: dict[tuple[str, int], int] = {}
    bindings: dict[Key, str] = {}
    for item in json.loads(manifest.read_text())["feedback"]["points"]:
        key = item["device"], item["role"].removeprefix("feedback:")
        if key in bindings or item["direction"] != "read" or item["purpose"] != "binding":
            raise ValueError("反馈绑定不唯一或不可读")
        bindings[key] = item["point"]
    model: dict[Key, list[Sample]] = defaultdict(list)
    sequence = None
    for step in _lines(obs / f"{generation}-model.jsonl"):
        if step["generation_id"] != generation or (
            sequence is not None and step["sequence"] != sequence + 1
        ):
            raise ValueError("模型跨代或缺步")
        sequence = step["sequence"]
        present: set[Key] = set()
        for row in step["points"]:
            if row["point_id"] in REGISTERS.values():
                key = row["device_id"], row["point_id"]
                when = _ns(row["source_time"])
                if key in present or (model[key] and when <= model[key][-1][0]):
                    raise ValueError("反馈点重复或时标未推进")
                present.add(key)
                steps[key[0], when] = step["sequence"]
                model[key].append((when, _float(row["value"])))
        if present != {(d, p) for (d, _), p in bindings.items() if p in REGISTERS.values()}:
            raise ValueError("模型反馈步与清单不一致")
    layouts = {}
    with (obs / "definitions").open("rb") as stream:
        for raw in stream:
            definition = msgspec.json.decode(raw, type=Definition)
            if definition.device in layouts:
                raise ValueError("同设备存在多个采集布局")
            layouts[definition.device] = Layout(definition)
    reads: dict[Key, list[tuple[int, int, bytes]]] = defaultdict(list)
    with (folder / "raw").open() as stream:
        for raw_row in stream:
            name, stamp, data = raw_row.split()
            if not name.startswith("WTG_SIM"):
                continue
            visible = int(stamp)
            for cell in layouts[name].frame(bytes.fromhex(data)).expanded():
                if (
                    cell.point not in REGISTERS.values()
                    or cell.quality != "good"
                    or visible >= cell.expiry * 10**6
                ):
                    continue
                actual = _float(cell.value)
                if actual is not None:
                    reads[name, cell.point].append((cell.at * 1000, visible, actual))
    writes = _writes(folder / "gateway_g2.trace")
    events: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for event in _lines(obs / "commands.jsonl"):
        events[event["command_id"]].append(event)
    boundaries: dict[Key, list[tuple[int, str]]] = defaultdict(list)
    for identity, trace in events.items():
        for item in trace:
            if item["state"] == "ACCEPTED":
                boundaries[item["device_id"], item["point_id"]].append(
                    (_ns(item["occurred_at"]), identity)
                )
    following: dict[str, int] = {}
    for axis in boundaries.values():
        for (accepted_at, identity), (later, other) in pairwise(sorted(axis)):
            following.setdefault(identity, later)
            if accepted_at == later:
                following[other] = later
    applied: dict[tuple[int, int, int], dict[str, Any]] = {}
    installs = obs / "installed.jsonl"
    if installs.exists():
        for record in _lines(installs):
            if not _ns(record["source"]) <= record["read_ns"] <= record["apply_ns"]:
                raise ValueError("网关快照时序倒置")
            if record["port"] is None:
                continue
            token_g2 = (record["port"], record["sequence"], _ns(record["source"]))
            if token_g2 in applied:
                raise ValueError("同一快照重复安装")
            applied[token_g2] = record
    used: set[tuple[Key, str, int]] = set()
    for identity, trace in events.items():
        accepted = [x for x in trace if x["state"] == "ACCEPTED"]
        if len(accepted) != 1:
            raise ValueError("命令缺少唯一受理记录")
        command = accepted[0]
        at = _ns(command["occurred_at"])
        if not start <= at < end:
            continue
        device = command["device_id"]
        point = bindings[device, command["point_id"]]
        key = device, point
        value = _float(command["requested_value"])
        if value is None or point not in REGISTERS.values():
            raise ValueError("非风机有功或无功设定")
        matches = [t for t, v in writes[key] if at <= t < at + WINDOW and v == value]
        wire = matches[0] if len(matches) == 1 else 0
        reason, changed, sampled, visible = classify(
            at, wire, value, model[key], reads[key], next_accept=following.get(identity)
        )
        if wire:
            tokens = {(key, "wire", wire)}
            if reason == "OBSERVED":
                tokens.update({(key, "model", changed), (key, "sample", sampled)})
            if used & tokens:
                raise ValueError("跨命令复用同一物理证据")
            used.update(tokens)
        states = [x["state"] for x in trace]
        confirmed = (
            states
            in (
                ["ACCEPTED", "EXECUTING", "SUCCEEDED"],
                ["ACCEPTED", "CONNECTING", "EXECUTING", "SUCCEEDED"],
            )
            and trace[-1]["outcome"] == "CONFIRMED_SUCCESS"
            and all(
                all(
                    x[k] == command[k]
                    for k in ("request_id", "caller_id", "device_id", "point_id", "requested_value")
                )
                for x in trace
            )
            and all(_ns(x["occurred_at"]) <= _ns(y["occurred_at"]) for x, y in pairwise(trace))
        )
        installed = reason in {"OBSERVED", "LATE_READ", "NO_READ", "SUPERSEDED_READ"} or (
            reason == "LATE_MODEL" and (changed, value) in model[key]
        )
        first, relation = (
            first_sample(slots[device], changed, at, sampled)
            if installed
            else (0, "NO_CHANGE_EVIDENCE")
        )
        delivery = deliveries.get((device, steps.get((device, changed), -1))) if installed else None
        installation = None
        if delivery and device.startswith("WTG_SIM"):
            index = int(device.removeprefix("WTG_SIM"))
            port = 15321 if index == 1 else 15400 + index
            installation = applied.get((port, delivery["sequence"], _ns(delivery["produced_at"])))
        yield {
            "installation": installation,
            "crossed_at": ("sample" if sampled >= following[identity] else "visibility")
            if reason == "SUPERSEDED_READ"
            else None,
            "next_accepted_ns": following.get(identity),
            "first_collector_ns": first,
            "first_relation": relation,
            "gateway": delivery,
            "generation": generation,
            "command_id": identity,
            "request_id": command["request_id"],
            "device": device,
            "feedback": point,
            "accepted_ns": at,
            "wire_ns": wire,
            "model_ns": changed,
            "sampled_ns": sampled,
            "visible_ns": visible,
            "confirmed": confirmed,
            "states": states,
            "terminal_ns": _ns(trace[-1]["occurred_at"]) if confirmed else None,
            "dispatch_ns": _ns(trace[-1]["dispatched_at"])
            if trace[-1].get("dispatched_at")
            else None,
            "reason": reason,
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    rows = list(audit(args.folder, args.manifest))
    if not rows:
        raise ValueError("缺少受理分母")
    with args.output.open("x", encoding="utf-8") as dest:
        for item in rows:
            print(json.dumps(item), file=dest)
    print(
        json.dumps(
            {
                "accepted": len(rows),
                "confirmed": sum(x["confirmed"] for x in rows),
                "feedback": Counter(x["reason"] for x in rows),
            }
        )
    )
