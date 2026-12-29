"""对照原始故障取证文本。不写恢复台账，不生成审批或重投决定。"""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


def _validate_source(row: dict[str, Any]) -> None:
    if not isinstance(row, dict) or any(
        not isinstance(row.get(field), str) or not row[field].strip()
        for field in (
            "delivery",
            "durable",
            "stream",
            "config_hash",
            "sink",
            "topic",
            "cluster_id",
            "topic_id",
            "batch_id",
            "record_id",
            "sha256",
        )
    ):
        raise ValueError("invalid reliable record")
    # 源流和 Durable 均须有创建代次，旧窗口缺失的身份不可推断。
    epoch = row.get("source_epoch")
    parts = epoch.split("/") if isinstance(epoch, str) else []
    if len(parts) != 2 or any(part.strip() in {"", "None"} for part in parts):
        raise ValueError("invalid reliable source epoch")
    if len(row["sha256"]) != 64 or any(c not in "0123456789abcdef" for c in row["sha256"]):
        raise ValueError("invalid reliable record digest")


def review(run: Path, source: Path, broker: Path) -> dict[str, Any]:
    counts = []
    pending = []
    with run.open() as lines:
        for line in lines:
            if line.startswith("PENDING "):
                counts.append(int(line.split()[-1]))
            elif line.startswith("RECORD "):
                pending.append(json.loads(line[7:]))
    if not pending or counts != [len(pending)]:
        raise ValueError("missing or ambiguous pending window")
    batches: dict[str, tuple[int, str, str]] = {}
    with source.open() as lines:
        start, _, first, last = next(lines).split()
        for line in lines:
            if line.startswith("END "):
                break
            seq, batch, device, stamp, _ = line.split()
            if int(seq) != int(first) + len(batches) or batch in batches:
                raise ValueError("ambiguous source")
            batches[batch] = (int(seq), device, stamp)
        else:
            raise ValueError("incomplete source")
        if start != "START" or len(batches) != int(last) - int(first) + 1 or next(lines, None):
            raise ValueError("invalid source bounds")
    positions = set()
    observed = set()
    locations = defaultdict(list)
    with broker.open() as lines:
        header = next(lines)
        if not header.startswith("EPOCH "):
            raise ValueError("missing generation")
        epochs = json.loads(header[6:])
        start, _, total = next(lines).split()
        for line in lines:
            if line.startswith("END "):
                break
            kind, topic, part, offset, digest, batch, record, _, device, stamp = line.split()
            pos = (topic, int(part), int(offset))
            if kind != "K" or pos in positions or min(pos[1:]) < 0 or topic not in epochs:
                raise ValueError("invalid broker position")
            positions.add(pos)
            locations[topic, record].append((batch, digest, device, stamp, pos))
            observed.add(batch)
        else:
            raise ValueError("incomplete broker snapshot")
        if start != "START" or len(positions) != int(total) or next(lines, None):
            raise ValueError("invalid broker bounds")
    results = []
    seen = set()
    for row in pending:
        _validate_source(row)
        topic = row["topic"]
        key = topic, row["record_id"]
        if key in seen or epochs.get(topic) != [row["cluster_id"], row["topic_id"]]:
            raise ValueError("duplicate identity or generation mismatch")
        seen.add(key)
        sequence, device, stamp = batches[row["batch_id"]]
        if type(row.get("sequence")) is not int or sequence != row["sequence"]:
            raise ValueError("source sequence mismatch")
        hits = locations[key]
        unique = len(hits) == 1 and hits[0][:4] == (row["batch_id"], row["sha256"], device, stamp)
        results.append(
            {
                "sequence": sequence,
                "delivery": row["delivery"],
                "record_id": row["record_id"],
                "topic": topic,
                "observations": len(hits),
                "position": hits[0][-1] if unique else None,
                "state": "unique" if unique else "unresolved",
            }
        )
    return {
        "records": results,
        "states": dict(Counter(r["state"] for r in results)),
        "source_without_observed_target": len(batches.keys() - observed),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    root = parser.parse_args().directory
    report = review(root / "run.log", root / "sources", root / "after")
    print(json.dumps(report))
    if report["states"].get("unresolved") or report["source_without_observed_target"]:
        raise SystemExit(2)
