"""T05 station aggregation contract: ten current WTGs, fail closed on stale."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from contracts.scalar_codec import encode_scalar
from tests.third_party.dc_ems.t05_station_aggregator import sum_current_turbines

pytestmark = pytest.mark.unit


class _FakeReader:
    def __init__(self, *, stale_device: int | None = None) -> None:
        self.device_ids: list[str] = []
        self.stale_device = stale_device

    def ReadVariables(self, request: Any, **_kwargs: Any) -> Any:  # noqa: N802 - gRPC method name
        self.device_ids.append(request.gateway_id)
        index = int(request.gateway_id[-2:])
        values = [
            SimpleNamespace(
                point_id=point,
                quality="GOOD",
                freshness="STALE" if self.stale_device == index else "CURRENT",
                value=encode_scalar(float(index * scale)),
            )
            for point, scale in (
                ("sim_active_power", 10000),
                ("sim_reactive_power", 2000),
            )
        ]
        return SimpleNamespace(values=values)


def test_station_totals_use_all_ten_current_turbines() -> None:
    reader = _FakeReader()
    active, reactive = sum_current_turbines(reader, ())
    assert active == 550000.0
    assert reactive == 110000.0
    assert reader.device_ids == [f"dcems-target-{i:02d}" for i in range(1, 11)]


def test_stale_device_blocks_station_total_publish() -> None:
    reader = _FakeReader(stale_device=5)
    with pytest.raises(RuntimeError, match="WTG05"):
        sum_current_turbines(reader, ())
