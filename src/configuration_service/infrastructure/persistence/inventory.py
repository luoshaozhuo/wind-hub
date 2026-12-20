"""Check the required deployment inventory before consuming runtime endpoints."""

from __future__ import annotations

import sqlite3

_TABLES = {"inst_server", "inst_server_farm", "inst_infrastructure", "inst_dependency"}
_VIEWS = {"infrastructure_endpoint", "infrastructure_conflict"}


def validate_infrastructure(db: sqlite3.Connection) -> None:
    """Require the complete deployment inventory, even when empty."""
    objects = {
        (row[0], row[1])
        for row in db.execute("SELECT type, name FROM sqlite_schema WHERE type IN ('table','view')")
    }
    required = {("table", name) for name in _TABLES} | {("view", name) for name in _VIEWS}
    if not required.issubset(objects):
        raise ValueError("incomplete deployment inventory")
    if db.execute("SELECT 1 FROM infrastructure_conflict LIMIT 1").fetchone():
        raise ValueError("module endpoint conflicts with its infrastructure binding")
    if db.execute(
        """SELECT 1 FROM inst_infrastructure i LEFT JOIN inst_server s ON i.server_id=s.id
           WHERE s.id IS NULL OR i.managed > s.managed LIMIT 1"""
    ).fetchone():
        raise ValueError("missing or unmanaged infrastructure host")
