"""S-3: Gateway delivery targets use Gateway Task ID, not Gateway Service ID."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from configuration_service.infrastructure.persistence.mutations import (
    _validate_cross_resource_contracts,
)


def test_sink_gateway_target_accepts_real_gateway_task_identity(isolated_seed: Path) -> None:
    with closing(sqlite3.connect(isolated_seed)) as db:
        assert db.execute(
            "SELECT 1 FROM inst_sink_ext_gateway e JOIN task_delivery t ON t.sink_id=e.sink_id"
        ).fetchone()
        _validate_cross_resource_contracts(db)


def test_sink_gateway_target_rejects_gateway_service_identity(isolated_seed: Path) -> None:
    with closing(sqlite3.connect(isolated_seed)) as db:
        db.execute(
            "UPDATE inst_sink_ext_gateway SET gateway_id=("
            "SELECT gateway_id FROM task_gateway WHERE id=inst_sink_ext_gateway.gateway_id)"
        )
        with pytest.raises(ValueError, match="Gateway Sink target"):
            _validate_cross_resource_contracts(db)


def test_sink_gateway_target_rejects_cross_farm_task(isolated_seed: Path) -> None:
    with closing(sqlite3.connect(isolated_seed)) as db:
        db.execute("UPDATE serv_gateway SET farm_id='other-farm'")
        with pytest.raises(ValueError, match="Gateway Sink target"):
            _validate_cross_resource_contracts(db)


def test_sink_gateway_target_rejects_unknown_task_identity(isolated_seed: Path) -> None:
    with closing(sqlite3.connect(isolated_seed)) as db:
        db.execute("UPDATE inst_sink_ext_gateway SET gateway_id='unknown-task'")
        with pytest.raises(ValueError, match="Gateway Sink target"):
            _validate_cross_resource_contracts(db)
