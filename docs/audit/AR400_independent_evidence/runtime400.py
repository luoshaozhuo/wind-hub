"""从运行配置副本只读提取本次使用的参数，禁止输出凭据。"""

import os
import re
import sqlite3
from pathlib import Path

for d in sorted(Path(os.environ["W"]).glob("*/")):
    db = d / ("ar400" + d.name + ".db")
    if not db.is_file():
        continue
    c = sqlite3.connect(db.as_uri() + "?mode=ro&immutable=1", uri=True)
    ttl, watch = c.execute(
        "select distinct max_staleness_ms,watchdog_interval_s from serv_collector where enabled=1"
    ).fetchone()
    period = c.execute(
        "select control_period_s from serv_energy_manager where enabled=1"
    ).fetchone()
    (sample,) = c.execute(
        "select interval_ms from task_collector where id='station-wtg_sim_physical' and enabled=1"
    ).fetchone()
    row = c.execute(
        "select s.output_max_inflight,s.output_grpc_timeout_s,s.buffer_max_batches,"
        "s.recording_enabled,t.scenario,t.model_parameters from task_data_generator t "
        "join serv_data_generator s on t.generator_id=s.id where "
        "t.id='data-generator-sim:wind-plant-physical' and t.enabled=1"
    ).fetchone()
    step = re.findall(r'"interval_seconds":\s*([.0-9]+)', str(row[-2:]))
    assert "0.05" in step and sample == 100 and ttl == 500
    if d.name not in ("collect", "stationa"):
        assert period == (0.2,)
    hashes = re.findall(r"^\{'([0-9a-f]{64})'\}", (d / "launch.log").read_text(), re.M)
    generation = re.findall(
        r'generation_id: "([0-9a-f-]+)"',
        (d / ("B.new" if d.name != "collect" else "ar400collect.gen")).read_text(),
    )
    print(
        d.name,
        *hashes,
        *generation,
        sample,
        ttl,
        watch,
        period[0] if period and d.name != "stationa" else "-",
        *row[:4],
        step[0],
        sep="\t",
    )
