"""在独立解释器验证启动冻结不影响后续配置代的回收。"""

import subprocess
import sys

import pytest


@pytest.mark.unit
def test_startup_freeze_excludes_reload_cycles() -> None:
    subprocess.run(
        [
            sys.executable,
            "-c",
            """
import gc
import weakref

from core.infrastructure.process_gc import freeze_startup_objects


class Generation:
    pass


baseline = Generation()
before = gc.get_freeze_count()
freeze_startup_objects()
assert gc.isenabled() and gc.get_freeze_count() > before
for _ in range(3):
    active = Generation()
    active.cycle = active
    baseline.current = active
    ref = weakref.ref(active)
    freeze_startup_objects()
    del baseline.current, active
    gc.collect(2)
    assert ref() is None and gc.isenabled()
""",
        ],
        check=True,
        timeout=10,
    )
