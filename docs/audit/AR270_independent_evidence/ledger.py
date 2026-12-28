"""按节点完整名称去重，区分失败尝试、最后结果、旧版结果及未选原因。"""

import csv, sys, re, collections
from pathlib import Path

root, previous = map(Path, sys.argv[1:])
out = root / "public"
old = {
    r["nodeid"]: r["result"]
    for r in csv.DictReader((previous / "nodes.tsv").open(), delimiter="\t")
}
nodes = {
    s
    for s in (root / "inventory.log").read_text().splitlines()
    if s.startswith("tests/") and "::" in s
}
plan = set()
for p in out.glob("*.allow"):
    plan.update(p.read_text().splitlines())
nodes.update(plan)
events = collections.defaultdict(list)
for path in sorted(
    [
        *root.glob("test-*.log"),
        root / "fixred.log",
        root / "fixgreen.log",
        root / "fixfinal.log",
        root / "red.log",
        root / "green.log",
        root / "regression.log",
    ],
    key=lambda x: x.stat().st_mtime_ns,
):
    stage = path.stem
    sha = (
        "58ccf87a67df"
        if stage in ("fixfinal", "test-late")
        else "draft"
        if stage in ("fixred", "fixgreen")
        else "b90a23249799"
        if stage == "regression"
        else "draft"
        if stage in ("red", "green")
        else "26431ab5d8ba"
    )
    for l in path.read_text().splitlines():
        m = re.match(r"^(tests/.+?) (PASSED|FAILED|SKIPPED|ERROR)(?:\s+\[|$)", l)
        if m:
            n, r = m.groups()
            events[n].append((sha, stage, "PASS" if r == "PASSED" else "FAIL"))
for ledger in sorted((root / "gates").glob("targeted*.ledger"), key=lambda p: p.stat().st_mtime_ns):
    err = ledger.with_suffix(".errors")
    text = err.read_text() if err.exists() else ""
    for l in ledger.read_text().splitlines():
        stamp, n, phase, verdict = l.split("\t")
        detail = text.split(n, 1)[1].split("tests/", 1)[0] if n in text else ""
        if "BLOCKED:" in next(
            (
                line
                for line in (root / (ledger.stem + ".log")).read_text().splitlines()
                if line.startswith(("ERROR " + n + " -", "FAILED " + n + " -"))
            ),
            "",
        ):
            detail = "BLOCKED"
        result = "PASS" if verdict == "passed" else "BLOCKED" if "BLOCKED" in detail else "FAIL"
        events[n].append(
            (
                "58ccf87a67df"
                if ledger.stem
                in ("targeted5", "targeted6", "targeted7", "targeted8", "targeted9", "targeted10")
                else "b90a23249799",
                ledger.stem,
                result,
            )
        )
assert set(events) <= plan, set(events) - plan


def alias(n):
    return n.replace(
        "test_manual_and_cli_each_deploy_full_stack_and_prove_three_exits",
        "test_each_mode_deploys_full_stack_and_prove_three_exits",
    )


prior = {alias(n): r for n, r in old.items()}
counts = collections.Counter()
with (out / "nodes.tsv").open("w") as f, (out / "prior24.tsv").open("w") as g:
    writers = [csv.writer(p, delimiter="\t", lineterminator="\n") for p in (f, g)]
    for w in writers:
        w.writerow(["node", "AR260", "worst", "latest", "attempts", "history"])
    for n in sorted(nodes | prior.keys()):
        es = events.get(n, [])
        vs = [e[-1] for e in es]
        flag = (
            "OUT_OF_SCOPE"
            if re.search(
                "test_capacity[.]py|test_soak[.]py|wide_probe|benchmark|throughput|stress_test", n
            )
            else "NOT_RUN"
        )
        last = vs[-1] if es else flag
        worst = "FAIL" if "FAIL" in vs else "BLOCKED" if "BLOCKED" in vs else last
        row = [
            n,
            prior.get(n, "NEW"),
            worst,
            last,
            len(es),
            ",".join(":".join(e) for e in es) or "-",
        ]
        writers[0].writerow(row)
        if prior.get(n) in ("FAIL", "BLOCKED"):
            writers[1].writerow(row)
        counts[last] += 1
print(
    counts,
    "unique",
    len(events),
    "attempts",
    sum(map(len, events.values())),
    "unexecuted",
    len(plan - events.keys()),
)
