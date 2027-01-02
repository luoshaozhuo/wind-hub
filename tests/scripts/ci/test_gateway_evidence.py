"""隔离厂商网络的原始帧及业务证据核对。"""

from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from tests.e2e.test_control_safety import _paused_writes
from tests.support.gateway_trace import gateway_frames, live_reads

pytestmark = [pytest.mark.unit, pytest.mark.functional]


def test_correlate_read_and_paused_write(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WIND_HUB_G1_TRACE_DIR", str(tmp_path))
    config = {
        "business_project": "test",
        "dcems": {
            "plant_ip": "a",
            "device_id": "d10001",
            "measurement_point_id": "emsPowAct",
            "source_device_id": "t",
            "source_point_id": "p",
        },
    }
    path = tmp_path / "test-gateway_g1.trace"
    sent = "1000000000 0 a b 101 15021 100 24 0001000000060103a2250002\n"
    read = "1050000000 1 b a 15021 101 200 24 00010000000701030443c80000\n"
    write = "1100000000 2 a b 101 15021 112 24 00020000000b0110a25500020443d48000\n"
    path.write_text(
        sent
        + read.replace("00010000", "00030000")
        + read
        + write
        + write
        + write.replace("a b", "c b")
        + write[:20]
    )
    rows = gateway_frames(config)
    assert len(rows) == 2 and rows[0]["value"] == 400000
    now = datetime.fromtimestamp(1, UTC)
    assert (
        _paused_writes(
            rows, {"value": 425, "vendor_register": 41557}, now, now + timedelta(seconds=1)
        )
        == 1
    )
    point: dict[str, Any] = {
        "device_id": "t",
        "point_id": "p",
        "quality": "GOOD",
        "value": 400000,
        "time": now,
    }
    assert live_reads(config, [point], now, now + timedelta(seconds=1))[0]["time"] == now
    for override in ({"quality": "BAD"}, {"value": 450000}, {"time": now - timedelta(seconds=1)}):
        with pytest.raises(AssertionError, match="not matched"):
            live_reads(
                config,
                [{**point, **override}],
                now - timedelta(seconds=1),
                now + timedelta(seconds=1),
            )
    error = read.replace("00010000000701030443c80000", "000200000003018302")
    path.write_text(sent + read + sent.replace("00010000", "00020000") + error)
    with pytest.raises(AssertionError, match="invalid FC03"):
        live_reads(config, [point], now, now + timedelta(seconds=1))
    path.write_text(sent + read.replace("00010000", "00030000"))
    with pytest.raises(AssertionError, match="BLOCKED"):
        live_reads(config, [point], now, now + timedelta(seconds=1))
