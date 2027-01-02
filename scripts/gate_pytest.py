"""按真实 pytest 事件生成单项独审原件，不生成审批或摘要。

在 gate_capture 的 -- 后使用 python -m scripts.gate_pytest NODEID ...
预批 expected_nodes 必须与实际完整参数化 nodeid 的顺序一致。
Web、部署或架构需要的外部操作由相应的独立测试执行。
"""

import os
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from scripts import ci_gate


class ReviewEvents:
    """保留 setup、call、teardown 结果，拒绝重试覆盖与不完整执行。"""

    def __init__(self) -> None:
        self.selected: list[str] = []
        self.events: dict[str, list[pytest.TestReport]] = {}

    def pytest_collection_finish(self, session: pytest.Session) -> None:
        self.selected = [item.nodeid for item in session.items]

    def pytest_runtest_logreport(self, report: pytest.TestReport) -> None:
        self.events.setdefault(report.nodeid, []).append(report)

    def write(self, suite: ET.Element, path: Path) -> bool:
        if not self.selected or self.selected != list(self.events):
            raise ValueError("missing, repeated, reordered or extra review nodes")
        for node, reports in self.events.items():
            case = ET.SubElement(suite, "testcase", name=node)
            phases = [report.when for report in reports]
            for report in reports:
                if report.when == "call" and ("control_qualification", "MEASURED") in getattr(
                    report, "user_properties", ()
                ):
                    ET.SubElement(case, "skipped", message="measurement only")
                if report.passed and not hasattr(report, "wasxfail"):
                    continue
                tag = "skipped" if report.skipped else "failure"
                if report.failed and report.when != "call":
                    tag = "error"
                detail = report.longreprtext or report.outcome
                ET.SubElement(case, tag, message=report.when).text = detail
            if phases != ["setup", "call", "teardown"] and not (
                phases == ["setup", "teardown"] and not reports[0].passed
            ):
                ET.SubElement(case, "error", message="invalid phase sequence").text = str(phases)
        for attr, tag in (
            ("tests", "testcase"),
            ("failures", "failure"),
            ("errors", "error"),
            ("skipped", "skipped"),
        ):
            suite.set(attr, str(len(list(suite.iter(tag)))))
        with path.open("xb") as stream:
            ET.ElementTree(suite).write(stream, encoding="utf-8", xml_declaration=True)
        return ci_gate.verdict_from_junit(path)[0] == "PASS"


def main() -> int:
    key = os.environ["WIND_GATE_KEY"]
    report = Path(os.environ["WIND_GATE_REPORT"])
    source = os.environ["WIND_GATE_SOURCE"]
    nodes = sys.argv[1:]
    if (
        not __debug__
        or not nodes
        or len(set(nodes)) != len(nodes)
        or any(not node.startswith("tests/") or "::" not in node for node in nodes)
        or key not in {f"{m}.{i}" for m, items in ci_gate._REVIEWS.items() for i in items}
        or report.name != key + ".xml"
        or report.resolve().is_relative_to(ci_gate.REPO_ROOT)
        or report.exists()
        or source != ci_gate._clean_revision()
    ):
        raise ValueError("invalid review invocation")
    print(f"review={key} source={source} run={os.environ['WIND_GATE_RUN_ID']}", flush=True)
    events = ReviewEvents()
    code = pytest.main(["-v", "--", *nodes], plugins=[events])
    suite = ET.Element(
        "testsuite", name=key, source=source, command=os.environ["WIND_GATE_COMMAND"]
    )
    passed = events.write(suite, report)
    return int(code) or int(not passed or events.selected != nodes)


if __name__ == "__main__":
    raise SystemExit(main())
