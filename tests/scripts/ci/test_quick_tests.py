"""快速入口只运行已登记的非容量节点。"""

from scripts.quick_tests import GROUPS, affected


def test_impact_follows_control_and_recovery_dependencies():
    assert {"protocol", "station", "manual", "ten-device"} <= affected(
        ["src/commander/application/control.py"]
    )
    assert "sink-offline-exit" in affected(["src/sink_service/application/freeze.py"])
    assert affected(["src/contracts/commander.proto"]) == set(GROUPS)
    assert not affected(["docs/audit/AR270_independent.md"])
    for nodes in GROUPS.values():
        assert nodes and all("capacity" not in item and "benchmark" not in item for item in nodes)
