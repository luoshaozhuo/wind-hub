"""Cross-module test design §8.3 constructed counterexamples.

Fabricated or corrupted sources must be *identified* by the real observation
machinery — the semantic-identity gate, the Modbus codec and the independent
persistence reconciliation. If any of these constructions could pass as valid
source data, the corresponding acceptance assertion could never be trusted.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from nats.aio.client import Client
from nats.aio.msg import Msg

from contracts import configuration_pb2 as config
from contracts.acquisition_frame import DeviceColumns, FrameItem
from contracts.sample_batch import SampleBatch, SampleItem
from core.configuration.semantic_identity import (
    device_config_identity,
    point_table_identity,
)
from core.infrastructure.protocol.modbus.codec import decode
from core.infrastructure.protocol.modbus.mapping import ModbusPoint
from sink_service.application.realtime import RealtimeEngine
from sink_service.infrastructure.adapters.inbound.nats_consumer import NatsRealtimeIngress
from tests.e2e.reconcile import reconcile_persisted

pytestmark = [pytest.mark.cross_module, pytest.mark.functional]


def _identity(device_id: str, table_name: str, point_name: str) -> tuple[str, str]:
    table = config.RuntimePointTable(
        table_name=table_name,
        protocol="modbus",
        points=[config.RuntimePoint(point_name=point_name, point_groups=["all"])],
    )
    device = config.RuntimeDevice(
        device_id=device_id,
        farm_id="simulation",
        group="g1",
        model_id="model-1",
        protocol="modbus",
        ip="127.0.0.1",
        port=1502,
        enabled=True,
        device_type="turbine",
        point_table_name=table_name,
    )
    return device_config_identity(device, table), point_table_identity(table)


class _Recorder(RealtimeEngine):
    """Minimal engine surface for NatsRealtimeIngress routing."""

    def __init__(self) -> None:
        self._redis_delivery = ""
        self._wind_farm_id, self._collector_id = ("simulation", "collector")
        self.offers: list[object] = []

    def accepts(self, device_id: str, point_id: str) -> bool:
        return True

    def offer_routed_item(
        self, batch: SampleBatch | DeviceColumns, item: SampleItem | FrameItem, now: datetime
    ) -> bool:
        self.offers.append((batch, item, now))
        return True


class _Msg(Msg):
    def __init__(self, batch: SampleBatch) -> None:
        from tests.support.frame import route, wire

        super().__init__(_client=Client(), data=wire(batch), subject=route(batch))


def _batch(
    device_id: str,
    device_config_id: str,
    point_table_id: str,
    *,
    value: float = 1.0,
    point_id: str = "p1",
) -> _Msg:
    now = datetime.now(UTC)
    return _Msg(
        SampleBatch(
            batch_id="b-1",
            mode="realtime",
            wind_farm_id="simulation",
            collector_id="collector",
            task_id="task-1",
            device_type="turbine",
            device_id=device_id,
            point_table_id=point_table_id,
            device_config_id=device_config_id,
            sample_time=now,
            publish_time=now,
            samples=(
                SampleItem(
                    point_id=point_id,
                    sample_id="s-1",
                    value=value,
                    quality="good",
                    sample_time=now,
                    max_staleness_ms=5000,
                ),
            ),
        )
    )


async def test_swapped_device_identity_is_rejected_before_routing() -> None:
    """交换两设备：把 A 的数据标成 B 必须被语义身份门禁拒绝。"""
    from contracts import acquisition_frame as frame

    identity_a = _identity("wtg-1", "pt-a", "p1")
    identity_b = _identity("wtg-2", "pt-b", "p2")
    ingress = NatsRealtimeIngress(
        servers=["nats://127.0.0.1:1"],
        subject_prefix="wh.hist.batch",
        layouts={
            frame.subject("simulation", "collector", "task-1", dev): frame.Layout(
                "turbine",
                *identity,
                (pt,),
                farm="simulation",
                collector="collector",
            )
            for dev, identity, pt in [("wtg-1", identity_a, "p1"), ("wtg-2", identity_b, "p2")]
        },
        max_samples=500,
        max_bytes=1_048_576,
        identities={"wtg-1": identity_a, "wtg-2": identity_b},
    )
    recorder = _Recorder()
    ingress._engines["d-1"] = recorder
    ingress._routes.setdefault(recorder.source_identity, {})["d-1"] = recorder

    # Control: the honest batch is routed.
    ingress._dispatch(_batch("wtg-1", *identity_a))
    assert len(recorder.offers) == 1

    # Swap attack: device A's payload presented under device B's identity.
    ingress._dispatch(_batch("wtg-2", *identity_a))
    assert len(recorder.offers) == 1
    assert ingress.rejected_batches_total == 1
    assert "帧校验失败" in ingress.last_error

    # Stale (rotated) identity is rejected the same way; the batch model only
    # accepts canonical dev_*/pt_* forms, so the attack uses a well-formed but
    # outdated semantic identity.
    stale_identity = _identity("wtg-1", "pt-rotated", "p1")
    ingress._dispatch(_batch("wtg-1", *stale_identity))
    assert len(recorder.offers) == 1
    assert ingress.rejected_batches_total == 2


def test_wrong_word_order_and_swapped_address_payload_cannot_match_truth() -> None:
    """错误 CDAB 字序：同一报文按错误字序解出的值必须被独立真值对账识别。"""
    words = [0xC148, 0x0000]
    truth_point = ModbusPoint(
        point_id="p1",
        register_type="holding",
        address=0,
        count=2,
        data_type="float32",
        word_order="big_endian",
    )
    wrong_point = ModbusPoint(
        point_id="p1",
        register_type="holding",
        address=0,
        count=2,
        data_type="float32",
        word_order="little_endian",
    )
    true_value = decode(truth_point, words)
    wrong_value = decode(wrong_point, words)
    assert true_value == -12.5
    assert wrong_value != true_value

    now = datetime.now(UTC)
    truth_row = {
        "device_id": "wtg-1",
        "point_id": "p1",
        "quality": "good",
        "time": now,
        "value": true_value,
    }
    # The wrong-order reading looks perfectly self-consistent but cannot
    # satisfy the independent truth record.
    detected = reconcile_persisted(
        [truth_row],
        [{**truth_row, "value": wrong_value}],
        max_time_error_seconds=0.02,
        relative_value_error=0.005,
    )
    assert detected["coverage_fraction"] < 1.0
    accepted = reconcile_persisted(
        [truth_row],
        [truth_row],
        max_time_error_seconds=0.02,
        relative_value_error=0.005,
    )
    assert accepted["coverage_fraction"] == 1.0

    # A truncated/swapped register payload is rejected before decoding.
    with pytest.raises(ValueError, match="payload length"):
        decode(truth_point, words[:1])


def test_bypass_write_without_source_records_never_counts_as_output() -> None:
    """Sink 旁路直写终点：没有源真值支撑的出口写入不得计入覆盖率。"""
    now = datetime.now(UTC)
    truth = [
        {
            "device_id": "wtg-1",
            "point_id": "p1",
            "quality": "good",
            "time": now,
            "value": 1.0,
        }
    ]
    fabricated = [
        {
            "device_id": "wtg-1",
            "point_id": "p1",
            "quality": "good",
            "time": now,
            "value": 999.0,
        }
    ]
    result = reconcile_persisted(
        truth,
        fabricated,
        max_time_error_seconds=0.02,
        relative_value_error=0.005,
    )
    assert result["coverage_fraction"] == 0.0


def test_output_looped_back_as_source_cannot_replace_independent_truth() -> None:
    """工业输出回环为源：出口自洽复制的数据流必须被独立真值判为偏差。"""
    now = datetime.now(UTC)
    truth = [
        {
            "device_id": "wtg-1",
            "point_id": "p1",
            "quality": "good",
            "time": now,
            "value": 42.0,
        }
    ]
    # The loopback construction: every observed record repeats the outlet's own
    # value — internally consistent, yet different from the physical truth.
    looped = [{**truth[0], "value": 43.0}, {**truth[0], "value": 43.0}]
    result = reconcile_persisted(
        truth,
        looped,
        max_time_error_seconds=0.02,
        relative_value_error=0.005,
    )
    assert result["coverage_fraction"] < 1.0
    assert result["matched"] == 0
