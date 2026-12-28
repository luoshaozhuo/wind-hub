"""在真实 SQLite 上调用同址断言，分开检查配置边界和反馈时间边界。"""

from tempfile import TemporaryDirectory
from pathlib import Path
from pytest import MonkeyPatch, raises
from tests.commander.audit.test_event_repository import (
    EventRepository,
    test_feedback_supersession_at_same_address_before_send,
)
from commander.application.settings import feedback_timeout_ms

env = "WIND_HUB_COMMANDER_FEEDBACK_TIMEOUT_MS"
with MonkeyPatch.context() as m:
    m.delenv(env, raising=False)
    assert feedback_timeout_ms() == 500
    for bad in (0, -1, 2147483648):
        m.setenv(env, str(bad))
        with raises(ValueError):
            feedback_timeout_ms()
for limit in (50, 500, 2000):
    for delay in (limit - 1, limit, limit + 1):
        expected = "SUPERSEDED" if delay < limit else "TIMEOUT"
        with TemporaryDirectory() as tmp, MonkeyPatch.context() as m:
            m.setenv(env, str(limit))
            repo = EventRepository(Path(tmp) / "test.db", retention_seconds=1800)
            try:
                test_feedback_supersession_at_same_address_before_send(
                    m, repo, "setpoint", delay, False, expected
                )
            finally:
                repo.close()
        print(limit, delay, expected)
