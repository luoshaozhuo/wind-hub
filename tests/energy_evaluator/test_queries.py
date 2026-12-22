"""验证 EE 对象隔离、稳定分页、复核失效和事件统计口径。"""

from contextlib import closing
from pathlib import Path

import pytest

from contracts import energy_evaluator_config_pb2 as cfg
from contracts import energy_evaluator_pb2 as rpc
from energy_evaluator.application.use_cases.access import Grant
from energy_evaluator.infrastructure.adapters.outbound.ledger import (
    Checkpoint,
    ConflictError,
    Fact,
    Ledger,
    Snapshot,
)
from energy_evaluator.infrastructure.adapters.outbound.queries import Queries

pytestmark = pytest.mark.module


def populate(ledger: Ledger) -> None:
    task = cfg.EvaluationTask(id="t", rule_id="r")
    task.options.target_ids.extend(["a", "b", "c"])
    task.options.target_scope = "device"
    snap = Snapshot(cfg.Basis(id="b", farm_id="f"), cfg.Rule(id="r", basis_id="b"), task, "v1")
    facts = []
    for i, (target, verdict) in enumerate(
        [
            ("a", "PASS"),
            ("a", "FAIL"),
            ("a", "FAIL"),
            ("b", "PASS"),
            ("b", "INCOMPLETE"),
            ("c", "EXEMPT"),
        ]
    ):
        detail = rpc.EventDetail()
        s = detail.summary
        s.key.farm_id = "f"
        s.target_id = target
        s.target_scope = "DEVICE"
        s.event_type = "AGC"
        s.original_verdict = verdict
        s.window.start.FromMilliseconds(i)
        s.window.end.FromMilliseconds(i + 1)
        facts.append(Fact(snap, str(i), detail))
    ledger.commit(
        batch="online",
        farm="f",
        config_hash="h",
        start=0,
        end=10,
        facts=tuple(facts),
        checkpoint=Checkpoint("cluster/topic/group", 0, None, 6, 10),
    )


def test_selection_pages(tmp_path: Path) -> None:
    grant = Grant("user", "f", frozenset(("DEVICE", v) for v in "abc"))
    scope = rpc.Scope(farm_id="f", target_scope="DEVICE", target_ids=["a", "b"])
    scope.window.start.FromMilliseconds(0)
    scope.window.end.FromMilliseconds(10)
    with closing(Ledger(tmp_path / "db")) as ledger:
        populate(ledger)
        queries = Queries(ledger)
        request = rpc.EventQuery(scope=scope, page_size=3)
        page = queries.page(request, grant)
        assert page.total == 5 and len(page.items) == 3
        request.page_token = page.next_page_token
        assert len(queries.page(request, grant).items) == 2
        with pytest.raises(ConflictError):
            queries.page(request, Grant("other", "f", grant.targets))
        limited = Grant("user", "f", frozenset({("DEVICE", "b")}))
        with pytest.raises(PermissionError):
            queries.page(request, limited)
        with pytest.raises(PermissionError):
            queries.detail(page.items[0].key, limited)
        stats = queries.statistics(rpc.StatisticsQuery(scope=scope, group_by="ALL"), grant)
        bucket = stats.buckets[0]
        assert (
            bucket.numerator,
            bucket.denominator,
            bucket.incomplete,
            bucket.metrics[0].value,
        ) == (2, 4, 1, 0.5)
        groups = queries.statistics(rpc.StatisticsQuery(scope=scope, group_by="OBJECT"), grant)
        assert sorted((b.numerator, b.denominator, b.incomplete) for b in groups.buckets) == [
            (1, 1, 1),
            (1, 3, 0),
        ]
        ledger.review(
            rpc.ReviewRequest(
                key=page.items[0].key,
                request_id="1",
                verdict="FAIL",
                opinion="invalid",
                evidence_refs=["ref"],
            ),
            actor="reviewer",
            adopt=False,
            at=12,
        )
        with pytest.raises(ConflictError):
            queries.page(request, grant)
        scope.target_ids[:] = ["c"]
        stats = queries.statistics(rpc.StatisticsQuery(scope=scope, group_by="ALL"), grant)
        assert stats.buckets[0].exempt == 1
        assert not stats.buckets[0].metrics[0].HasField("value")


@pytest.mark.functional
def test_group_denominators_and_meter_union() -> None:
    from energy_evaluator.domain.services.statistics import Statistics

    stats = Statistics(["duration_s", "violation_energy_kwh", "pass_rate"], "OBJECT")
    for device, verdict, start in (("a", "PASS", 0), ("a", "FAIL", 500), ("b", "INCOMPLETE", 0)):
        stats.observe(
            device,
            start,
            start + 1000,
            "b",
            verdict,
            "rule",
            "continuous",
            "meter",
            [(start, start + 1000, start / 1000, 1 + start / 1000, "m")],
            {},
        )
    stats.finish()
    assert stats.counts == {"a": [1, 2, 0, 0], "b": [0, 0, 1, 0]}
    assert stats.rate(*stats.counts["a"][:2]) == 0.5
    assert stats.rate(*stats.counts["b"][:2]) is None
    assert stats.sums["a", "duration_s"] == 1.5
    assert stats.sums["a", "violation_energy_kwh"] == 1.5
    assert ("b", "violation_energy_kwh") in stats.missing
