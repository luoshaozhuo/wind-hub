"""Control E2E preflight must reject stale live service configurations."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from tests.e2e import test_dcems_control

pytestmark = [pytest.mark.module, pytest.mark.functional, pytest.mark.mock_service]

_HASH = "a" * 64
_STALE = "b" * 64


class Channel:
    def __init__(self, endpoint: str) -> None:
        self.endpoint = endpoint

    def __enter__(self) -> Channel:
        return self

    def __exit__(self, *_args: Any) -> None:
        return None


def _install(
    monkeypatch: pytest.MonkeyPatch,
    responses: dict[str, str],
) -> None:
    monkeypatch.setenv("WIND_HUB_INT_G1_TOKEN", "g" * 40)
    monkeypatch.setenv("WIND_HUB_INT_COMMANDER_TOKEN", "c" * 40)
    monkeypatch.setattr(test_dcems_control.grpc, "insecure_channel", Channel)

    class CommonStub:
        def __init__(self, channel: Channel) -> None:
            self.endpoint = channel.endpoint

        def GetConfig(self, *_args: Any, **_kwargs: Any) -> SimpleNamespace:  # noqa: N802
            return SimpleNamespace(config_hash=responses[self.endpoint])

    monkeypatch.setattr(test_dcems_control.common_rpc, "CommonServiceStub", CommonStub)


def _roles() -> tuple[dict[str, str], dict[str, str]]:
    return (
        {"endpoint": "127.0.0.1:50073", "token_env": "WIND_HUB_INT_G1_TOKEN"},
        {"endpoint": "127.0.0.1:50052", "token_env": "WIND_HUB_INT_COMMANDER_TOKEN"},
    )


def test_both_services_must_match_signed_config(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _install(
        monkeypatch,
        {"127.0.0.1:50073": _HASH, "127.0.0.1:50052": _HASH},
    )
    test_dcems_control._require_active_control_hash(_HASH, *_roles())


@pytest.mark.parametrize("stale_role", ("127.0.0.1:50073", "127.0.0.1:50052"))
def test_stale_gateway_or_commander_blocks_control(
    monkeypatch: pytest.MonkeyPatch, stale_role: str
) -> None:
    observations = {"127.0.0.1:50073": _HASH, "127.0.0.1:50052": _HASH}
    observations[stale_role] = _STALE
    _install(monkeypatch, observations)
    with pytest.raises(AssertionError, match="active config_hash differs"):
        test_dcems_control._require_active_control_hash(_HASH, *_roles())
