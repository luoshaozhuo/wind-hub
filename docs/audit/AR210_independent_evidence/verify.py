"""在证据目录执行 python verify.py，仅读取脱敏证据。"""

import csv
import gzip
import hashlib
import json
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def check_slots(label: str, expected_bad: int) -> None:
    folder = ROOT / label
    start = int((folder / "BEGIN").read_text())
    slots: dict[str, Counter[int]] = defaultdict(Counter)
    missing: Counter[str] = Counter()
    with gzip.open(folder / "slots.gz", "rt") as stream:
        for row in stream:
            seq, device, timestamp, arrival, quality, group, phase = row.split()
            dt = datetime.fromisoformat(timestamp)
            ns = int(dt.timestamp()) * 10**9 + dt.microsecond * 1000 - start
            if 0 <= ns < 600 * 10**9:
                slots[device][ns // 100_000_000] += 1
                if set(quality) != {"g"}:
                    missing[device] += 1
    assert len(slots) == 7
    assert all(len(s) == 6000 and set(s.values()) == {1} for s in slots.values())
    print(label, "7 × 6000", dict(missing))
    assert sum(missing.values()) == expected_bad


def check_capacity(path: Path) -> None:
    baseline = json.loads(path.read_bytes())
    samples = baseline["samples"]
    assert len(samples) == 20
    a, b = samples[1], samples[-3]
    for key in ("persisted", "backlog", "buffer"):
        rate = (b[key] - a[key]) / (b["t"] - a["t"])
        assert abs(rate - baseline["steady_rates"][key]) < 1e-8
    assert baseline["produced"] == baseline["final_committed"] == 180000
    assert baseline["final"] == {
        "buffer": 0,
        "confirmed": 180000,
        "persisted": 180000,
        "points": 90000000,
        "unknown": 0,
        "conflicts": 0,
    }
    print("Storage", baseline["steady_rates"], baseline["drain_seconds"])


def main() -> None:
    check_capacity(ROOT / "baseline.json")
    for path in sorted((ROOT / "capacity").glob("*.json")):
        check_capacity(path)
    check_slots("A", 12)
    check_slots("B", 0)
    with gzip.open(ROOT / "B/chain.jsonl.gz", "rt") as stream:
        records = [json.loads(line) for line in stream]
    assert records.pop() == {"commands": 675, "issues": {}}
    assert len(records) == len({r["command"] for r in records}) == 675
    assert all(r["applied"] and r["feedback"] == "CONFIRMED" and not r["issues"] for r in records)
    for name in ("nodes", "previous95"):
        with (ROOT / (name + ".tsv")).open() as f:
            rows = list(csv.DictReader(f, delimiter="\t"))
        assert len(rows) == len({r["nodeid"] for r in rows}) == (3781 if name == "nodes" else 95)
        print(name, Counter(row["result"] for row in rows))
    manifest = ROOT / "SHA256SUMS"
    if manifest.exists():
        for line in manifest.read_text().splitlines():
            digest, name = line.split("  ", 1)
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, name


if __name__ == "__main__":
    main()
