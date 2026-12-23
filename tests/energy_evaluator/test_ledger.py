"""真实 SQLite 事务、重启与重复覆盖冲突验证。"""

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path

import pytest

from contracts import energy_evaluator_config_pb2 as cfg
from contracts import energy_evaluator_pb2 as rpc
from energy_evaluator.infrastructure.adapters.outbound.ledger import (
    Checkpoint,
    ConflictError,
    Fact,
    Ledger,
    Snapshot,
)

pytestmark = pytest.mark.module


def test_atomic_recovery(tmp_path: Path) -> None:
    _exercise_replacement(tmp_path, concurrent=False)


def test_concurrent_replacement(tmp_path: Path) -> None:
    _exercise_replacement(tmp_path, concurrent=True)


def _exercise_replacement(tmp_path: Path, *, concurrent: bool) -> None:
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
        with pytest.raises(ValueError, match="重复指标"):
            ledger.commit(
                batch="online",
                farm="f",
                config_hash="h",
                start=0,
                end=10000,
                facts=(fact,),
                checkpoint=cp,
            )
        assert ledger.db.execute("SELECT count(*) FROM ee_checkpoint").fetchone()[0] == 0
        del s.metrics[1]
        (old,) = ledger.commit(
            batch="online",
            farm="f",
            config_hash="h",
            start=0,
            end=10000,
            facts=(fact,),
            checkpoint=cp,
        )
        before = ledger.detail("f", old)
        assert before.command_ids == detail.command_ids and before.summary.metrics == s.metrics

        def replace_result():
            with ledger.write() as db:
                if not db.execute("DELETE FROM ee_event WHERE id=?", (old,)).rowcount:
                    return None
                return Ledger._insert(db, "job", "f", fact, 0, 10000, False)

        with pytest.raises(RuntimeError), ledger.write() as db:
            db.execute("DELETE FROM ee_event")
            raise RuntimeError("interrupted")
        assert ledger.detail("f", old) == before
        if concurrent:
            with ThreadPoolExecutor(max_workers=2) as pool:
                futures = [pool.submit(replace_result) for _ in range(2)]
                results = [f.result() for f in futures]
            assert results.count(None) == 1
            new = next(k for k in results if k)
        else:
            new = replace_result()
        assert old != new and new
        after = ledger.detail("f", new)
        assert after.summary.event_id == before.summary.event_id
        assert after.summary.source == "REPLAY"
        assert after.summary.original_verdict == "FAIL"
    with closing(Ledger(path)) as ledger:
        assert ledger.detail("f", new) == after
        with pytest.raises(KeyError):
            ledger.detail("f", old)
        with pytest.raises(ConflictError):
            ledger.commit(
                batch="online",
                farm="f",
                config_hash="h",
                start=0,
                end=10000,
                facts=(fact,),
                checkpoint=cp,
            )
