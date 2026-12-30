import struct

"""先按设备、点名和受理至终态窗口唯一匹配设备事件，再独立读取安装与反馈。"""
import ast, csv, json, sys, sqlite3
from datetime import datetime
from pathlib import Path
from collections import defaultdict, Counter

d = Path(sys.argv[1])
o = Path(__file__).parent / d.name
db = sqlite3.connect((d / ("dcems" if d.name in ("stationa","stepa","stablea","rampa") else "em") / "configuration.sqlite3").resolve().as_uri() + "?mode=ro", uri=True)
devices = dict(db.execute("select id,device_id from task_gateway"))


def ns(t):
    return round(datetime.fromisoformat(t).timestamp() * 1e9)


events = defaultdict(list)
for line in (d / "events").open():
    t, src, point, key = line.split()
    events[devices.get(src, src), point].append((ns(t), key))
cmds = defaultdict(dict)
applied = {}
for line in (d / "journal.log").open():
    if line.startswith("ACTUAL "):
        _, k, src, s, i, g = line.split()
        applied[k] = (s, i, g)
    elif line[0].isdigit():
        e = json.loads(ast.literal_eval(line.split(" ", 2)[2]))
        cmds[e["command_id"]][e["event_type"]] = e
fb = defaultdict(list)
for line in ():
    if line.startswith("V ") and ("sim_demand_feedback" in line or "sim_q_feedback" in line):
        _, seq, dev, p = line.split(" ", 3)
        v = json.loads(p)
        if v["quality"] == "good":
            fb[dev, v["point_id"]].append((ns(v["sample_time"]), v["value"], seq))
a, b = [int((d / k).read_text()) for k in ["BEGIN", "END"]]
from bisect import bisect_left,bisect_right
for group in events.values():group.sort()
ix={k:[x[0] for x in v] for k,v in events.items()}
wire={x[0]:(int(x[-2]),int(x[-1])) for x in csv.reader(open(o/"paired.tsv"),delimiter="\t")}
seen = set()
stats = Counter()
with (o / "commands.tsv").open("w") as f, (o / "match.tsv").open("w") as out:
    for cid, pair in cmds.items():
        e = pair["ACCEPTED"]
        z = pair.get("COMPLETED", {})
        t, u = ns(e["occurred_at"]), ns(z.get("occurred_at", e["occurred_at"]))
        phase = "main" if a <= t < b else "warmup" if t < a else "end"
        dev, point, value = e["device_id"], e["point_id"], e["requested_value"]
        times=ix.get((dev,point),[])
        hits=events[dev,point][bisect_left(times,t):bisect_right(times,u)] if z.get('outcome')!='NOT_SENT' else []
        if len(hits)!=1 and cid in wire:
            low,high=wire[cid]
            hits=[x for x in hits if low<=x[0]<=high]
        key = hits[0][1] if len(hits) == 1 else "-"
        if key != "-":
            assert key not in seen
            seen.add(key)
        state, i, g = applied.get(key, ("UNPROVEN", "0", "-"))
        row = [
            phase,
            e["request_id"],
            cid,
            dev,
            point,
            value,
            e["occurred_at"],
            z.get("occurred_at", ""),
            z.get("state", "OPEN"),
            z.get("outcome", "-"),
            state,
            i,
            g,
        ]
        print(*row, sep="\t", file=f)
        feedback = "sim_q_feedback" if "reactive" in point else "sim_demand_feedback"
        if point.startswith("wtg_inertia"):feedback="unobserved"
        later = [(s, v, n) for s, v, n in fb[dev, feedback] if u < s <= u + 2_000_000_000]
        same = next(
            (
                (s, v, n)
                for s, v, n in later
                if struct.pack(">f", v) == struct.pack(">f", float(value))
            ),
            ("-", None, "-"),
        )
        print(
            cid,
            len(hits),
            key,
            hits[0][0] if len(hits) == 1 else "-",
            json.loads(e["detail_json"]).get("expires_at"),
            *same,
            sep="\t",
            file=out,
        )
        stats[phase, row[8], state, same[0] != "-"] += 1
print(stats, "events", sum(map(len, events.values())), "joined", len(seen))
