"""独立读取 AR479 的本地探针输出。只复算原始记录，不产生生产准出结论。"""

import ast
import json
import statistics
import tarfile
from pathlib import Path

with tarfile.open(Path(__file__).with_name("evidence.tar.gz")) as archive:

    def lines(name: str) -> list[str]:
        stream = archive.extractfile(name)
        assert stream is not None
        return stream.read().decode().splitlines()

    for name, count in (
        ("k0", 90000),
        ("k1", 90000),
        ("slow0", 18000),
        ("slow1", 18000),
        ("live", 126000),
        ("live_final", 126000),
    ):
        records = lines(name)
        cycles = [row.split() for row in records if row.startswith("cycle ")]
        assert len(cycles) == 2 and cycles[1][-3] == "0"
        assert f"physical [({count},)]" in records
        stops = [
            round(float(row.split()[-1]) * 1000, 3) for row in records if row.startswith("closed ")
        ]
        assert len(stops) == 2
        print(
            name,
            count,
            "cycle_seconds",
            [round(float(r[-1]), 4) for r in cycles],
            "close_ms",
            stops,
        )
        if name.startswith("live"):
            end = next(float(r.split()[-1]) for r in records if r.startswith("source_end "))
            last = [r for r in records if r.startswith("progress ")][-1].split()
            assert last[-1] == "0"
            print(name, "drain_observed_s", round(float(last[-2]) - end, 4))

    baseline = [json.loads(r) for r in lines("gw0") if r.startswith("{")]
    assert len(baseline) == 2
    for name in ("gw0", "gw1", "gw2"):
        assert [json.loads(r) for r in lines(name) if r.startswith("{")] == baseline
        for row in lines(name):
            if row.startswith(("60 ", "300 ")):
                window, samples, data = row.split(maxsplit=2)
                times = ast.literal_eval(data)
                print(
                    name,
                    window,
                    samples,
                    "median_ms",
                    round(statistics.median(times), 3),
                    "max_ms",
                    max(times),
                )
    for name in ("fl", "fl1"):
        count = sum(r.startswith("source_points_per_second") for r in lines(name))
        failures = sum(r.startswith("fail ") for r in lines(name))
        print(name, "300 devices", count, "failed", failures)
        assert count == 10 and failures == 0

    for name in ("normal2", "held2", "redis_final", "paused_final"):
        for hz in ("5", "10"):
            rows = [r.split() for r in lines(name) if r.startswith(hz + " ")]
            reads = [int(r[5]) for r in rows if r[1] == "read"]
            assert (
                len(reads)
                == {"normal2": 75, "held2": 45, "redis_final": 150, "paused_final": 45}[name]
            )
            worst = max(int(r[-1]) for r in rows if r[1] == "segment")
            print(
                name,
                hz,
                "reads",
                len(reads) * 760,
                "nil",
                sum(reads),
                "sample_ack_max_ms",
                round(worst / 1e6, 3),
            )
