"""只读复现调试场站已生成的目标类型与批量约束。"""

import sys, sqlite3
from pathlib import Path
from contracts import energy_manager_config_pb2 as cfg
from energy_manager.domain.services.control_target import (
    ControlEvent,
    TargetError,
    TargetKind,
    pfr_target,
)

root = Path(sys.argv[1])
for name in ["pfr", "inside", "trialten"]:
    with sqlite3.connect(
        (root / name / "em/configuration.sqlite3").as_uri() + "?mode=ro", uri=True
    ) as db:
        limit = db.execute(
            "select distinct max_batch_size from serv_commander"
        ).fetchall()
        for row in db.execute("select * from serv_energy_manager_mode"):
            if "PFR" not in row:
                continue
            a = cfg.EnergyControlModeOptions.FromString(row[-1])
            print(name, limit, a.target_kind, a.pfr_target_mode, a.k_agc_set)
            if a.target_kind == "increment":
                args = dict(
                    event=ControlEvent("offline", 100, 110),
                    p_filt=100,
                    p_agc=130,
                    agc_valid=True,
                    p_pfr=None,
                    delta_p_pfr=15,
                    target_kind=TargetKind.INCREMENT,
                    k_agc_set=a.k_agc_set,
                )
                try:
                    print(pfr_target(**args, pfr_target_mode=a.pfr_target_mode))
                except TargetError as e:
                    print(str(e))
