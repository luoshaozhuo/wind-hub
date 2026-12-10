"""Real isolated Kafka old-owner authorization proof, never production-topic I/O."""

from __future__ import annotations

import os

import pytest

from deployment.infrastructure.kafka_write_probe import probe_old_kafka_writer_denied

pytestmark = [
    pytest.mark.module,
    pytest.mark.functional,
    pytest.mark.real_service,
    pytest.mark.kafka,
    pytest.mark.safety,
]


@pytest.mark.asyncio
async def test_old_kafka_principal_is_physically_rejected_by_broker() -> None:
    """Run only against an explicitly authorized isolated ACL-enabled Kafka cluster."""
    if os.environ.get("WIND_HUB_FENCE_TEST_ISOLATED") != "1":
        pytest.skip("BLOCKED: isolated Kafka old-owner fence test not authorized")
    endpoint = os.environ.get("WIND_HUB_FENCE_KAFKA_BOOTSTRAP", "")
    topic = os.environ.get("WIND_HUB_FENCE_KAFKA_TEST_TOPIC", "")
    username = os.environ.get("WIND_HUB_FENCE_KAFKA_OLD_USER", "")
    password = os.environ.get("WIND_HUB_FENCE_KAFKA_OLD_PASSWORD", "")
    if not all((endpoint, topic, username, password)):
        pytest.skip("BLOCKED: old Kafka principal and isolated test Topic are required")
    assert topic.startswith("windhub-fence-test-")
    await probe_old_kafka_writer_denied(
        bootstrap_servers=(endpoint,),
        isolated_topic=topic,
        username=username,
        password=password,
    )
