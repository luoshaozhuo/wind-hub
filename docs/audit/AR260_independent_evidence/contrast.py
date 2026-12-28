"""按 AR250 原始项目名保留历次结论。本轮裁决以报告为准。"""

import csv, sys
from pathlib import Path

old, out = map(Path, sys.argv[1:])
with (out / "comparison.tsv").open("w") as f:
    w = csv.writer(f, delimiter="\t", lineterminator="\n")
    w.writerow("item AR190 AR200 AR210 AR220 AR230 AR240 AR250 AR260 evidence".split())
    for i, r in enumerate(
        csv.reader((old / "comparison.tsv").open(), delimiter="\t"), 1
    ):
        if i == 1:
            continue
        result = "PARTIAL"
        if i in [
            2,
            3,
            5,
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
            78,
            82,
            83,
            84,
            85,
            86,
            87,
            88,
            89,
            91,
        ]:
            result = "PASS"
        if i in [6, 7, 8, 30, 31, 32, 35, 38, 42, 43, 50, 54, 57, 67, 74, 75, 76]:
            result = "FAIL"
        if i in [36, 71]:
            result = "BLOCKED"
        if i in (10, 11):
            result = "OUT_OF_SCOPE"
        if i in (9, 32, 42, 43, 50, 57, 67, 79, 80, 81):
            result = "PARTIAL"
        if i in (38, 44, 54, 95):
            result = "FAIL"
        evidence = "nodes.tsv;gates.log"
        if i in (2, 3, 4):
            evidence = "versions.txt;changes.txt"
        elif 27 <= i <= 43:
            evidence = "A/summary.json;B/summary.json;cold/summary.json;faults.tsv"
        elif 44 <= i <= 67 or 92 <= i <= 96:
            evidence = "A/detail.json;B/detail.json;extra-check.log;issues26.tsv"
        elif i in (78, 91):
            evidence = "capacity/"
        w.writerow(r[:8] + [result, evidence])
