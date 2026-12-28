"""独立配置副本的控制点授权反例。"""

from pathlib import Path
import sys, sqlite3, shutil
from commander.assembly import build_commander
from configuration_service.infrastructure.persistence.sqlite_repository import ConfigurationReader
from contracts import configuration_pb2 as pb
from core.application.runtime_config_model import ConfigSource

root = Path(sys.argv[1])
for case, value in [
    ("missing", "{}"),
    ("unknown", '{"absent":"continuous"}'),
    ("dup", '{"wtg_stop_pulse":"discrete","wtg_stop_pulse":"continuous"}'),
    ("invalid", '{"wtg_stop_pulse":"auto"}'),
    ("read", '{"sim_active_power__wtg_sim":"continuous"}'),
]:
    p = root / ("negative-" + case + ".db")
    assert not p.exists()
    shutil.copyfile(root / "bundle-no-gw.db", p)
    try:
        with sqlite3.connect(p) as db:
            assert (
                db.execute(
                    "update task_commander set control_points=? where device_id='WTG_SIM01'",
                    (value,),
                ).rowcount
                == 1
            )
        data = ConfigurationReader(p).get_runtime_config(pb.SERVICE_COMMANDER, "commander-main")
        _, m = build_commander(ConfigSource(data.config_hash, data))
        m.start()
    except (ValueError, sqlite3.IntegrityError) as e:
        print(case, "rejected", type(e).__name__, str(e)[:75])
        continue
    assert case == "read"
    assert not m.point_writable("WTG_SIM01", "sim_active_power__wtg_sim")
    print(case, "write denied")
