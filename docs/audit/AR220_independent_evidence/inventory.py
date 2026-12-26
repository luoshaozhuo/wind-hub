"""对照生成清单、实际挂载指纹与独立服务状态。"""

import hashlib
import json
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

root = Path(sys.argv[1])


def digest(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


for f in sorted((root / "checks").glob("*/*/*/manifest.json")):
    d = f.parent
    info = json.loads(f.read_bytes())
    assert info["initial_control"] is info["production_ready"] is False
    assert all(digest(d / k) == v for k, v in info["sha256"].items())
    db = d / "configuration.sqlite3"
    with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)) as c:
        assert not c.execute("pragma foreign_key_check").fetchall()
        assert c.execute("pragma integrity_check").fetchall() == [("ok",)]
        n = info["turbines"]
        if d.parent.name == "preview":
            assert info["services_enabled"] is info["simulate_remote"] is False
            for (t,) in c.execute(
                "select name from sqlite_master where type='table' and name like 'serv_%'"
            ):
                if "enabled" in [x[1] for x in c.execute("pragma table_info(" + t + ")")]:
                    if t == "serv_domain_policy":
                        print(
                            "retained policies",
                            c.execute(
                                "select kind,count(*) from serv_domain_policy "
                                "where enabled group by kind"
                            ).fetchall(),
                        )
                        continue
                    assert not c.execute("select 1 from " + t + " where enabled").fetchall(), t
        else:
            assert c.execute(
                "select count(*) from task_gateway where gateway_id='gateway-g2' and enabled"
            ).fetchone() == (n + 7,)
            assert c.execute("select count(*) from task_commander where enabled").fetchone() == (n,)
        if d.name == "dcems":
            a = json.loads((d / "data.json").read_bytes())
            assert len(a["devices"]) == n + 1
        print(f.relative_to(root), digest(f), n, *info["sha256"].values())
for s, w in [("a", "dcems"), ("b", "em")]:
    d = root / "locked"
    p = "ar220l" + s
    for f in (
        (d / "source/candidate" / w / "configuration.sqlite3"),
        d / w / "configuration.sqlite3",
        d / (p + ".db"),
        d / (p + "live") / "configuration.sqlite3",
    ):
        print(f.relative_to(root), digest(f))
    print(w, "runtime", (d / (p + "live") / "config_hash.txt").read_text())
