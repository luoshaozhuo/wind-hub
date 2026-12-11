"""FIND-O evidence probe: sink delivery counters + TDengine physical readback (read-only)."""
from __future__ import annotations

import base64
import json
import os
import sys
import urllib.request

sys.path.insert(0, "/home/luosh/wind-hub/src")
sys.path.insert(0, "/home/luosh/wind-hub")

import grpc  # noqa: E402
from contracts import common_pb2 as common  # noqa: E402
from contracts import common_pb2_grpc as common_rpc  # noqa: E402

REST = "http://127.0.0.1:16041/rest/sql"
BASIC = base64.b64encode(b"root:taosdata").decode()


def tdsql(sql: str):
    req = urllib.request.Request(
        REST, data=sql.encode(), method="POST",
        headers={"Authorization": f"Basic {BASIC}", "Content-Type": "text/plain"},
    )
    with urllib.request.urlopen(req, timeout=20) as r:
        payload = json.loads(r.read())
    assert payload.get("status") == "succ" or payload.get("code") == 0, payload
    return payload.get("data") or []


def main() -> None:
    out: dict[str, object] = {}
    # 1) sink delivery counters (GetMetrics, read-only)
    md = (("authorization", f"Bearer {os.environ['WIND_HUB_INT_SINK_TOKEN']}"),)
    with grpc.insecure_channel("127.0.0.1:50053") as ch:
        reply = common_rpc.CommonServiceStub(ch).GetMetrics(common.GetMetricsRequest(), metadata=md, timeout=15)
    delivery = {m.name: m.value for m in reply.metrics if m.name.startswith("delivery.")}
    out["sink_delivery_metrics"] = delivery
    for name, value in sorted(delivery.items()):
        print(f"SINK {name}={value}")

    # 2) TDengine physical schema + rows
    db = next(r[0] for r in tdsql("SHOW DATABASES") if str(r[0]).startswith("wh_simulation"))
    stables = [r[0] for r in tdsql(f"SHOW {db}.STABLES")]
    out["db"] = db
    out["stables"] = stables
    counts = {}
    for st in stables:
        rows = tdsql(f"SELECT COUNT(*) FROM {db}.{st}")
        counts[st] = int(rows[0][0]) if rows else 0
    out["stable_row_counts"] = counts
    for st, n in counts.items():
        print(f"TD_ROWS {st} = {n}")

    i104 = next(st for st in stables if st.startswith("st_pt_0943a7eba9dc189a2b6b"))
    cols = tdsql(f"DESCRIBE {db}.{i104}")
    out["i104_describe"] = [list(row) for row in cols]
    print(f"TD_I104_STABLE {i104}")
    print("TD_I104_COLS", [row[0] for row in cols])
    last = tdsql(
        f"SELECT device_id, ts, p_active_power_22a7498f053a296c, quality FROM {db}.{i104} "
        f"WHERE device_id='WTG_I104_SIM' ORDER BY ts DESC LIMIT 3"
    )
    out["i104_last_rows"] = [list(row) for row in last]
    for row in last:
        print("TD_I104_LAST", row)

    path = "/tmp/fo/evidence_probe.json"
    with open(path, "w") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print("EVIDENCE_WRITTEN", path)


if __name__ == "__main__":
    main()
