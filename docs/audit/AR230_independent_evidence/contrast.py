"""按台账原始项目名叠加本轮裁决和证据位置。"""

import csv, sys
from pathlib import Path

old, out = map(Path, sys.argv[1:])
with (out / "comparison.tsv").open("w") as f:
    w = csv.writer(f, delimiter="\t")
    w.writerow("item AR190 AR200 AR210 AR220 AR230 evidence".split())
    for i, r in enumerate(
        csv.DictReader((old / "comparison.tsv").open(), delimiter="\t"), 2
    ):
        verdict = "PARTIAL"
        if i in [
            2,
            3,
            5,
            6,
            8,
            9,
            12,
            13,
            14,
            16,
            17,
            18,
            19,
            20,
            21,
            22,
            23,
            24,
            25,
            26,
            27,
            28,
            29,
            37,
            39,
            40,
            41,
            49,
            77,
            78,
            82,
            83,
            84,
            85,
            86,
            87,
            88,
            89,
            90,
            91,
        ]:
            verdict = "PASS"
        if i in [7, 32, 35, 42, 43, 54, 57, 64, 67, 94]:
            verdict = "FAIL"
        if i in [36, 71, 72, 74, 75, 76]:
            verdict = "BLOCKED"
        if i in [10, 11, 58, 61, 62, 63, 66]:
            verdict = "NOT_APPLICABLE"
        evidence = "nodes.tsv"
        if i <= 4:
            evidence = "versions.txt,changes.txt"
        elif i <= 9:
            evidence = "gates.log,modules.tsv"
        elif i in [27, 28, 37, 38, 39, 40, 41, 42, 43]:
            evidence = "A/summary.json,B/summary.json,B/archive.log,A/independent.json,B/independent.json"
        elif 30 <= i <= 36:
            evidence = "faults.tsv,inside/summary.json,cold/summary.json"
        elif 44 <= i <= 48:
            evidence = "nodes.tsv,cuts.log"
        elif i in [64, 65, 94]:
            evidence = "pfr/trial.json,inr/trial.json,inside/trial.json"
        elif 49 <= i <= 68 or 92 <= i <= 96:
            evidence = (
                "A/witness.json,B/witness.json,A/detail.json,B/detail.json,nodes.tsv"
            )
        elif 69 <= i <= 76 or i == 97:
            evidence = "modules.tsv,previous95.tsv"
        elif i in (77, 78, 91):
            evidence = "capacity/"
        w.writerow(
            [r[k] for k in "item AR190 AR200 AR210 AR220".split()] + [verdict, evidence]
        )
