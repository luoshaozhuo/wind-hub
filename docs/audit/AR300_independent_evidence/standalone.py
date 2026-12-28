"""对隔离库副本校验无网关任务时的生产授权闭包。"""

import json, sqlite3, sys, shutil
from pathlib import Path
from commander.assembly import build_commander
from configuration_service.infrastructure.persistence.sqlite_repository import ConfigurationReader
from contracts import configuration_pb2 as pb
from core.application.runtime_config_model import ConfigSource

r = Path(sys.argv[1])
for label, s in [
    ("migration", r / "migrated.db"),
    ("bundle", r / "s10-reviewed/candidate/em/configuration.sqlite3"),
]:
    d = r / (label + "-no-gw.db")
    assert not d.exists()
    shutil.copyfile(s, d)
    with sqlite3.connect(d) as db:
        db.execute("delete from task_gateway")
        assert not db.execute("pragma foreign_key_check").fetchall()
        tasks = dict(
            db.execute("select device_id,control_points from task_commander where enabled=1")
        )
    cfg = ConfigurationReader(d)
    src = cfg.get_runtime_config(pb.SERVICE_COMMANDER, "commander-main")
    _, manager = build_commander(ConfigSource(src.config_hash, src))
    manager.start()
    collector = cfg.get_runtime_config(pb.SERVICE_COLLECTOR, "collector")
    assert collector.collector.tasks
    for name, raw in tasks.items():
        points = json.loads(raw)
        endpoint, table, options = manager.device_connection(name)
        permitted = {k for k in table.points if manager.point_writable(name, k)}
        assert permitted == set(points)
        for k in sorted(permitted):
            p = table.points[k]
            print(
                label,
                name,
                k,
                points[k],
                p.access,
                table.protocol.name,
                endpoint.port,
                str(p.ext),
                sep="\t",
            )
