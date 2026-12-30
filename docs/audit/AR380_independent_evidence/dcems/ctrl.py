"""Retain distinct TCP writes, including duplicate Modbus transaction IDs."""

import os, struct, json
from pathlib import Path

q = Path(os.environ["D"]) / "ctrl"
out = Path(__file__).parent / "ctrl"
a, r, b = [int((q / k).read_text()) for k in ["BEGIN", "resuming", "resumed"]]
states = []
for name in ["before", "after", "final"]:
    v = [json.loads(x) for x in open(q / name)]
    states.append({x["event_id"]: x for x in v})
anchor = next(iter(states[0]))
for tag, s in zip(["after", "final"], states[1:]):
    print(tag, "retained", anchor in s, "new", len(s.keys() - states[0].keys()))
for k, x in states[-1].items():
    if k not in states[0] and x["source"] == "gateway:gw-g1-wtg":
        print(x["timestamp"], x["message"])
with (out / "writes.tsv").open("w") as f:
    for l in open(q / "gateway-g1.cap"):
        if l.startswith("ready"):
            continue
        t, ip, src, dst, seq, payload = l.split()
        if dst != "15021" or payload[14:20] != "10a255":
            continue
        phase = "pause" if a <= int(t) < r else "after" if int(t) >= b else "edge"
        print(
            t,
            phase,
            src,
            seq,
            payload[:4],
            struct.unpack(">f", bytes.fromhex(payload[26:]))[0],
            sep="\t",
            file=f,
        )
for row in open(q / "net"):
    if row.startswith("ready"):
        continue
    t, ip, src, dst, flags, size = row.split()
    if "15021" in (src, dst) and int(flags) & 7:
        print(t, src, dst, flags)
