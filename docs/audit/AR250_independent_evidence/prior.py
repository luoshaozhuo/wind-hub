"""只读联结 AR230 DG 终态与 Commander 原始事件，重算旧窗，不重投。"""

import ast, csv, json, sys, gzip
from pathlib import Path
from collections import defaultdict

root, old, out = map(Path, sys.argv[1:])
with (out / "prior-expired.tsv").open("w") as stream:
    w = csv.writer(stream, delimiter="\t", lineterminator="\n")
    w.writerow(
        "scene command request device target generation step terminal DG sent completed sample value old eligible".split()
    )
    for s in "AB":
        events = defaultdict(dict)
        actual = {}
        for line in (root / "main" / s / "all.log").open():
            if line.startswith("ACTUAL "):
                _, k, d, state, i, g = line.split()
                actual[k] = d, state, i, g
            elif line[0].isdigit():
                a = json.loads(ast.literal_eval(line.split(" ", 2)[2]))
                events[a["command_id"]][a["event_type"]] = a
        with gzip.open(old / s / "commands.tsv.gz", "rt") as f:
            for r in csv.reader(f, delimiter="\t", lineterminator="\n"):
                k, d, req, p, v, _, state, _, dg, i, g = r[:11]
                if dg != "EXPIRED":
                    continue
                assert actual[k] == (d, dg, i, g)
                e = events[k]
                c = e["COMPLETED"]
                b = e.get("FEEDBACK", {})
                assert c["state"] == state
                w.writerow(
                    [
                        s,
                        k,
                        req,
                        d,
                        v,
                        g,
                        i,
                        state,
                        dg,
                        json.loads(c["detail_json"])["dispatched_at"],
                        c["occurred_at"],
                        b.get("feedback_at"),
                        b.get("feedback_value"),
                        b.get("feedback_state"),
                        state == "SUCCEEDED",
                    ]
                )
