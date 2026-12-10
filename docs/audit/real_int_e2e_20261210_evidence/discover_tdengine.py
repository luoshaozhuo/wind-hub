"""Compute exact wide-table SQL per variant using production-equivalent derivation."""
from __future__ import annotations

import base64
import json
import os
import sqlite3
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, "/home/luosh/wind-hub/src")
sys.path.insert(0, "/home/luosh/wind-hub")

import grpc  # noqa: E402
from contracts import common_pb2 as common  # noqa: E402
from contracts import configuration_pb2 as cfg  # noqa: E402
from contracts import configuration_pb2_grpc as config_rpc  # noqa: E402
from core.configuration.semantic_identity import point_table_identity  # noqa: E402
from core.domain.protocol_types import normalize_protocol_scalar_type  # noqa: E402
from storage_service.domain.wide_schema import PhysicalPoint, WideDataLevel, WideSchema  # noqa: E402

REST = "http://127.0.0.1:16041/rest/sql"
BASIC = base64.b64encode(b"root:taosdata").decode()
CONFIG = "/tmp/int_e2e_20261210/config.sqlite3"


def q(query: str):
    req = urllib.request.Request(
        REST, data=query.encode(), method="POST",
        headers={"Authorization": f"Basic {BASIC}", "Content-Type": "text/plain"},
    )
    with urllib.request.urlopen(req, timeout=20) as r:
        payload = json.loads(r.read())
    return payload.get("data") or []


def main() -> None:
    tok = os.environ["WIND_HUB_INT_CONFIGURATION_TOKEN"]
    md = (("authorization", f"Bearer {tok}"),)
    with grpc.insecure_channel("127.0.0.1:50051") as channel:
        resp = config_rpc.ConfigurationServiceStub(channel).GetServiceRuntimeConfig(
            cfg.GetServiceRuntimeConfigRequest(
                service_type=cfg.SERVICE_DATA_GENERATOR, service_id="data-generator"
            ),
            metadata=md, timeout=15,
        )
    tables = {t.table_name: t for t in resp.data_generator.point_tables}
    conn = sqlite3.connect(f"file:{CONFIG}?mode=ro", uri=True)
    type_mapping = json.loads(conn.execute("SELECT type_mapping FROM serv_storage").fetchone()[0])
    conn.close()

    live_dbs = [r[0] for r in q("SHOW DATABASES")]
    db = next((d for d in live_dbs if d.startswith("wh_simulation")), None)
    live_stables = [r[0] for r in q(f"SHOW {db}.STABLES")] if db else []
    print("DB:", db, "| stables:", len(live_stables))

    plan = json.loads(Path("/tmp/int_e2e_20261210/discover_input.json").read_text())
    out = {}
    for variant, spec in plan.items():
        table = tables[spec["table"]]
        tid = point_table_identity(table)
        protocol = table.protocol
        points = []
        for p in table.points:
            scalar = normalize_protocol_scalar_type(protocol, p.raw_dtype)
            dtype = "string" if scalar.value == "str" else scalar.value
            sql_type = str(type_mapping[dtype])
            points.append(PhysicalPoint(p.point_name, sql_type))
        schema = WideSchema.build(
            point_table_id=tid,
            data_level=WideDataLevel.PROTOCOL,
            points=tuple(points),
            max_row_bytes=65536,
        )
        stable = schema.supertable_name()
        cols = {c.point_id: c.column_name for c in schema.columns}
        value_col = cols[spec["point_id"]]
        ordered = sorted((p.point_name for p in table.points), key=lambda n: n.encode("utf-8"))
        index = ordered.index(spec["point_id"])
        exists = stable in live_stables
        if exists:
            live_cols = [r[0] for r in q(f"DESCRIBE {db}.{stable}")]
            assert value_col in live_cols, (value_col, live_cols[:8])
        out[variant] = {
            "sql": (
                f"SELECT device_id, '{spec['point_id']}' AS point_id, ts, "
                f"{value_col} AS sample_value, quality FROM {db}.{stable} "
                f"WHERE device_id = '{spec['device_id']}' AND {value_col} IS NOT NULL"
            ),
            "quality_point_index": index,
        }
        print(f"{variant}: stable={stable} exists={exists} value_col={value_col} qindex={index}")
    Path("/tmp/int_e2e_20261210/td_sql.json").write_text(json.dumps(out, indent=2))
    print("TD_SQL_WRITTEN")


if __name__ == "__main__":
    main()
