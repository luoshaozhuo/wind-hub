"""使用实际场站副本，核验同一物理绑定的未加载文件和临时文件计入总额。"""

import os, sys, tempfile
from pathlib import Path
from tests.support.functional_worlds import ConfigurationReader, pb
from core.infrastructure.runtime_config import CurrentRuntimeConfig
from sink_service.infrastructure.worker_process import SinkDataWorker
from sink_service.infrastructure.history_snapshot import HistorySnapshot
from sink_service.application.history_buffer import Budget

with tempfile.TemporaryDirectory() as tmp:
    os.environ["WIND_HUB_SINK_SEMANTICS_DIR"] = tmp
    m = ConfigurationReader(Path(sys.argv[1])).get_runtime_config(
        pb.SERVICE_SINK, "sink-main"
    )
    worker = SinkDataWorker(CurrentRuntimeConfig(m.config_hash, m), "reliable")
    tasks = worker._reliable
    key = list(tasks)[-1]
    r = tasks[key]
    r.target_binding = Path(tmp), "sink-main"
    f = HistorySnapshot.location(Path(tmp), "sink-main/" + key)
    s = worker.plan.service_settings
    old = [t.buffer.budget for t in tasks.values()]
    new = {"snapshot_max_bytes": s["snapshot_max_bytes"] // 2}
    limit = Budget.allocate({**s, **new}, r.demand, worker._total_demand).disk
    print(len(old), limit, r.snapshot)
    with f.open("wb") as w:
        w.truncate(limit)
    tmpfile = Path(str(f) + ".partial")
    tmpfile.write_bytes(b"x")
    try:
        worker.set_budget(new)
    except ValueError:
        assert [t.buffer.budget for t in tasks.values()] == old
    else:
        raise AssertionError("accepted shrink below combined snapshot footprint")
    tmpfile.unlink()
    worker.set_budget(new)
    assert r.buffer.budget.disk == limit
    print("exact limit accepted, over limit rejected")
