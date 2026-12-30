"""受限原件投影为 128 位事件身份及状态，离线重算停机差集。"""

import ast
import collections
import gzip
import hashlib
import json
import sqlite3
import struct
import sys
from pathlib import Path

p = Path(__file__).parent / "longb"
row = struct.Struct("16sBB")
kinds = ["ACCEPTED", "EXECUTING", "COMPLETED"]


def write(f, data, marked):
    event = json.loads(data)
    key = hashlib.sha256(event["event_id"].encode()).digest()[:16]
    f.write(
        row.pack(
            key, kinds.index(event["event_type"]) if event["event_type"] in kinds else 255, marked
        )
    )


if len(sys.argv) > 1:
    d = Path(sys.argv[1])
    with (
        gzip.open(p / "stream_ids.gz", "xb", compresslevel=1) as f,
        open(d / "audit-stream") as src,
    ):
        for i, line in enumerate(src, 1):
            n, subject, b = line.split(" ", 2)
            assert int(n) == i and subject == "windhub.commander.audit"
            write(f, ast.literal_eval(b), False)
    db = sqlite3.connect((d / "cmd/events.db").resolve().as_uri() + "?mode=ro", uri=True)
    with gzip.open(p / "db_ids.gz", "xb", compresslevel=1) as f:
        for data, ts in db.execute(
            "select payload,published_ms from command_events order by rowid"
        ):
            write(f, data, bool(ts))


def rows(name):
    return row.iter_unpack(gzip.decompress((p / name).read_bytes()))


stream = {}
for key, k, _ in rows("stream_ids.gz"):
    assert key not in stream
    stream[key] = k
print("unique", len(stream))
seen = set()
counts = collections.Counter()
for key, k, flag in rows("db_ids.gz"):
    assert key not in seen
    seen.add(key)
    assert (key in stream) == bool(flag)
    if flag:
        assert stream.pop(key) == k
    counts[kinds[k], flag] += 1
print("retained", len(seen), "stream_only", len(stream), "union", len(seen) + len(stream))
print(sorted(counts.items()))
