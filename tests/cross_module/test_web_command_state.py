"""手工控制命令的协议结果与独立状态。"""

import sqlite3

from web_server.infrastructure.persistence.command_state import (
    business_state,
    initialize_checks,
    observe_checks,
    reserve_check,
)


def test_restart_requires_ordered_fresh_observations(tmp_path):
    path = tmp_path / "ops.db"
    db = sqlite3.connect(path)
    initialize_checks(db)
    reserve_check(
        db,
        "op",
        {"farm_id": "f", "device_id": "d"},
        {
            "version": "v",
            "state_signal": "run",
            "expected_state": True,
            "tolerance": 0,
            "timeout_ms": 500,
            "restart": True,
        },
        100,
    )

    def sample(stamp, value):
        with db:
            observe_checks(db, "f", "v", {"d": {"run": ("good", value, stamp)}}, stamp)

    def state(at):
        return business_state(db, "op", "SUCCEEDED", 150_000_000, at)

    sample(120, False)
    sample(170, True)
    assert state(180) == "VERIFYING"
    assert state(600) == "TIMEOUT"
    sample(200, False)
    sample(201, True)
    db.close()
    db = sqlite3.connect(path)
    assert state(800) == "SUCCEEDED"
    assert business_state(db, "op", "UNKNOWN", 150_000_000, 800) == "UNKNOWN"
    db.close()
