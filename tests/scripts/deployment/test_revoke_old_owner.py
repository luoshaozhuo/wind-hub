"""Physical cutover operator workflow never silently activates a new owner."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from scripts.deployment import revoke_old_owner as revoke_module

pytestmark = [pytest.mark.module, pytest.mark.functional, pytest.mark.safety]


@pytest.mark.asyncio
async def test_cutover_revokes_kafka_before_tdengine_without_activating(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    order: list[str] = []
    async def cluster(brokers: tuple[str, ...]) -> str:
        order.append("cluster")
        assert brokers == ("kafka:9092",)
        return "cluster-test-01"

    def kafka(**kwargs: object) -> object:
        order.append("kafka")
        return SimpleNamespace(principal="old_writer", topics=("history",))

    def td(_admin: object, **kwargs: object) -> object:
        order.append("tdengine")
        return SimpleNamespace(old_user="old_writer", databases=("ads_farm_a",), connections_killed=2)

    class Connection:
        def close(self) -> None:
            order.append("close")

    class Taos:
        @staticmethod
        def connect(**_kwargs: object) -> Connection:
            order.append("connect")
            return Connection()

    monkeypatch.setattr(revoke_module, "verify_kafka_bootstrap_cluster", cluster)
    monkeypatch.setattr(revoke_module, "deny_old_kafka_writer", kafka)
    monkeypatch.setattr(revoke_module, "revoke_tdengine_old_writer", td)
    monkeypatch.setattr("importlib.import_module", lambda _name: Taos)
    result = await revoke_module.revoke(
        kafka_brokers=("kafka:9092",),
        kafka_cli=tmp_path / "kafka-acls",
        kafka_admin_properties=tmp_path / "admin",
        kafka_old_principal="old_writer",
        kafka_topics=("history",),
        tdengine_host="127.0.0.1",
        tdengine_port=6041,
        tdengine_admin_user="root",
        tdengine_admin_password="secret",
        tdengine_old_user="old_writer",
        tdengine_new_user="new_writer",
        tdengine_databases=("ads_farm_a",),
    )
    assert order == ["cluster", "kafka", "connect", "tdengine", "close"]
    assert result["activation_authorized"] is False
    assert result["old_owner_write_probe_verified"] is False
    assert result["cross_host_owner_authority_verified"] is False


@pytest.mark.asyncio
async def test_kafka_refusal_prevents_tdengine_action(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path,
) -> None:
    async def cluster(_brokers: tuple[str, ...]) -> str:
        return "cluster-test-01"

    def rejected(**_kwargs: object) -> None:
        raise RuntimeError("broker ACL disabled")

    monkeypatch.setattr(revoke_module, "verify_kafka_bootstrap_cluster", cluster)
    monkeypatch.setattr(revoke_module, "deny_old_kafka_writer", rejected)
    with pytest.raises(RuntimeError, match="broker ACL disabled"):
        await revoke_module.revoke(
            kafka_brokers=("kafka:9092",),
            kafka_cli=tmp_path / "kafka-acls",
            kafka_admin_properties=tmp_path / "admin",
            kafka_old_principal="old_writer",
            kafka_topics=("history",),
            tdengine_host="127.0.0.1",
            tdengine_port=6041,
            tdengine_admin_user="root",
            tdengine_admin_password="secret",
            tdengine_old_user="old_writer",
            tdengine_new_user="new_writer",
            tdengine_databases=("ads_farm_a",),
        )


@pytest.mark.asyncio
async def test_authority_reservation_precedes_every_physical_change(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from deployment.infrastructure.owner_authority import OwnerReservation

    operations: list[str] = []

    class Authority:
        async def reserve(self, **_kwargs: object) -> OwnerReservation:
            operations.append("reserve")
            return OwnerReservation(
                "storage-main", "authority-01", "host-a", "host-b", "ticket-01", 24
            )

    async def physical(**_kwargs: object) -> dict[str, object]:
        operations.append("physical")
        return {"result": "PHYSICAL_REVOCATION_PRELIMINARY"}

    monkeypatch.setattr(revoke_module, "revoke", physical)
    result = await revoke_module.reserve_and_revoke(
        Authority(),
        service_id="storage-main",
        previous_owner="host-a",
        next_owner="host-b",
        physical_options={},
    )
    assert operations == ["reserve", "physical"]
    assert result["pending_revision"] == 24
    assert result["activation_authorized"] is False


@pytest.mark.asyncio
async def test_partial_physical_failure_never_aborts_owner_reservation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from deployment.infrastructure.owner_authority import OwnerReservation

    class Authority:
        aborted = False

        async def reserve(self, **_kwargs: object) -> OwnerReservation:
            return OwnerReservation(
                "storage-main", "authority-01", "host-a", "host-b", "ticket-01", 24
            )

        async def abort(self, _reservation: OwnerReservation) -> None:
            self.aborted = True

    async def fail(**_kwargs: object) -> None:
        raise RuntimeError("TDengine privilege revocation is ambiguous")

    authority = Authority()
    monkeypatch.setattr(revoke_module, "revoke", fail)
    with pytest.raises(RuntimeError, match="ambiguous"):
        await revoke_module.reserve_and_revoke(
            authority,
            service_id="storage-main",
            previous_owner="host-a",
            next_owner="host-b",
            physical_options={},
        )
    assert authority.aborted is False
