"""独立遍历对照，只在本次隔离容器挂载副本，保留原始页面游标。"""

import sys
from pathlib import Path

d = Path(sys.argv[1])
src = Path("src/commander/application/feedback.py").read_text()
assert src.count("cursor = pending[-1].command.command_id") == 1
src = src.replace("cursor = pending[-1].command.command_id", "cursor = next_cursor")
src = src.replace(
    "            results = await",
    """            next_cursor = pending[-1].command.command_id
            pending = sorted(pending,key=lambda item:item.command.spec.device_id,reverse=True)
            print("ORDER270",*(item.command.spec.device_id for item in pending),flush=True)
            results = await""",
)
f = d / "reverse.py"
f.write_text(src)
f.chmod(0o644)
(d / "order.yaml").write_text(
    f"services:\n  commander:\n    volumes:\n      - {f}:/opt/wind-hub/src/commander/application/feedback.py:ro\n"
)
lib = d / "lib"
lib.write_text(
    lib.read_text().replace(
        "docker compose --env-file", ' files+=(-f "$D/order.yaml"); docker compose --env-file'
    )
)
