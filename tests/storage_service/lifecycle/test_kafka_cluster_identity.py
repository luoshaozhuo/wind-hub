"""Fail-closed physical Kafka cluster identity observations."""

from __future__ import annotations

from typing import Any

import pytest

from storage_service.infrastructure import kafka_cluster_identity as identity

pytestmark = [pytest.mark.unit, pytest.mark.functional]


@pytest.mark.asyncio
async def test_equal_cluster_identity_across_disjoint_bootstrap_endpoints(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    observed: list[str] = []

    async def describe(endpoint: str, *, timeout_s: float) -> str:
        observed.append(endpoint)
        assert timeout_s == 10
        return "cluster-identity-01"

    monkeypatch.setattr(identity, "describe_kafka_cluster", describe)
    result = await identity.verify_kafka_bootstrap_cluster(
        ["kafka-a:9092", "kafka-b:9092"]
    )
    assert result == "cluster-identity-01"
    assert observed == ["kafka-a:9092", "kafka-b:9092"]


@pytest.mark.asyncio
async def test_disjoint_bootstrap_endpoints_cannot_conceal_distinct_clusters(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def describe(endpoint: str, *, timeout_s: float) -> str:
        del timeout_s
        return "cluster-A" if endpoint.startswith("a:") else "cluster-B"

    monkeypatch.setattr(identity, "describe_kafka_cluster", describe)
    with pytest.raises(identity.KafkaClusterIdentityError, match="different clusters"):
        await identity.verify_kafka_bootstrap_cluster(["a:9092", "b:9092"])


@pytest.mark.parametrize("endpoints", [[], ["a:9092", "a:9092"]])
@pytest.mark.asyncio
async def test_invalid_bootstrap_inputs_are_rejected(endpoints: list[str]) -> None:
    with pytest.raises(identity.KafkaClusterIdentityError, match="nonempty and unique"):
        await identity.verify_kafka_bootstrap_cluster(endpoints)


@pytest.mark.asyncio
@pytest.mark.parametrize("metadata", [{}, {"cluster_id": None}, {"cluster_id": ""}])
async def test_missing_live_cluster_identity_is_rejected(
    monkeypatch: pytest.MonkeyPatch, metadata: dict[str, Any]
) -> None:
    class Admin:
        def __init__(self, **_kwargs: object) -> None:
            pass

        async def start(self) -> None:
            pass

        async def describe_cluster(self) -> dict[str, Any]:
            return metadata

        async def close(self) -> None:
            pass

    monkeypatch.setattr(identity, "AIOKafkaAdminClient", Admin)
    with pytest.raises(identity.KafkaClusterIdentityError, match="missing or malformed"):
        await identity.describe_kafka_cluster("a:9092")


@pytest.mark.asyncio
async def test_cluster_metadata_failure_does_not_leave_admin_connection_open(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    closed = False

    class Admin:
        def __init__(self, **_kwargs: object) -> None:
            pass

        async def start(self) -> None:
            pass

        async def describe_cluster(self) -> dict[str, Any]:
            raise TimeoutError("real broker did not reply")

        async def close(self) -> None:
            nonlocal closed
            closed = True

    monkeypatch.setattr(identity, "AIOKafkaAdminClient", Admin)
    with pytest.raises(identity.KafkaClusterIdentityError, match="could not be obtained"):
        await identity.describe_kafka_cluster("a:9092")
    assert closed
