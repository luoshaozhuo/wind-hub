"""ADS ProtocolPort 已实现能力的公开契约。"""

from __future__ import annotations

from core.application.protocol_contract import ProtocolCapability
from core.domain import ConnectionEndpoint, PointAccess
from core.infrastructure.protocol.ads import ADSDriver
from tests.core.protocol.conftest import make_point, make_table


def test_ads_capabilities() -> None:
    point = make_point("speed", access=PointAccess.READ, symbol="MAIN.speed", data_type="REAL")
    driver = ADSDriver(
        ConnectionEndpoint("127.0.0.1", 851),
        make_table("ads", point),
        {"target_net_id": "1.2.3.4.5.6"},
    )
    assert driver.capabilities() == frozenset(
        {
            ProtocolCapability.READ,
            ProtocolCapability.READ_MANY,
            ProtocolCapability.WRITE,
            ProtocolCapability.WRITE_MANY,
            ProtocolCapability.SUBSCRIBE,
        }
    )
    assert not driver.is_open()


def test_ads_sqlite_notification_interval_milliseconds_convert_to_seconds() -> None:
    from core.infrastructure.protocol.ads.config import parse_ads_config

    result = parse_ads_config(
        ConnectionEndpoint("127.0.0.1", 851),
        {"notification_interval_ms": 250, "route_auto_add": 1},
    )
    assert result.notification_interval == 0.25
    assert result.route_auto_add is True


def test_ads_rejects_conflicting_interval_units() -> None:
    import pytest

    from core.application.errors import ConfigError
    from core.infrastructure.protocol.ads.config import parse_ads_config

    with pytest.raises(ConfigError, match="conflicting units"):
        parse_ads_config(
            ConnectionEndpoint("127.0.0.1", 851),
            {"notification_interval": 0.2, "notification_interval_ms": 200},
        )
