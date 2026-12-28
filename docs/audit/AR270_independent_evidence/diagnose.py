"""诊断场只额外保留前十条实际异常，生产控制分支保持原样。"""

from pathlib import Path
import sys

d = Path(sys.argv[1])
src = Path("src/energy_manager/infrastructure/cycle_runner.py").read_text()
marker = "        self._errors.append("
assert src.count(marker) == 1
f = d / "diagnostic.py"
f.write_text(
    src.replace(
        marker,
        """        if len(self._errors)<10:
            import traceback
            print("TRACE270",scope,time.time_ns(),flush=True)
            traceback.print_exception(exc)
"""
        + marker,
    )
)
f.chmod(0o644)
(d / "trace.yaml").write_text(
    f"services:\n  energy-manager:\n    volumes:\n      - {f}:/opt/wind-hub/src/energy_manager/infrastructure/cycle_runner.py:ro\n"
)
lib = d / "lib"
lib.write_text(
    lib.read_text().replace(
        "docker compose --env-file", ' files+=(-f "$D/trace.yaml"); docker compose --env-file'
    )
)
