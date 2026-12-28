"""在真实子进程内打断 SQLite 事务，再从同一时段恢复。"""

import multiprocessing
import os
from contextlib import closing
from pathlib import Path
from unittest.mock import Mock

import pytest

from energy_evaluator.infrastructure.adapters.outbound.ledger import Ledger
from tests.energy_evaluator.test_storage_scan import data, dev, setup, source


def _publish(ledger: Ledger) -> None:
    history = Mock()
    history.measurements.return_value = list(data((610,)))
    scanner, binding = setup(ledger, history)
    job = scanner.schedule(binding, source, dev, 181000000)[0]
    assert scanner.run(job, 181000000)


def _interrupt(path: Path, cut: str) -> None:
    ledger = Ledger(path)
    if cut == "before":
        ledger.db.create_function("interrupt_scan", 0, lambda: os._exit(71))
        ledger.db.execute(
            "CREATE TEMP TRIGGER cut AFTER INSERT ON ee_event " "BEGIN SELECT interrupt_scan(); END"
        )
    _publish(ledger)
    os._exit(72)


@pytest.mark.module
@pytest.mark.parametrize("cut", ["before", "after"])
def test_transaction_exit(tmp_path: Path, cut: str) -> None:
    path = tmp_path / "result.db"
    child = multiprocessing.get_context("spawn").Process(target=_interrupt, args=(path, cut))
    child.start()
    child.join(15)
    if child.is_alive():
        child.terminate()
        child.join()
        pytest.fail("子进程未触达退出切点")
    assert child.exitcode == (71 if cut == "before" else 72)
    with closing(Ledger(path)) as ledger:

        def counts():
            return tuple(
                ledger.db.execute(
                    "SELECT (SELECT count(*) FROM ee_event),(SELECT count(*) FROM ee_coverage)"
                ).fetchone()
            )

        assert counts() == ((0, 0) if cut == "before" else (1, 1))
        if cut == "before":
            _publish(ledger)
        assert counts() == (1, 1)
        assert ledger.db.execute("SELECT events FROM ee_coverage").fetchone()[0] == 1
