"""读取同一物理列的两种 REST 表达，保留原断言及原数据。"""

import os, json, pytest, re
from pathlib import Path


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_call(item):
    m = item.module
    rows = {}
    td = m._tdengine
    reconcile = m.reconcile_fault_slots

    def read(cfg):
        sql = cfg["sql"]
        col = sql.split(",")[3]
        other = col[5:-11] if col.startswith("CAST(") else f"CAST({col} AS DOUBLE)"
        secondary = sql.replace("," + col + ",", "," + other + ",")
        raw = td(cfg)
        rows.update(
            sql=sql,
            secondary=secondary,
            index=cfg["quality_point_index"],
            alternate=td({**cfg, "sql": secondary}),
            observed=raw,
        )
        return raw

    def check(source, data, **kw):
        a = reconcile(source, data, **kw)
        tag = "sql_rows" if data is rows["observed"] else "rpc"
        rows[tag] = data
        rows[tag + "_check"] = a
        if tag == "sql_rows":
            p = Path(os.environ["D"]) / (
                os.environ["LOG210"] + "-" + item.callspec.params["level"] + ".json"
            )
            p.write_text(json.dumps(dict(options=kw, source=source, **rows), default=str))
        return a

    m._tdengine = read
    m.reconcile_fault_slots = check
    try:
        yield
    finally:
        m._tdengine = td
        m.reconcile_fault_slots = reconcile
