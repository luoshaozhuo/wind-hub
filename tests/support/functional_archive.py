"""先停控，再从 EE 的只读身份逐页取证，离线按实例对账。"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
from collections import defaultdict
from collections.abc import Iterable, Iterator
from pathlib import Path

import grpc
from google.protobuf.json_format import MessageToJson, Parse

from contracts import storage_service_pb2 as pb
from contracts import storage_service_pb2_grpc as rpc

_SCOPE = (
    "simulation",
    "WTG_SIM01",
    "WTG_I104_SIM",
    "WTG_ADS_SIM",
    "GRID_SIM01",
    "BESS_SIM01",
    "PPC_SIM01",
    "PV_SIM01",
)
_FINAL = re.compile(
    r"Control archive final instance=(\w+) produced=(\d+) confirmed=(\d+) dropped=(\d+)"
)
_TIMING = re.compile(
    r"Timing final role=(\w+) instance=(\w+) attempted=(\d+) confirmed=(\d+) dropped=(\d+)"
)
_ACK = re.compile(r"Control archive ack instance=(\w+) items=(\S+)")


def export_trace(begin: int, end: int, scene: str) -> Iterator[pb.ControlRecord]:
    """只查询隔离仿真场。游标不推进或服务报告有缺口时停止。"""
    metadata = (("authorization", "Bearer " + os.environ["WIND_HUB_STORAGE_EE_TOKEN"]),)
    with grpc.insecure_channel("storage-main:51110") as channel:
        client = rpc.StorageServiceStub(channel)
        # EM 的并网点读数以 farm 为归档对象，A 只有 Commander 的设备记录。
        extra = os.getenv("AR120_TRACE_ALL") == "1"
        devices = _SCOPE if extra else (_SCOPE[1:4] if scene == "dcems" else _SCOPE[:4])
        for device in devices:
            query = pb.TraceQuery(
                farm_id="simulation",
                device_id=device,
                from_ns=begin,
                to_ns=end,
                limit=500,
                include_timing=True,
            )
            seen: set[str] = set()
            while True:
                page = client.QueryControl(query, metadata=metadata, timeout=10)
                if (
                    device == "simulation"
                    and scene == "dcems"
                    and not query.cursor
                    and not page.records
                    and len(page.gaps) == 1
                    and page.gaps[0].reason == "NO_EVIDENCE"
                ):
                    break
                if page.gaps:
                    raise ValueError(f"Storage reports gaps for {device}")
                for row in page.records:
                    instant = row.source_ns if row.HasField("source_ns") else row.received_ns
                    if (
                        row.device_id != device
                        or row.farm_id != "simulation"
                        or not begin <= instant < end
                    ):
                        raise ValueError("trace outside requested scope")
                    yield row
                if not page.next_cursor:
                    break
                if page.next_cursor in seen or not page.records:
                    raise ValueError("trace cursor did not advance")
                query.cursor = page.next_cursor
                seen.add(query.cursor)


def verify(
    logs: Iterable[str], rows: Iterable[pb.ControlRecord], *, required: frozenset[str] = frozenset()
) -> dict[str, int]:
    """生产者、逐项终态与存储主键必须一致。拒绝无数据、缺实例及重复落库。"""
    final: dict[str, int] = {}
    ack: dict[str, set[int]] = defaultdict(set)
    attempts: dict[str, set[int]] = defaultdict(set)
    timing: dict[str, str] = {}
    for line in logs:
        if "Control evidence gap" in line or "unresolved in-flight device I/O" in line:
            raise ValueError("unsafe shutdown or publisher gap")
        if match := _TIMING.search(line):
            role, key, total, confirmed, dropped = match.groups()
            if total != confirmed or int(dropped) or key in final:
                raise ValueError(f"timing gap {key}")
            final[key] = int(total)
            timing[key] = role.lower() + "_timing"
        if match := _FINAL.search(line):
            key, total, confirmed, dropped = match.groups()
            if total != confirmed or int(dropped) or key in final:
                raise ValueError(f"invalid final {key}")
            final[key] = int(total)
        if match := _ACK.search(line):
            key, items = match.groups()
            for item in items.split(","):
                seq, status = item.split(":")
                n = int(seq)
                attempts[key].add(n)
                if status in {"stored", "duplicate"}:
                    ack[key].add(n)
                elif status != "retryable":
                    raise ValueError(f"archive conflict {key}/{seq}")
    if not sum(final.values()) or attempts.keys() - final.keys():
        raise ValueError("missing final archive evidence")
    stored: dict[str, set[int]] = defaultdict(set)
    stages = set()
    for row in rows:
        stages.add(row.stage)
        key = row.instance_id
        digest = hashlib.sha256(f"{key}:{row.seq}:{row.signal_id}".encode()).hexdigest()
        if (
            key not in final
            or (key in timing and row.stage != timing[key])
            or (row.stage.endswith("_timing") and key not in timing)
            or row.farm_id != "simulation"
            or row.device_id not in _SCOPE
            or digest != row.evidence_id
            or row.seq in stored[key]
        ):
            raise ValueError(f"invalid stored identity {key}/{row.seq}")
        stored[key].add(row.seq)
    if required - stages:
        raise ValueError(f"absent producers {sorted(required-stages)}")
    for key, count in final.items():
        expected = set(range(1, count + 1))
        if key in timing:
            if stored[key] != expected:
                raise ValueError(f"unmatched timing {key}")
            continue
        if not expected == attempts[key] == ack[key] == stored[key]:
            raise ValueError(
                f"{key} expected={count} ack={len(ack[key])} stored={len(stored[key])}"
            )
    return final


def _lines(paths: list[Path]) -> Iterator[str]:
    for path in paths:
        with path.open(encoding="utf8") as stream:
            yield from stream


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    dump = commands.add_parser("export")
    dump.add_argument("scene", choices=("em", "dcems"))
    dump.add_argument("begin_ns", type=int)
    dump.add_argument("end_ns", type=int)
    check = commands.add_parser("verify")
    check.add_argument("scene", choices=("em", "dcems"))
    check.add_argument("trace", type=Path)
    check.add_argument("logs", type=Path, nargs="+")
    args = parser.parse_args()
    if args.action == "export":
        for record in export_trace(args.begin_ns, args.end_ns, args.scene):
            print(MessageToJson(record, indent=None, preserving_proto_field_name=True))
    else:
        full = os.getenv("AR120_TRACE_ALL") == "1"
        required = {
            "collector_timing",
            "sink_timing",
            "commander_timing",
            "gateway_timing",
            "generator_timing",
        }
        if args.scene == "em":
            required.add("em_timing")
        if not full and len(args.logs) != (2 if args.scene == "em" else 1):
            raise ValueError("one complete log per required producer")
        for path in args.logs:
            if not any(
                ((m := _FINAL.search(line)) and int(m[2]))
                or (full and (t := _TIMING.search(line)) and int(t[3]))
                for line in _lines([path])
            ):
                raise ValueError(f"no completed production in {path}")
        print(
            verify(
                _lines(args.logs),
                (Parse(line, pb.ControlRecord()) for line in _lines([args.trace])),
                required=frozenset(required) if full else frozenset(),
            )
        )
