"""隔离 TwinCAT 实机的只读验收，现场需预先确认路由和 REAL 测点。"""

from __future__ import annotations

import math
import os

import pytest

from core.application.protocol_contract import Quality
from core.application.settings import ADSLocalConfig
from core.domain import ConnectionEndpoint, PointAccess
from core.infrastructure.protocol.ads import ADSDriver
from tests.core.protocol.conftest import make_point, make_table
from tests.support.env import ads_config_from_env

pytestmark = [pytest.mark.module, pytest.mark.functional, pytest.mark.hardware]


async def test_twincat_read_real_symbol() -> None:
    """仅在操作员明确启用时，使用生产驱动读回指定实机测点。"""
    if os.environ.get("WIND_HUB_ENABLE_ADS_HARDWARE") != "1":
        pytest.skip("HARDWARE_NOT_RUN: isolated ADS hardware run not enabled")
    config = ads_config_from_env()
    if not config or not all(config[key] for key in ("read_symbol", "local_net_id", "local_ip")):
        pytest.fail("BLOCKED: missing ADS target, REAL symbol or local AMS identity", pytrace=False)
    point = make_point(
        "measured", access=PointAccess.READ, symbol=str(config["read_symbol"]), data_type="REAL"
    )
    driver = ADSDriver(
        ConnectionEndpoint(str(config["host"]), int(str(config["port"]))),
        make_table("ads", point),
        {"target_net_id": str(config["net_id"]), "route_auto_add": False},
    )
    await ADSDriver.initialize_local(
        ADSLocalConfig(str(config["local_net_id"]), str(config["local_ip"]))
    )
    try:
        await driver.connect()
        sample = (await driver.read_one("measured")).diagnostic("measured")
        assert sample.point_id == "measured"
        assert sample.quality is Quality.GOOD
        assert isinstance(sample.value, float) and math.isfinite(sample.value)
        assert sample.raw_payload is not None and len(sample.raw_payload) == 4
    finally:
        try:
            await driver.close()
        finally:
            await ADSDriver.close_local()
