"""S-3 release seed: Gateway Sink targets must reference existing Gateway Tasks."""

from __future__ import annotations

import sqlite3
from pathlib import Path


def test_shipped_sink_gateway_targets_resolve_to_task_and_farm() -> None:
    seed = Path(__file__).resolve().parents[3] / "deploy" / "windhub_configuration.sqlite3"
    assert seed.is_file(), "release Configuration SQLite seed is missing"
    with sqlite3.connect(f"file:{seed}?mode=ro", uri=True) as database:
        invalid = database.execute(
            """
            SELECT e.sink_id, e.gateway_id
            FROM inst_sink_ext_gateway e
            LEFT JOIN task_gateway t ON t.id=e.gateway_id
            LEFT JOIN serv_gateway g ON g.id=t.gateway_id
            WHERE t.id IS NULL OR g.id IS NULL
            """
        ).fetchall()
        assert not invalid, f"release seed has non-task gateway references: {invalid}"

        invalid_farms = database.execute(
            """
            SELECT d.id, e.gateway_id
            FROM task_delivery d
            JOIN serv_sink s ON s.id=d.sink_service_id
            JOIN inst_sink_ext_gateway e ON e.sink_id=d.sink_id
            JOIN task_gateway t ON t.id=e.gateway_id
            JOIN serv_gateway g ON g.id=t.gateway_id
            WHERE s.farm_id<>g.farm_id
            """
        ).fetchall()
        assert (
            not invalid_farms
        ), f"release seed has cross-farm Sink/Gateway targets: {invalid_farms}"
