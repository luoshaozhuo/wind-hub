"""入口应先完成启动冻结，启用运行记录后仍能回收配置代。"""

import subprocess
import sys

import pytest


@pytest.mark.unit
@pytest.mark.parametrize("component", ["energy_manager", "commander", "data_generator"])
@pytest.mark.parametrize("enabled", [0, 1])
def test_startup(component: str, enabled: int) -> None:
    subprocess.run(
        [
            sys.executable,
            "-c",
            """
import gc, importlib, os, sys, threading, tempfile, weakref
entry=importlib.import_module(sys.argv[1]+'.main')
enabled=int(sys.argv[2])
with tempfile.TemporaryDirectory() as d:
    os.environ.pop("WIND_HUB_RECORD_CATALOG",None)
    if enabled:
        os.environ["WIND_HUB_RECORD_CATALOG"]=d
    before=gc.get_freeze_count()
    async def probe():
        active=any(t.name=="record-settings" for t in threading.enumerate())
        print(sys.argv[1],enabled,before,gc.get_freeze_count(),active)
        assert active==bool(enabled)
        assert gc.isenabled() and gc.get_freeze_count()>before
        class Generation:
            pass
        g=Generation()
        g.ref=g
        old=weakref.ref(g)
        del g
        gc.collect(2)
        assert old() is None
    entry.serve=probe
    assert entry.main()==0
    assert not any(t.name=="record-settings" for t in threading.enumerate())
""",
            component,
            str(enabled),
        ],
        check=True,
        timeout=40,
    )
