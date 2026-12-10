"""TDengine administrator fencing must revoke old rights without granting activation."""

from __future__ import annotations

import pytest

from deployment.infrastructure.tdengine_owner_fence import (
    OwnerFenceError,
    revoke_tdengine_old_writer,
)

pytestmark = [pytest.mark.module, pytest.mark.functional, pytest.mark.safety]


class Admin:
    def __init__(self, *, linger: bool = False, privileged: bool = False) -> None:
        self.linger = linger
        self.privileged = privileged
        self.active = [42, 43]
        self.executed: list[str] = []

    def query(self, sql: str) -> list[tuple[object, ...]]:
        if "information_schema.ins_users" in sql:
            return [("old_writer", int(self.privileged), 0)]
        if "performance_schema.perf_connections" in sql:
            return [(value, "old_writer") for value in self.active]
        raise AssertionError(sql)

    def execute(self, sql: str) -> int:
        self.executed.append(sql)
        if sql.startswith("KILL CONNECTION ") and not self.linger:
            self.active.remove(int(sql.rsplit(" ", 1)[-1]))
        return 0


def test_revokes_old_database_writes_before_killing_sessions() -> None:
    admin = Admin()
    receipt = revoke_tdengine_old_writer(
        admin,
        old_user="old_writer",
        new_user="new_writer",
        databases=("ads_farm_a", "ads_farm_b"),
    )
    assert admin.executed == [
        "REVOKE WRITE ON ads_farm_a.* FROM old_writer",
        "REVOKE WRITE ON ads_farm_b.* FROM old_writer",
        "KILL CONNECTION 42",
        "KILL CONNECTION 43",
    ]
    assert receipt.connections_killed == 2
    assert receipt.old_sessions_remaining == 0
    assert receipt.activation_authorized is False


def test_stale_tdengine_sessions_fail_closed() -> None:
    with pytest.raises(OwnerFenceError, match="sessions remain"):
        revoke_tdengine_old_writer(
            Admin(linger=True),
            old_user="old_writer",
            new_user="new_writer",
            databases=("ads_farm_a",),
        )


@pytest.mark.parametrize(
    ("old_user", "new_user", "databases"),
    [
        ("root", "new_writer", ("ads_farm_a",)),
        ("old_writer", "old_writer", ("ads_farm_a",)),
        ("old_writer; DROP USER root", "new_writer", ("ads_farm_a",)),
        ("old_writer", "new_writer", ("ads_farm_a; DROP DATABASE x",)),
        ("old_writer", "new_writer", ()),
        ("old_writer", "new_writer", ("ads_farm_a", "ads_farm_a")),
    ],
)
def test_invalid_owner_or_database_rejected_without_side_effects(
    old_user: str, new_user: str, databases: tuple[str, ...],
) -> None:
    admin = Admin()
    with pytest.raises(OwnerFenceError):
        revoke_tdengine_old_writer(
            admin, old_user=old_user, new_user=new_user, databases=databases
        )
    assert admin.executed == []


def test_privileged_owner_must_not_be_mistaken_for_fenced() -> None:
    admin = Admin(privileged=True)
    with pytest.raises(OwnerFenceError, match="scoped ordinary user"):
        revoke_tdengine_old_writer(
            admin, old_user="old_writer", new_user="new_writer", databases=("ads_farm_a",)
        )
    assert admin.executed == []
