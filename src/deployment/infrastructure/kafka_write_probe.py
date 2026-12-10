"""Isolated negative Kafka producer probe for broker-side owner revocation.

Only use an isolated test topic with explicit operator authorization. A
misconfigured broker may accept the probe record; never probe production
topics or use network failures as evidence of a successful fence.
"""

from __future__ import annotations

import asyncio
from importlib import import_module
from typing import Any


class KafkaWriteProbeError(RuntimeError):
    """Old Kafka producer was not conclusively rejected by topic authorization."""


async def probe_old_kafka_writer_denied(
    *,
    bootstrap_servers: tuple[str, ...],
    isolated_topic: str,
    username: str,
    password: str,
    timeout_s: float = 10,
) -> None:
    """Require an actual TopicAuthorizationFailedError from a live Broker.

    The isolated topic must have the same DENY policy as real historical
    topics. A successful write is a hard failure, never a positive probe.
    """
    if (
        not bootstrap_servers
        or not isolated_topic.startswith("windhub-fence-test-")
        or not isolated_topic.replace("-", "").replace("_", "").isalnum()
        or not username
        or not password
        or not 0 < timeout_s <= 30
    ):
        raise KafkaWriteProbeError("isolated Kafka probe configuration is invalid")
    module = import_module("aiokafka")
    errors = import_module("aiokafka.errors")
    producer: Any = module.AIOKafkaProducer(
        bootstrap_servers=list(bootstrap_servers),
        security_protocol="SASL_SSL",
        sasl_mechanism="PLAIN",
        sasl_plain_username=username,
        sasl_plain_password=password,
        request_timeout_ms=int(timeout_s * 1000),
        max_request_size=1024,
    )
    try:
        async with asyncio.timeout(timeout_s):
            await producer.start()
            try:
                await producer.send_and_wait(isolated_topic, b"fence-test", key=b"old-owner")
            except errors.TopicAuthorizationFailedError:
                return
            except Exception as exc:
                raise KafkaWriteProbeError(
                    "Kafka old-owner probe failed without an authorization rejection"
                ) from exc
            raise KafkaWriteProbeError("old Kafka writer can still produce")
    except KafkaWriteProbeError:
        raise
    except Exception as exc:
        raise KafkaWriteProbeError("Kafka broker did not prove old-writer denial") from exc
    finally:
        await producer.stop()
