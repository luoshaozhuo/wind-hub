"""与正式批次独立，直接使用 SQLite 仓储和项目反馈夹具复核截止边界。"""

import pytest
from tests.commander.audit import test_event_repository as cases
from commander.application.settings import feedback_timeout_ms
from commander.infrastructure.persistence.event_repository import EventRepository

KEY = "WIND_HUB_COMMANDER_FEEDBACK_TIMEOUT_MS"


@pytest.mark.parametrize("millis", [50, 500, 2000])
@pytest.mark.parametrize("offset", [-1, 0, 1])
def test_deadline(tmp_path, monkeypatch, millis, offset):
    monkeypatch.setenv(KEY, str(millis))
    assert feedback_timeout_ms() == millis
    db = EventRepository(tmp_path / "audit.db", retention_seconds=1800)
    try:
        cases.test_feedback_supersession_at_same_address_before_send(
            monkeypatch,
            db,
            "setpoint",
            millis + offset,
            False,
            "SUPERSEDED" if offset < 0 else "TIMEOUT",
        )
    finally:
        db.close()


@pytest.mark.parametrize("invalid", ["0", "-1", "500.5", "2147483648", ""])
def test_invalid(monkeypatch, invalid):
    monkeypatch.setenv(KEY, invalid)
    with pytest.raises(ValueError):
        feedback_timeout_ms()
