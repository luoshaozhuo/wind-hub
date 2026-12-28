"""以同批次现场采集记录重新核验命令回读，不把协议成功或合成目标当成回读。"""

import ast, csv, json, gzip, sys, re
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

d, out = map(Path, sys.argv[1:])


def ns(t):
    a = datetime.fromisoformat(t)
    return int(a.timestamp()) * 10**9 + a.microsecond * 1000


def read(name):
    with gzip.open(out / (name + ".tsv.gz"), "rt") as f:
        yield from csv.reader(f, delimiter="\t")


events = defaultdict(dict)
for line in (d / "all.log").open():
    if line[0].isdigit():
        a = json.loads(ast.literal_eval(line.split(" ", 2)[2]))
        events[a["command_id"]][a["event_type"]] = a
targets = {
    "sim_active_power_setpoint__wtg_sim": "active",
    "sim_reactive_power_setpoint__wtg_sim": "reactive",
    "wtg_inertia_target": "inertia_target",
    "wtg_inertia_mode": "inertia_mode",
    "wtg_reactive_blocked": "reactive_blocked",
}
samples = {}
for seq, batch, dev, point, t, val, q in read("inputs"):
    if point.startswith("readback_"):
        samples[dev, point, int(t)] = (batch, val, q)
window = set(samples)
for line in (d / "grab").open():
    if line.startswith("I ") and "readback_" in line:
        _, seq, dev, v = line.split(" ", 3)
        obj = json.loads(v)
        ts = ns(obj["sample_time"])
        if int((d / "END").read_text()) <= ts < int((d / "END").read_text()) + 10**9:
            samples[dev, obj["point_id"], ts] = (
                obj["sample_id"].split(".")[0],
                obj["value"],
                obj["quality"],
            )
count = Counter()
refs = Counter()
with gzip.open(out / "feedback.tsv.gz", "wt") as stream:
    w = csv.writer(stream, delimiter="\t", lineterminator="\n")
    for row in read("commands"):
        k, dev, req, pt, target = row[:5]
        e = events[k]
        a = e["ACCEPTED"]
        refs[a["config_reference"]] += 1
        sent = json.loads(e.get("COMPLETED", {}).get("detail_json") or "{}").get(
            "dispatched_at"
        )
        b = e.get("FEEDBACK", {})
        at = b.get("feedback_at")
        state = b.get("feedback_state", "NONE")
        source = "readback_" + targets.get(pt, "unmapped")
        batch, val, q = samples.get((dev, source, ns(at) if at else 0), ("", "", ""))
        completed = e.get("COMPLETED", {}).get("occurred_at")
        match = bool(
            sent
            and at
            and completed
            and ns(completed) <= ns(at)
            and row[6] == "SUCCEEDED"
            and ns(sent) < ns(at) <= ns(sent) + 10**9
            and q == "good"
            and float(val) == b["feedback_value"]
            and abs(float(val) - float(target)) <= float(b.get("tolerance") or 0)
        )
        count[state] += 1
        if match and (dev, source, ns(at)) not in window:
            count["after_window"] += 1
        if state == "CONFIRMED":
            count["independent_match" if match else "unproven"] += 1
        w.writerow(
            [
                k,
                req,
                dev,
                pt,
                target,
                source,
                sent,
                at,
                state,
                b.get("feedback_reason"),
                batch,
                val,
                q,
                int(match),
                completed,
            ]
        )
archive = {}
for f in (d / "log").iterdir():
    ack = Counter()
    statuses = Counter()
    sizes = []
    for line in f.open(errors="replace"):
        if "Control archive ack instance=" in line:
            items = line.split("items=")[-1].strip().split(",")
            sizes.append(len(items))
            for pair in items:
                i, status = pair.split(":")
                ack[int(i)] += 1
                statuses[status] += 1
        if "Control archive final instance=" in line:
            r = {
                k: int(v)
                for k, v in re.findall(r"(produced|confirmed|dropped)=(\d+)", line)
            }
            archive[f.name] = {
                **r,
                "status": statuses,
                "max_batch": max(sizes, default=0),
                "duplicate": sum(ack.values()) - len(ack),
                "missing": len(set(range(1, r["produced"] + 1)) - ack.keys()),
            }
generation = (d.parent / (d.name + ".new")).read_text().split('"')[1]
begin = int((d / "BEGIN").read_text())
gs = {g for g, i, t, slot, *_ in read("steps") if 0 <= int(slot) < 6000}
result = dict(
    generation=generation,
    window_generations=sorted(gs),
    feedback=count,
    revisions=refs,
    archive=archive,
)
(out / "independent.json").write_text(json.dumps(result, indent=2))
assert gs == {generation}
ids = {
    re.search(
        r"Control archive final instance=(\w+)", (d / "log" / role).read_text()
    ).group(1): role
    for role in archive
}
for name in ["restart.k", "restart.t", "rpc.jsonl"]:
    seen = defaultdict(Counter)
    for line in (d / name).open():
        if name.endswith(".k"):
            i, j = line.split()[3:5]
        else:
            rec = json.loads(line)
            i, j = rec["instance_id"], rec["seq"]
        if i in ids:
            seen[i][int(j)] += 1
    for i, role in ids.items():
        c = seen[i]
        r = archive[role]
        keys = set(range(1, r["produced"] + 1))
        r[name] = dict(
            instance=i,
            unique=len(c),
            missing=len(keys - c.keys()),
            extra=len(c.keys() - keys),
            duplicates=sum(c.values()) - len(c),
        )
(out / "independent.json").write_text(json.dumps(result, indent=2))
