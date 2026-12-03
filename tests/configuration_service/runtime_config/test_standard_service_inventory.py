"""The one release seed must supply the same service IDs as the one Compose."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

pytestmark = [pytest.mark.module, pytest.mark.functional]

_ROOT = Path(__file__).resolve().parents[3]
_SEED = _ROOT / "deploy" / "windhub_configuration.sqlite3"
_ENV = _ROOT / "deploy" / "env.example"
_SERVICE_TARGETS = (
    ("COLLECTOR_RT_ID", "serv_collector"),
    ("COLLECTOR_REL_ID", "serv_collector"),
    ("SINK_ID", "serv_sink"),
    ("STORAGE_ID", "serv_storage"),
    ("COMMANDER_ID", "serv_commander"),
    ("G1_SERVICE_ID", "serv_gateway"),
    ("G2_SERVICE_ID", "serv_gateway"),
    ("DG_ID", "serv_data_generator"),
)


def test_standard_seed_contains_each_compose_business_service() -> None:
    """A default Compose service must never reference an absent Configuration ID."""
    values = dict(
        line.split("=", 1)
        for line in _ENV.read_text(encoding="utf-8").splitlines()
        if line and not line.startswith("#") and "=" in line
    )
    with sqlite3.connect(f"file:{_SEED}?mode=ro&immutable=1", uri=True) as db:
        missing = [
            (key, value, table)
            for key, table in _SERVICE_TARGETS
            if (value := values.get(key, ""))
            and not db.execute(f"SELECT 1 FROM {table} WHERE id=? LIMIT 1", (value,)).fetchone()
        ]
    assert not missing, (
        "Standard Seed/Compose service identities differ; "
        "fix source SQLite, never add per-test service aliases: "
        f"{missing}"
    )


def test_standard_service_ids_are_unique_across_business_roles() -> None:
    values = dict(
        line.split("=", 1)
        for line in _ENV.read_text(encoding="utf-8").splitlines()
        if line and not line.startswith("#") and "=" in line
    )
    identities = [values[key] for key, _ in _SERVICE_TARGETS]
    assert all(identities) and len(set(identities)) == len(identities)
