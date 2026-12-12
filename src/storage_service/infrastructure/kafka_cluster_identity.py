"""Resolve physical Kafka cluster identity from each bootstrap endpoint.

A matching Cluster ID is an identity observation, never a producer or TDengine
writer fence. Unknown metadata and inconsistent endpoints fail closed.
"""

from __future__ import annotations

import asyncio
import re
from collections.abc import Sequence
from typing import Any

from aiokafka.admin import AIOKafkaAdminClient
from aiokafka.errors import KafkaError


class KafkaClusterIdentityError(ValueError):
    """Kafka bootstrap endpoints do not prove one stable physical cluster."""


_CLUSTER_ID = re.compile(r"^[A-Za-z0-9_-]{8,128}$")


async def describe_kafka_cluster(bootstrap: str, *, timeout_s: float = 10.0) -> str:
    """Query one actual bootstrap endpoint; do not infer identity from its hostname."""
    if not bootstrap or "," in bootstrap or not 0 < timeout_s <= 120:
        raise KafkaClusterIdentityError("one Kafka broker endpoint and bounded timeout required")
    admin = AIOKafkaAdminClient(
        bootstrap_servers=bootstrap,
        request_timeout_ms=int(timeout_s * 1000),
    )
    try:
        async with asyncio.timeout(timeout_s):
            await admin.start()
            metadata: dict[str, Any] = await admin.describe_cluster()
    except (OSError, TimeoutError, ValueError, KafkaError) as exc:
        raise KafkaClusterIdentityError("Kafka cluster identity could not be obtained") from exc
    finally:
        await admin.close()
    cluster_id = metadata.get("cluster_id")
    if not isinstance(cluster_id, str) or _CLUSTER_ID.fullmatch(cluster_id) is None:
        raise KafkaClusterIdentityError("Kafka cluster identity missing or malformed")
    return cluster_id


async def verify_kafka_bootstrap_cluster(
    bootstrap_endpoints: Sequence[str],
    *,
    timeout_s: float = 10.0,
) -> str:
    """Verify all endpoints independently resolve to the same cluster ID."""
    if not bootstrap_endpoints or len(set(bootstrap_endpoints)) != len(bootstrap_endpoints):
        raise KafkaClusterIdentityError("Kafka bootstrap endpoints must be nonempty and unique")
    cluster_id: str | None = None
    for endpoint in bootstrap_endpoints:
        observed = await describe_kafka_cluster(endpoint, timeout_s=timeout_s)
        if cluster_id is not None and observed != cluster_id:
            raise KafkaClusterIdentityError(
                "Kafka bootstrap endpoints belong to different clusters"
            )
        cluster_id = observed
    assert cluster_id is not None
    return cluster_id
