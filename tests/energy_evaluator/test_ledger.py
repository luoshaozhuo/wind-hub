"""真实 SQLite 事务、重启与复核冲突验证。"""

import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from threading import Barrier
from unittest.mock import patch

import pytest

from contracts import energy_evaluator_config_pb2 as cfg
from contracts import energy_evaluator_pb2 as rpc
from energy_evaluator.infrastructure.adapters.outbound import ledger as backend
from energy_evaluator.infrastructure.adapters.outbound.ledger import (
    Checkpoint,
    ConflictError,
    Fact,
    Ledger,
    Snapshot,
)

pytestmark = pytest.mark.module


def test_atomic_recovery(tmp_path: Path) -> None:
    _exercise_review(tmp_path, concurrent=False)


def test_concurrent_review(tmp_path: Path) -> None:
    _exercise_review(tmp_path, concurrent=True)


def _exercise_review(tmp_path: Path, *, concurrent: bool) -> None:
    path = tmp_path / "result.db"
    task = cfg.EvaluationTask(id="t", rule_id="r")
    task.options.target_ids.append("f")
    task.options.target_scope = "farm"
    snap = Snapshot(cfg.Basis(id="b", farm_id="f"), cfg.Rule(id="r", basis_id="b"), task, "v1")
    detail = rpc.EventDetail(evidence_refs=["doc"], command_ids=["a", "b"])
    s = detail.summary
    s.key.farm_id = "f"
    s.target_id = "f"
    s.target_scope = "FARM"
    s.event_type = "AGC"
    s.original_verdict = "FAIL"
    s.window.start.FromMilliseconds(1)
    s.window.end.FromMilliseconds(10)
    s.metrics.add(name="time", reason="timeout", threshold=0).observed_at.FromMilliseconds(10)
    fact = Fact(snap, "trigger", detail)
    cp = Checkpoint("cluster/topic/group", 0, None, 3, 10)
    with closing(Ledger(path)) as ledger:
        with pytest.raises(BlockingIOError):
            Ledger(path)
        s.metrics.add().CopyFrom(s.metrics[0])
        with pytest.raises(sqlite3.IntegrityError):
            ledger.commit(
                batch="online",
                farm="f",
                config_hash="h",
                start=0,
                end=10,
                facts=(fact,),
                checkpoint=cp,
            )
        assert ledger.db.execute("SELECT count(*) FROM ee_checkpoint").fetchone()[0] == 0
        del s.metrics[1]
        (old,) = ledger.commit(
            batch="online", farm="f", config_hash="h", start=0, end=10, facts=(fact,), checkpoint=cp
        )
        with ledger.write() as db:
            db.execute("""INSERT INTO ee_batch VALUES
                ('rerun','f','REPLAY',0,10,'RUNNING',NULL,'h','tester','start')""")
        (new,) = ledger.commit(
            batch="rerun",
            farm="f",
            config_hash="h",
            start=0,
            end=10,
            facts=(fact,),
            checkpoint=None,
        )
        assert old != new
        before = ledger.detail("f", new)
        assert before.summary.event_id == ledger.detail("f", old).summary.event_id
        assert before.summary.metrics == s.metrics
        assert before.command_ids == detail.command_ids
        assert ledger.db.execute("SELECT result_id FROM ee_selection").fetchone()[0] == old
        req = rpc.ReviewRequest(
            request_id="1",
            key=before.summary.key,
            opinion="review",
            evidence_refs=["doc"],
            verdict="PASS",
            expected_selected_result_id=old,
        )
        with pytest.raises(PermissionError):
            ledger.review(req, actor="reviewer", adopt=False, at=11)
        if concurrent:
            encode = backend.encode

            def fail_review(value, *args, **kwargs):
                if isinstance(value, rpc.ReviewRecord):
                    raise ValueError("review serialization")
                return encode(value, *args, **kwargs)

            with (
                patch.object(backend, "encode", fail_review),
                pytest.raises(ValueError, match="review serialization"),
            ):
                ledger.review(req, actor="reviewer", adopt=True, at=11)
            assert not ledger.detail("f", new).reviews
            assert ledger.db.execute("SELECT result_id FROM ee_selection").fetchone()[0] == old
            start = Barrier(2, timeout=5)
            payload = req.SerializeToString()

            def submit(identifier: str):
                request = rpc.ReviewRequest.FromString(payload)
                request.request_id = identifier
                start.wait()
                try:
                    return ledger.review(request, actor="reviewer", adopt=True, at=11)
                except ConflictError:
                    return None

            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(submit, ["1", "competing"]))
            assert results.count(None) == 1
            assert len(ledger.detail("f", new).reviews) == 1
            req.request_id = "competing" if results[0] is None else "1"
            with pytest.raises(PermissionError):
                ledger.review(req, actor="reviewer", adopt=False, at=12)
        reply = ledger.review(req, actor="reviewer", adopt=True, at=11)
        if concurrent:
            assert reply in results
        after = ledger.detail("f", new)
        assert after.summary.effective_verdict == "PASS"
        assert after.summary.original_verdict == "FAIL"
        assert after.reviews[0] == reply
    with closing(Ledger(path)) as ledger:
        assert ledger.detail("f", new) == after
        assert ledger.review(req, actor="reviewer", adopt=True, at=12) == reply
        assert ledger.db.execute("SELECT result_id FROM ee_selection").fetchone()[0] == new
        req.request_id = "2"
        with pytest.raises(ConflictError):
            ledger.review(req, actor="reviewer", adopt=True, at=13)
        req.previous_review_id = reply.review_id
        with pytest.raises(ConflictError):
            ledger.review(req, actor="reviewer", adopt=True, at=14)
        assert ledger.detail("f", new) == after
        with pytest.raises(KeyError):
            ledger.detail("other", new)
