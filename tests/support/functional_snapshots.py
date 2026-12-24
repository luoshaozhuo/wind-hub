"""固定同一源窗口，在原窗、停产和排空分别核对诊断 Kafka 及 Storage 导出。"""

import argparse
import json
import re
from collections import Counter
from hashlib import sha256
from pathlib import Path

from google.protobuf.json_format import ParseDict

from contracts import storage_service_pb2 as pb


def compare(
    kafka: Path, storage: Path, *, details: dict[str, object] | None = None
) -> dict[str, int]:
    expected: dict[str, tuple[str, str, str, str]] = {}
    positions = set()
    by_key = {}
    bounds: dict[int, list[int]] = {}
    complete = False
    with kafka.open() as stream:
        for line in stream:
            if complete:
                raise ValueError("trailing Kafka data")
            if line.startswith("END "):
                footer = line.strip().split(maxsplit=2)
                complete = int(footer[1]) == len(expected)
                if len(footer) == 3:
                    entries = re.findall(
                        r"TopicPartition\(topic='control_trace', partition=(\d+)\): (\d+)",
                        footer[2],
                    )
                    canonical = (
                        "{"
                        + ", ".join(
                            f"TopicPartition(topic='control_trace', partition={k}): {v}"
                            for k, v in entries
                        )
                        + "}"
                    )
                    if (
                        not entries
                        or canonical != footer[2]
                        or len(set(k for k, v in entries)) != len(entries)
                        or {int(k): int(v) for k, v in entries if int(v)}
                        != {k: len(v) for k, v in bounds.items()}
                        or any(min(v) != 0 for v in bounds.values())
                    ):
                        raise ValueError("invalid partition boundaries")
                if not complete:
                    raise ValueError("incomplete Kafka snapshot")
                continue
            partition, offset, _, instance, seq, stage, key, digest = line.split()
            position = int(partition), int(offset)
            if (
                position in positions
                or min(position) < 0
                or key in expected
                or not stage.endswith("_timing")
            ):
                raise ValueError("invalid or duplicate Kafka identity")
            positions.add(position)
            by_key[key] = position
            bounds.setdefault(position[0], []).append(position[1])
            expected[key] = (digest, instance, seq, stage)
    if not complete or not expected:
        raise ValueError("missing Kafka records or terminator")
    for offsets in bounds.values():
        if max(offsets) - min(offsets) + 1 != len(offsets):
            raise ValueError("incomplete source partition")
    seen = set()
    conflicts = extra = 0
    with storage.open() as stream:
        for line in stream:
            data = json.loads(line)
            if not data["stage"].endswith("_timing"):
                continue
            key = data["evidence_id"]
            if data["farm_id"] != "simulation" or key in seen:
                raise ValueError("invalid or duplicate Storage identity")
            seen.add(key)
            if key not in expected:
                extra += 1
                continue
            payload = ParseDict(data, pb.ControlRecord()).SerializeToString(deterministic=True)
            actual = (
                sha256(payload).hexdigest(),
                data["instance_id"],
                str(data["seq"]),
                data["stage"],
            )
            conflicts += actual != expected.pop(key)
    if details is not None:
        details["missing_by_stage"] = dict(Counter(row[3] for row in expected.values()))
        ranges: dict[int, list[list[int]]] = {}
        for part, index in sorted(by_key[key] for key in expected):
            spans = ranges.setdefault(part, [])
            if spans and spans[-1][1] + 1 == index:
                spans[-1][1] = index
            else:
                spans.append([index, index])
        details["partitions"] = {
            part: {
                "first": min(values),
                "last": max(values),
                "missing_inclusive": ranges.get(part, []),
                "tail": bool(part in ranges and ranges[part][-1][1] == max(values)),
            }
            for part, values in bounds.items()
        }
    return {
        "kafka": len(positions),
        "storage": len(seen),
        "missing": len(expected),
        "extra": extra,
        "conflicts": conflicts,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("window", "stop", "drain"):
        parser.add_argument(name, nargs=2, type=Path, metavar="FILE")
    args = parser.parse_args()
    failed = False
    for phase, files in vars(args).items():
        details: dict[str, object] = {}
        result = compare(*files, details=details)
        print(json.dumps({phase: result, "details": details}), flush=True)
        failed |= any(result[k] for k in ("missing", "extra", "conflicts"))
    if failed:
        raise SystemExit(2)
