"""FIND-I stage-by-stage accounting across the reliable chain (read-only probes)."""
from __future__ import annotations

import asyncio
import base64
import glob
import json
import os
import subprocess
import sys
import urllib.request

sys.path.insert(0, "/home/luosh/wind-hub/src")
sys.path.insert(0, "/home/luosh/wind-hub")

import grpc  # noqa: E402
import nats  # noqa: E402
from contracts import common_pb2 as common  # noqa: E402
from contracts import common_pb2_grpc as common_rpc  # noqa: E402

SUFFIX = "20261211-fo01"
REC = f"/tmp/windhub-int-recordings-{SUFFIX}"
KAFKA = f"windhub-int-infra-{SUFFIX}-kafka-1"


def metrics(endpoint: str, token: str) -> dict[str, float]:
    md = (("authorization", f"Bearer {token}"),)
    out: dict[str, float] = {}
    with grpc.insecure_channel(endpoint) as ch:
        reply = common_rpc.CommonServiceStub(ch).GetMetrics(
            common.GetMetricsRequest(), metadata=md, timeout=15
        )
    for m in reply.metrics:
        out[m.name] = m.value
    return out


def tdcount(sql: str) -> int:
    req = urllib.request.Request(
        "http://127.0.0.1:16041/rest/sql", data=sql.encode(), method="POST",
        headers={
            "Authorization": "Basic " + base64.b64encode(b"root:taosdata").decode(),
            "Content-Type": "text/plain",
        },
    )
    with urllib.request.urlopen(req, timeout=15) as r:
        data = json.loads(r.read()).get("data") or []
    return int(data[0][0]) if data else 0


def main() -> None:
    env = os.environ
    # 1) DG physical steps = recording rows across all run recordings
    rows = 0
    files = sorted(glob.glob(f"{REC}/*.jsonl"))
    for f in files:
        rows += sum(1 for line in open(f, encoding="utf-8") if line.strip())
    print(f"STAGE dg_recording_rows={rows} (files={len(files)})")

    # 2-4) Collector: samples published / reliable batches accepted / PubAck
    coll = metrics("127.0.0.1:53051", env["WIND_HUB_INT_COLLECTOR_TOKEN"])
    coll_rel = metrics("127.0.0.1:50054", env["WIND_HUB_INT_COLLECTOR_TOKEN"])
    for name, data in (("collector_realtime", coll), ("collector_reliable", coll_rel)):
        interesting = {k: v for k, v in data.items() if any(
            s in k for s in ("publish", "sample", "batch", "ack", "cycle"))}
        print(f"STAGE {name}_metrics={interesting}")

    # 5) Sink Kafka deliveries
    sink = metrics("127.0.0.1:50053", env["WIND_HUB_INT_SINK_TOKEN"])
    hist = {k: v for k, v in sink.items() if "power_history" in k or "int_i104_history" in k}
    print(f"STAGE sink_history_metrics={hist}")

    # 6) Kafka readable records (end offsets)
    out = subprocess.run(
        ["docker", "exec", KAFKA, "/opt/kafka/bin/kafka-get-offsets.sh",
         "--bootstrap-server", "localhost:9092", "--topic", "windhub-history"],
        capture_output=True, text=True, timeout=30,
    )
    total = sum(int(line.rsplit(":", 1)[1]) for line in out.stdout.splitlines() if ":" in line)
    print(f"STAGE kafka_end_offsets_total={total}")

    # 7) TDengine persisted rows (all stables in the simulation db)
    dbs = tdcount("SELECT COUNT(*) FROM information_schema.ins_databases")  # placeholder
    st = json.loads(
        urllib.request.urlopen(urllib.request.Request(
            "http://127.0.0.1:16041/rest/sql", data=b"SHOW DATABASES", method="POST",
            headers={"Authorization": "Basic " + base64.b64encode(b"root:taosdata").decode(),
                     "Content-Type": "text/plain"}), timeout=15).read()
    ).get("data") or []
    db = next((r[0] for r in st if str(r[0]).startswith("wh_simulation")), None)
    stables = json.loads(
        urllib.request.urlopen(urllib.request.Request(
            "http://127.0.0.1:16041/rest/sql",
            data=f"SHOW {db}.STABLES".encode(), method="POST",
            headers={"Authorization": "Basic " + base64.b64encode(b"root:taosdata").decode(),
                     "Content-Type": "text/plain"}), timeout=15).read()
    ).get("data") or []
    persisted = 0
    for row in stables:
        persisted += tdcount(f"SELECT COUNT(*) FROM {db}.{row[0]}")
    print(f"STAGE tdengine_persisted_rows={persisted} (stables={len(stables)})")

    # 8) Storage offset commit state (consumer metrics)
    st_metrics = metrics("127.0.0.1:51110", env["WIND_HUB_INT_STORAGE_TOKEN"])
    offs = {k: v for k, v in st_metrics.items() if any(
        s in k for s in ("offset", "commit", "lag", "consumed", "persist"))}
    print(f"STAGE storage_offset_metrics={offs}")


if __name__ == "__main__":
    main()
