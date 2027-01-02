"""离线核对仿真场风机有功、无功设定与独立反馈。报文关联只提供候选证据。"""

import argparse
import json
import math
import struct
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
    start: int, wire: int, value: bytes, model: list[Sample], reads: list[tuple[int, int, bytes]]
) -> tuple[str, int, int, int]:
    """首个模型步必须发生变化，模型之后的有效独立采集与可读时刻均须在窗内。"""
    end = start + WINDOW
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
        if new != value:
            return "DIFFERENT_NEXT_STEP", at, 0, 0
        for sampled, visible, actual in reads:
            if at <= sampled <= visible and actual == value:
                return ("OBSERVED" if visible < end else "LATE_READ"), at, sampled, visible
        return "NO_READ", at, 0, 0
    return "MISSING_MODEL_BOUNDARY", 0, 0, 0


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
        reason, changed, sampled, visible = classify(at, wire, value, model[key], reads[key])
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
        yield {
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
