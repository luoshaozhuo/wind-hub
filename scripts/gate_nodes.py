"""记录正式 pytest 调用的逐节点结果，按同一候选的完整收集对账。"""

from __future__ import annotations

import json
import os
import sys
import time
from collections import Counter
from pathlib import Path

import pytest

_STATUS = ("PASS", "BLOCKED", "FAIL")
_results: dict[str, str] = {}


def pytest_runtest_logreport(report: pytest.TestReport) -> None:
    """同一节点各阶段以及重复运行都保留最坏裁决。"""
    if report.failed:
        message = getattr(getattr(report.longrepr, "reprcrash", None), "message", "")
        state = (
            "BLOCKED"
            if message.startswith(("Failed: BLOCKED:", "AssertionError: BLOCKED:"))
            else "FAIL"
        )
    elif report.skipped or hasattr(report, "wasxfail"):
        state = "BLOCKED"
    elif report.when == "call":
        state = "PASS"
    else:
        return
    _results[report.nodeid] = max(state, _results.get(report.nodeid, "PASS"), key=_STATUS.index)


def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    """通过显式加载插件和指定独立输出目录启用。"""
    directory = Path(os.environ["WIND_GATE_NODES"])
    directory.mkdir(parents=True, exist_ok=True)
    collection = session.config.option.collectonly
    payload = {
        "source": os.environ["WIND_GATE_SOURCE"],
        "command": sys.argv,
        "exit": exitstatus,
        "collection": collection,
        "nodes": {
            item.nodeid: ("hardware" if item.get_closest_marker("hardware") else "software")
            if collection
            else _results.get(item.nodeid, "BLOCKED")
            for item in session.items
        },
    }
    with (directory / f"{os.getpid()}-{time.time_ns()}.json").open("x") as stream:
        json.dump(payload, stream)


def reconcile(directory: Path, source: str) -> dict[str, str]:
    """完整收集必须唯一。未运行的硬件单列，不把软件资格延伸至硬件。"""
    states: dict[str, str] = {}
    inventory: dict[str, str] = {}
    for path in sorted(directory.glob("*.json")):
        data = json.loads(path.read_text())
        if data["source"] != source or not source:
            raise ValueError("mixed candidates")
        if data["collection"]:
            if (
                inventory
                or data["exit"]
                or not data["nodes"]
                or data["command"][1:]
                != ["-p", "scripts.gate_nodes", "tests", "--collect-only", "-q"]
            ):
                raise ValueError("expected one full collection")
            inventory = data["nodes"]
        else:
            if data["exit"] not in (0, 1, 5) or (
                data["exit"] and data["nodes"] and set(data["nodes"].values()) == {"PASS"}
            ):
                raise ValueError("runner failure")
            for node, status in data["nodes"].items():
                states[node] = max(states.get(node, "PASS"), status, key=_STATUS.index)
    if not inventory or states.keys() - inventory.keys():
        raise ValueError("missing collection or unknown nodes")
    return {
        n: states.get(n, "HARDWARE_NOT_RUN" if kind == "hardware" else "NOT_RUN")
        for n, kind in inventory.items()
    }


if __name__ == "__main__":
    results = reconcile(Path(sys.argv[1]), sys.argv[2])
    for node, state in sorted(results.items()):
        print(f"{state}\t{node}")
    print(Counter(results.values()), file=sys.stderr)
    raise SystemExit(int(bool(set(results.values()) - {"PASS", "HARDWARE_NOT_RUN"})))
