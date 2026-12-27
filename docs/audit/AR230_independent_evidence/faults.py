"""旧窗口只给出采集槽数量上下界。新窗口从事前相位独立构造。"""

import csv
import gzip
import hashlib
import json
import math
import sys
from datetime import datetime, timedelta
from pathlib import Path

root, out = map(Path, sys.argv[1:])
data = []
for name, folder in [("AR210", root / "old")] + [
    (k, Path((root / "gates" / f"{k}.paths").read_text().splitlines()[-1]))
    for k in ("tech", "formal")
]:
    for f in sorted(folder.rglob("full-chain-fault-*.json")):
        a = json.loads(f.read_text())
        b = a["source_durable_reconciliation"]
        start, end = map(datetime.fromisoformat, (a["fault_start"], a["fault_end"]))
        length = (end - start).total_seconds()
        width = timedelta(milliseconds=100)
        phase = b.get("phase_anchor")
        n = None
        if phase:
            anchor = datetime.fromisoformat(phase)
            assert anchor < start
            s = anchor + ((start - anchor) // width) * width
            if s < start:
                s += width
            n = 0
            while s < end:
                n += 1
                s += width
            assert n == b["expected_slots"]
        values = b.get("value_check", b)
        examples = values["missing_examples"]
        missing_time = sum(
            abs(v["nearest_observation"]["delta_ms"]) > 20
            for v in examples
            if v["nearest_observation"]
        )
        files = list(f.parents[2].rglob(a["generation_id"] + ".jsonl.gz"))
        dur = sent = ""
        if len(files) == 1:
            with gzip.open(files[0]) as stream_in:
                rows = [json.loads(line) for line in stream_in]
            during = [
                r
                for r in rows
                if start <= datetime.fromisoformat(r["produced_at"]) < end
            ]
            dur = len(during)
            sent = sum(not r.get("execution_only", False) for r in during)
        data.append(
            [
                name,
                a["fault"],
                a["generation_id"],
                start,
                end,
                phase,
                dur,
                sent,
                math.floor(length * 10),
                math.ceil(length * 10),
                n,
                b.get("truth_count", n),
                b["persisted_count"],
                b["matched"],
                b.get("off_grid"),
                b.get("duplicate_persisted"),
                len(examples),
                missing_time,
                hashlib.sha256(f.read_bytes()).hexdigest(),
            ]
        )
        if phase:
            dest = out / name
            dest.mkdir(exist_ok=True)
            (dest / f.name).write_text(
                json.dumps(
                    {
                        k: a[k]
                        for k in [
                            "fault",
                            "generation_id",
                            "fault_start",
                            "fault_end",
                            "final_outlets",
                            "prefix_drained",
                            "tail_prefix_drained",
                            "global_idle",
                            "buffer_rows",
                            "partition_lag",
                            "source_durable_reconciliation",
                            "approved_min_fraction",
                        ]
                    },
                    indent=2,
                )
            )
    for f in folder.rglob("nats-recovery.json"):
        a = json.loads(f.read_text())
        if name != "AR210":
            dest = out / name
            dest.mkdir(exist_ok=True)
            (dest / f.name).write_text(
                json.dumps(
                    {
                        k: a[k]
                        for k in ("generation_id", "since", "source_count", "outlets")
                    },
                    indent=2,
                )
            )
with (out / "faults.tsv").open("w") as stream:
    w = csv.writer(stream, delimiter="\t", lineterminator="\n")
    w.writerow(
        "run fault generation start end anchor DG_steps non_catchup slots_min "
        "slots_max expected denominator queried_or_in_window matched offgrid duplicates "
        "examples beyond_20ms raw_sha256".split()
    )
    w.writerows(data)
