"""DCEMS 观察窗口的离线契约测试，不计入真实厂商 E2E。"""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from tests.e2e import test_dcems_control as control
from tests.e2e import test_three_exit as exits
from tests.e2e.test_full_chain_fault import _check_freshness, _repeat_proof

pytestmark = [pytest.mark.unit, pytest.mark.functional]
T = datetime(2027, 1, 1, tzinfo=UTC)
CFG = {
    "db_container": "db",
    "compose_project": "lab",
    "db_password_env": "WIND_HUB_INT_TEST",
    "user_env": "TEST_READER",
    "database": "test",
    "sql": "SELECT 1",
    "device_id": "d10001",
    "measurement_point_id": "emsPowAct",
    "source_device_id": "WTG_SIM01",
    "source_point_id": "P",
}


@pytest.fixture
def sql(monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    monkeypatch.setenv("WIND_HUB_INT_TEST", "test")
    monkeypatch.setenv("TEST_READER", "test")
    monkeypatch.setattr(exits, "docker_inspect", lambda *_: None)
    reply = SimpleNamespace(stdout="")
    monkeypatch.setattr(exits, "subprocess", SimpleNamespace(run=lambda *a, **kw: reply))
    return reply


def _row(sec: int, value: str, quality: str) -> str:
    stamp = (T + timedelta(seconds=sec)).isoformat()
    return f"d10001\temsPowAct\t{stamp}\t{value}\t{quality}\n"


def test_transient_null_and_bad(sql: SimpleNamespace, tmp_path: Path) -> None:
    window = exits._DcemsWindow(tmp_path / "transition.jsonl")
    sql.stdout = _row(0, "", "BAD") + _row(1, "0", "GOOD") + _row(2, "1", "BAD")
    assert exits._dcems(CFG, since=T, transition=window) == []
    sql.stdout = _row(3, "7", "GOOD") + sql.stdout
    rows = exits._dcems(CFG, since=T, transition=window)
    assert [r["value"] for r in rows] == [7]
    assert len(window.path.read_text().splitlines()) == 3
    window.confirmed = rows[0]["time"]
    sql.stdout += _row(4, "", "BAD")
    with pytest.raises(AssertionError, match="lost quality"):
        exits._dcems(CFG, since=T, transition=window)


@pytest.mark.parametrize(("raw", "quality"), [("", "GOOD"), ("1", "BAD"), ("0", "UNCERTAIN")])
def test_strict_measurement(sql: SimpleNamespace, raw: str, quality: str) -> None:
    sql.stdout = _row(0, raw, quality)
    with pytest.raises(ValueError if not raw else AssertionError):
        exits._dcems(CFG, since=T)


@pytest.mark.parametrize(("raw", "quality"), [("NaN", "GOOD"), ("x", "GOOD"), ("1", "unknown")])
def test_bad_schema_is_not_startup(
    sql: SimpleNamespace, tmp_path: Path, raw: str, quality: str
) -> None:
    sql.stdout = _row(0, raw, quality)
    with pytest.raises((AssertionError, ValueError)):
        exits._dcems(CFG, since=T, transition=exits._DcemsWindow(tmp_path / "trace"))


def test_recovery_requires_two_distinct_sources(tmp_path: Path) -> None:
    def sample(sec: int) -> dict[str, Any]:
        return exits._sample(1, T + timedelta(seconds=sec), "GOOD", device_id="a", point_id="p")

    def prove(source: int, dcems: int) -> bool:
        rows = {key: [sample(source)] for key in ("redis", "storage_rpc", "tdengine")}
        rows["dcems"] = [sample(dcems)]
        return _repeat_proof(
            [sample(source)], rows, {"seconds": 3, "value_relative": 0.005}, first, window
        )

    first: dict[str, datetime] = {}
    window = exits._DcemsWindow(tmp_path / "trace")
    assert not prove(0, 0)
    assert not prove(1, 0)
    window.record(T + timedelta(seconds=1), "BAD")
    assert not prove(2, 2)
    assert prove(3, 3)


def test_single_requires_fresh_feedback(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    samples: list[dict[str, Any]] = []

    def readings(*args: Any, **kwargs: Any) -> list[dict[str, Any]]:
        samples.append(
            exits._sample(42, datetime.now(UTC), "GOOD", device_id="WTG_SIM01", point_id="P")
        )
        return samples

    monkeypatch.setattr(control, "_dcems", readings)
    monkeypatch.setattr(control, "_truth", lambda *args: samples)
    control._wait_single_ready(
        {"dcems": CFG, "generator": {"device_id": "WTG_SIM01", "point_id": "P"}},
        "g",
        tmp_path / "trace",
    )
    assert len(samples) == 2


def test_redis_bad_cannot_restore_old_samples(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    window = exits._DcemsWindow(tmp_path / "samples")
    row = {"quality": "bad", "sample_time": T, "value": None}
    monkeypatch.setattr(exits, "_redis_payload", lambda _: row)
    assert not exits._redis({}, since=T, transition=window)
    assert window.last_invalid == T
    window.confirmed = T + timedelta(seconds=1)
    row["sample_time"] = T + timedelta(seconds=2)
    with pytest.raises(AssertionError, match="lost quality"):
        exits._redis({}, since=T, transition=window)


def test_quality_timeout_never_issues_command(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from unittest.mock import Mock

    clock = Mock()
    clock.monotonic.side_effect = [0, 0, 101]
    monkeypatch.setattr(control, "time", clock)
    monkeypatch.setattr(control, "_dcems", lambda *args, **kw: [])
    request = Mock()
    monkeypatch.setattr(control, "_api", request)
    with pytest.raises(AssertionError, match="fresh same-generation"):
        control._wait_single_ready(
            {"dcems": CFG, "generator": {"device_id": "WTG_SIM01", "point_id": "P"}},
            "g",
            tmp_path / "trace",
        )
    request.assert_not_called()


@pytest.mark.parametrize("query_ms", [100, 2500])
def test_stale_tail_records_both_query_boundaries(tmp_path: Path, query_ms: int) -> None:
    """同一超龄结果，区分查询开始前已超龄和查询期间越界。"""
    path = tmp_path / "freshness.jsonl"
    end = T + timedelta(milliseconds=5326)
    start = end - timedelta(milliseconds=query_ms)
    with pytest.raises(AssertionError, match="DCEMS stale after recovery"):
        _check_freshness(
            path,
            redis_at=start - timedelta(milliseconds=70),
            started=start,
            checked=end,
            rows=[{"time": T}, {"time": T - timedelta(seconds=1)}],
            limit=timedelta(seconds=3),
        )
    record = json.loads(path.read_text())
    assert record["age_at_end_s"] == 5.326
    assert record["redis_age_s"] == 0.07
    assert (record["age_at_start_s"] > 3) == (query_ms == 100)


def test_recovery_tail_boundary_and_missing_data(tmp_path: Path) -> None:
    path = tmp_path / "freshness.jsonl"

    def check(rows: list[dict[str, Any]]) -> None:
        _check_freshness(
            path, redis_at=T, started=T, checked=T, rows=rows, limit=timedelta(seconds=3)
        )

    check([{"time": T - timedelta(seconds=3)}])
    with pytest.raises(AssertionError, match="disappeared"):
        check([])
    with pytest.raises(AssertionError, match="future timestamp"):
        check([{"time": T + timedelta(seconds=1)}])
    assert len(path.read_text().splitlines()) == 3


def test_confirmation_at_deadline_still_checks_current_dcems(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """第二组历史数据在截止时匹配成功，最新值仍超龄时不能通过。"""
    from tests.e2e import test_full_chain_fault as fault

    clock = SimpleNamespace(tick=0.0)
    monkeypatch.setattr(
        fault, "time", SimpleNamespace(monotonic=lambda: clock.tick, sleep=lambda _: None)
    )
    now = datetime.now(UTC)
    since = now - timedelta(seconds=30)

    def samples(*args: Any) -> list[dict[str, Any]]:
        row = exits._sample(
            1, since + timedelta(seconds=1 + clock.tick / 2), "GOOD", device_id="a", point_id="p"
        )
        return [row]

    def read(*args: Any) -> dict[str, list[dict[str, Any]]]:
        rows = samples()
        clock.tick += 15
        return dict.fromkeys(("dcems", "redis", "tdengine", "storage_rpc"), rows)

    monkeypatch.setattr(fault, "_truth", samples)
    monkeypatch.setattr(fault, "_outlets", read)
    monkeypatch.setattr(exits._RedisWindow, "observe", lambda *_: [{"time": datetime.now(UTC)}])
    monkeypatch.setattr(
        fault, "_dcems", lambda *a, **kw: [{"time": now - timedelta(milliseconds=5326)}]
    )
    monkeypatch.setattr(
        fault, "live_reads", lambda *args: [{"time": now - timedelta(milliseconds=5326)}]
    )
    config = {
        "generator": {},
        "redis": {},
        "dcems": CFG,
        "tolerance": {"seconds": 3, "value_relative": 0.005},
    }
    with pytest.raises(AssertionError, match="DCEMS stale after recovery"):
        fault._wait_common(config, "g", since, 30, tmp_path / "trace.json", recovery=True)


def test_batch_visibility_keeps_all_source_times(sql: SimpleNamespace, tmp_path: Path) -> None:
    """首查无行和次查批量出现分别取证，不用查询结束时间刷新旧样本。"""
    window = exits._DcemsWindow(tmp_path / "control.jsonl")
    assert not exits._dcems(CFG, since=T, transition=window)
    sql.stdout = "".join(_row(i, "7", "GOOD") for i in range(9, -2, -1))
    assert len(exits._dcems(CFG, since=T, transition=window)) == 10
    path = tmp_path / "control.queries.jsonl"
    first, last = map(json.loads, path.read_text().splitlines())
    assert first["rows"] == 0 and first["age_s"] is None
    assert last["source_times"] == [(T + timedelta(seconds=i)).isoformat() for i in range(10)]
    assert last["newest"] == last["source_times"][-1]


def test_batch_visibility_does_not_consume_second_proof(tmp_path: Path) -> None:
    """首轮已出现整批数据时，后续独立轮询仍须比首证严格推进。"""
    rows = [
        exits._sample(v, T + timedelta(seconds=v), "GOOD", device_id="a", point_id="p")
        for v in (1, 2)
    ]
    outlets = dict.fromkeys(("dcems", "redis", "tdengine", "storage_rpc"), rows)
    window = exits._DcemsWindow(tmp_path / "quality")
    first: dict[str, datetime] = {}
    tol = {"seconds": 3, "value_relative": 0.005}
    assert not _repeat_proof(rows, outlets, tol, first, window)
    assert first["source"] == rows[0]["time"]
    assert not _repeat_proof(rows[:1], outlets, tol, first, window)
    assert _repeat_proof(rows, outlets, tol, first, window)
    assert window.confirmed == rows[1]["time"]
