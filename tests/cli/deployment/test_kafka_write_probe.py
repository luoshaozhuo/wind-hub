"""Authorization errors prove isolation; timeouts and successful writes do not."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from deployment.infrastructure import kafka_write_probe as probe

pytestmark = [pytest.mark.module, pytest.mark.functional, pytest.mark.safety]


class AuthorizationDenied(Exception):
    pass


@pytest.mark.asyncio
@pytest.mark.parametrize("outcome", ["denied", "allowed", "timeout"])
async def test_negative_probe_never_misreports_access_or_timeout(
    monkeypatch: pytest.MonkeyPatch, outcome: str,
) -> None:
    import importlib

    closed = False

    class Producer:
        def __init__(self, **_kwargs: object) -> None:
            pass

        async def start(self) -> None:
            pass

        async def send_and_wait(self, *_args: object, **_kwargs: object) -> None:
            if outcome == "denied":
                raise AuthorizationDenied()
            if outcome == "timeout":
                raise TimeoutError()

        async def stop(self) -> None:
            nonlocal closed
            closed = True

    real_import = importlib.import_module

    def loader(name: str) -> object:
        if name == "aiokafka":
            return SimpleNamespace(AIOKafkaProducer=Producer)
        if name == "aiokafka.errors":
            return SimpleNamespace(TopicAuthorizationFailedError=AuthorizationDenied)
        return real_import(name)

    monkeypatch.setattr(probe, "import_module", loader)
    args = {
        "bootstrap_servers": ("kafka:9092",),
        "isolated_topic": "windhub-fence-test-001",
        "username": "oldowner",
        "password": "secret",
    }
    if outcome == "denied":
        await probe.probe_old_kafka_writer_denied(**args)
    else:
        with pytest.raises(probe.KafkaWriteProbeError):
            await probe.probe_old_kafka_writer_denied(**args)
    assert closed


@pytest.mark.asyncio
async def test_probe_refuses_production_topic() -> None:
    with pytest.raises(probe.KafkaWriteProbeError, match="isolated"):
        await probe.probe_old_kafka_writer_denied(
            bootstrap_servers=("kafka:9092",),
            isolated_topic="windhub-history",
            username="oldowner",
            password="secret",
        )
