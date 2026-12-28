"""仅读本轮受限材料，按原始身份和采集窗口核对。"""

import ast
import bisect
import collections
import csv
import datetime
import gzip
import json
import sys
from pathlib import Path

C = collections.Counter
d = Path(sys.argv[1])
out = Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
start = int((d / "BEGIN").read_text())
end = start + 600_000_000_000


def ns(t):
    a = datetime.datetime.fromisoformat(t)
    return int(a.timestamp()) * 10**9 + a.microsecond * 1000


def dump(name, rows):
    with gzip.open(out / (name + ".tsv.gz"), "wt") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerows(rows)


def stamp(x):
    return (x - start) // 100000000


P = {}
K = {}
hist = {}
batches = {}
answers = collections.defaultdict(list)
dup = C()
stats = {}


def lines(path):
    with open(path) as stream:
        yield from stream


for line in lines(d / "grab"):
    t = line.split()
    if t[0] == "J":
        batches[t[1]] = t[2]
    elif t[0] == "P" and start <= ns(t[3]) < end:
        k = batches[t[1]]
        if k in P:
            dup["source"] += 1
        P[k] = [t[2], stamp(ns(t[3])), t[3], t[4], t[6], t[7], t[8]]
    elif t[0] == "V" and ("sim_demand_feedback" in line or "sim_q_feedback" in line):
        a = json.loads(line.split(" ", 3)[3])
        if a["quality"] == "good":
            answers[t[2], a["point_id"]].append((ns(a["sample_time"]), a["value"]))
    elif t[0] == "K" and start <= ns(t[8]) < end:
        _, topic, part, offset, digest, dev, level, batch, at, _, rid = t
        k = (dev, topic, level, batch)
        if k in K:
            dup["kafka"] += 1
        K[k] = (rid, digest, part, offset, at)
        if topic == "windhub-history":
            hist[rid] = (digest, topic, part, offset)
stats["elapsed_ns"] = int((d / "END").read_text()) - start
stats["start_ns"] = start
stats["duplicates"] = dup
stats["collector"] = len(P)
stats["non_good"] = sum(set(v[4]) != {"g"} for v in P.values())
stats["slots"] = {
    dev: len({v[1] for v in P.values() if v[0] == dev})
    for dev in sorted({v[0] for v in P.values()})
}
stats["outlets"] = C(t + "_" + level for dev, t, level, b in K)
stats["missing"] = {}
for topic, level in [
    ("windhub-history", "business"),
    ("windhub-history", "protocol"),
    ("windhub-evaluation", "business"),
]:
    want = {
        (v[0], topic, level, b)
        for b, v in P.items()
        if topic == "windhub-history" or v[0].startswith("WTG")
    }
    have = {k for k in K if k[1:3] == (topic, level)}
    stats["missing"][topic + level] = [len(want - have), len(have - want)]
dump("slots", ([k, *v] for k, v in P.items()))
dump("kafka", ([*k, *v] for k, v in K.items()))
td = C(
    (dev, level, ns(v[4]) // 1000)
    for (dev, t, level, b), v in K.items()
    if t == "windhub-history"
)
for phase in ["window", "stop", "drain", "restart"]:
    meta = {}
    rows = C()
    for line in lines(d / (phase + ".history")):
        kind, *t = line.split()
        if kind == "metadata":
            meta[t[0]] = tuple(t[1:])
        if kind == "td" and start <= int(t[2]) * 1000 < end:
            rows[t[0], t[1], int(t[2])] += 1
    stats[phase] = {
        "absent": len(hist.keys() - meta.keys()),
        "conflict": sum(hist[k] != meta[k] for k in hist.keys() & meta.keys()),
        "td_missing": sum((td - rows).values()),
        "td_extra": sum((rows - td).values()),
    }
actions = {}
events = collections.defaultdict(list)
for line in lines(d / "all.log"):
    if line.startswith("ACTUAL "):
        _, k, device, state, step, gen = line.split()
        actions[k] = device, state, int(step), gen
    elif line.split()[0].isdigit():
        row = json.loads(ast.literal_eval(line.split(" ", 2)[2]))
        events[row["command_id"]].append(row)
marks = {}
trace = C()
modes = C()
selection = []
for line in lines(d / "restart.t"):
    r = json.loads(line)
    s = r["stage"]
    key = r.get("command_id")
    if key:
        trace[key, s] += 1
    if s == "generator_timing":
        val = json.loads(r["value"]["value_text"])
        if "G04" in val:
            marks[key] = val
    if (
        s == "em_timing"
        and r["signal_id"] == "target"
        and start <= int(r["source_ns"]) < end
    ):
        val = json.loads(r["value"]["value_text"])
        modes[val.get("mode")] += 1
        selection.append(
            [
                r["source_ns"],
                val.get("mode"),
                val.get("channel"),
                val.get("target"),
                val.get("output"),
            ]
        )
dump("modes", selection)
stats["modes"] = modes
counts = C()
cmd = []
bounds = {}
per = C()
for k, (device, state, step, gen) in sorted(
    actions.items(),
    key=lambda kv: int(marks.get(kv[0], {}).get("G04", 0)),
    reverse=True,
):
    a = next(r for r in events[k] if r["event_type"] == "ACCEPTED")
    if not start <= ns(a["occurred_at"]) < end:
        continue
    channel = "sim_q_feedback" if "reactive" in a["point_id"] else "sim_demand_feedback"
    target = float(a["requested_value"])
    p = (device, channel)
    per[device + "_" + channel] += 1
    terminal = next((r for r in events[k] if r["event_type"] == "COMPLETED"), {})
    fb = next((r for r in events[k] if r["event_type"] == "FEEDBACK"), {})
    counts["DG_" + state] += 1
    counts["terminal_" + terminal.get("state", "missing_terminal")] += 1
    counts[fb.get("feedback_state", "no_feedback")] += 1
    if terminal.get("error_code"):
        counts["error_" + terminal["error_code"]] += 1
    v = marks.get(k, {})
    at = int(v.get("G04", 0))
    limit = bounds.get(p, end)
    expiry = json.loads(a["detail_json"]).get("expires_at")
    seen = []
    if at and state == "APPLIED":
        counts["step_identity"] += int(v["step"]) == step and v["generation_id"] == gen
        counts["late"] += bool(expiry and at >= ns(expiry))
        bounds[p] = at
        samples = answers[p]
        i = bisect.bisect_left(samples, (at,))
        j = bisect.bisect_left(samples, (limit,))
        seen = samples[i:j]
        counts["observed"] += bool(seen)
        counts["exact"] += any(x == target for t, x in seen)
    counts["archive_pair"] += trace[k, "dispatch"] == trace[k, "feedback"] == 1
    cmd.append(
        [
            k,
            device,
            a["request_id"],
            a["point_id"],
            target,
            expiry,
            terminal.get("state"),
            terminal.get("error_code"),
            state,
            step,
            gen,
            at,
            fb.get("feedback_state"),
            len(seen),
            seen[0][1] if seen else "",
            trace[k, "dispatch"],
            trace[k, "feedback"],
        ]
    )
stats["commands"] = len(cmd)
stats["counts"] = counts
stats["per_device"] = per
dump("commands", cmd)
stats["ee"] = {}
for window in [1, 170, 310, 420]:
    for f in sorted(d.glob(str(window) + "-*.log")):
        data = [json.loads(line) for line in lines(f)]
        stats["ee"][f.stem] = [
            sum(len(x.get("items", [])) for x in data),
            [x.get("reason", "") for x in data if x.get("state") == "FAILED"],
        ]
(out / "summary.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2))
