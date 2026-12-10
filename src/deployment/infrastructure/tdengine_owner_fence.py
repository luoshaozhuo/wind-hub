"""Administrative TDengine writer revocation during a controlled host cutover.

This is one necessary physical barrier, not proof of cross-host ownership.
The caller must independently prove that the old user cannot write again and
that Kafka has independently fenced its old producer. Never grant access here.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Protocol

_IDENTIFIER = re.compile(r"[a-z][a-z0-9_]{0,63}\\Z")


class OwnerFenceError(RuntimeError):
    """Old TDengine writer access cannot be conclusively revoked."""


class AdminConnection(Protocol):
    def execute(self, sql: str) -> int: ...
    def query(self, sql: str) -> Any: ...


@dataclass(frozen=True, slots=True)
class RevocationResult:
    old_user: str
    databases: tuple[str, ...]
    connections_killed: int
    old_sessions_remaining: int
    activation_authorized: bool = False


def _identifier(value: str) -> str:
    if not isinstance(value, str) or _IDENTIFIER.fullmatch(value) is None:
        raise OwnerFenceError("invalid TDengine identifier")
    return value


def revoke_tdengine_old_writer(
    administrator: AdminConnection,
    *,
    old_user: str,
    new_user: str,
    databases: tuple[str, ...],
) -> RevocationResult:
    """Revoke every declared database WRITE and terminate all old sessions.

    Run only against the trusted TDengine administrator endpoint. A successful
    result is strictly provisional: it never authorizes a new owner to start.
    No old-user password or production table mutation is required here.
    """
    old_user = _identifier(old_user)
    new_user = _identifier(new_user)
    if old_user in {"root", "administrator"} or old_user == new_user:
        raise OwnerFenceError("old owner must be a distinct non-administrator account")
    if not databases or len(set(databases)) != len(databases):
        raise OwnerFenceError("all protected TDengine databases must be explicit and unique")
    names = tuple(_identifier(db) for db in databases)

    try:
        # A superuser or CREATEDB account can bypass a database-specific
        # revocation and therefore cannot be treated as a fenced data owner.
        users = [
            tuple(row)
            for row in administrator.query(
                "SELECT name, `super`, createdb FROM information_schema.ins_users"
            )
        ]
        record = [row for row in users if row[0] == old_user]
        if len(record) != 1 or record[0][1] != 0 or record[0][2] != 0:
            raise OwnerFenceError("old TDengine owner is not a scoped ordinary user")
        for database in names:
            administrator.execute(f"REVOKE WRITE ON {database}.* FROM {old_user}")

        def sessions() -> list[int]:
            result: list[int] = []
            for row in administrator.query(
                "SELECT conn_id, `user` FROM performance_schema.perf_connections"
            ):
                connection_id, username = tuple(row)[:2]
                if username == old_user:
                    if type(connection_id) is not int or connection_id <= 0:
                        raise OwnerFenceError("TDengine reported invalid old-owner session")
                    result.append(connection_id)
            return result

        active = sessions()
        for connection_id in active:
            administrator.execute(f"KILL CONNECTION {connection_id}")
        remaining = sessions()
        if remaining:
            raise OwnerFenceError("old TDengine owner sessions remain after revocation")
    except OwnerFenceError:
        raise
    except Exception as exc:
        raise OwnerFenceError("TDengine physical revocation could not be verified") from exc

    return RevocationResult(
        old_user=old_user,
        databases=names,
        connections_killed=len(active),
        old_sessions_remaining=0,
    )
