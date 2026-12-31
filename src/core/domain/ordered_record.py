"""Kafka 有序设备记录。保留历史设备绑定供 Storage 在查询物理列之前定位归档。"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from contracts.ordered_values import Scalar, decode_values, encode_values
from core.domain.history_batch import Member, unpack
from core.domain.kafka_wire import ParsedWideEnvelope, WideDataLevel, WideIdentity


class UnknownDeliveryError(ValueError):
    """仅未知任务可触发一次配置刷新。"""


@dataclass(frozen=True, slots=True)
class Route:
    """启动时解析的分发任务设备绑定。"""

    identity: WideIdentity
    collector: str
    task: str
    partition: int


@dataclass(frozen=True, slots=True)
class OrderedRecord:
    """帧级路由和时间，不传逐列身份。"""

    identity: WideIdentity
    delivery: str
    collector: str
    task: str
    at: int
    body: bytes

    @property
    def origin(self) -> str:
        return hashlib.sha256(self._header()).hexdigest()

    @property
    def record_id(self) -> str:
        return "rec_" + self.origin

    def _header(self) -> bytes:
        h = self.identity
        return json.dumps(
            [
                h.wind_farm_id,
                h.device_id,
                h.device_config_id,
                h.data_level.value,
                self.delivery,
                self.collector,
                self.task,
                self.at,
            ],
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode()

    @classmethod
    def decode_batch(
        cls, raw: bytes, routes: Mapping[str, tuple[Route, ...]], partition: int
    ) -> list[OrderedRecord]:
        delivery, members = unpack(raw)
        devices = routes.get(delivery)
        if not devices:
            raise UnknownDeliveryError("历史分发任务未登记")
        result = []
        for item in members:
            if item.index >= len(devices):
                raise ValueError("历史分发设备索引越界")
            route = devices[item.index]
            if route.partition != partition:
                raise ValueError("历史分发设备分区错误")
            result.append(
                cls(route.identity, delivery, route.collector, route.task, item.at, item.body)
            )
        return result

    def values(self, count: int) -> tuple[tuple[Scalar, ...], tuple[str, ...]]:
        values, quality = decode_values(self.body, count)
        raw = self.identity.data_level == WideDataLevel.RAW
        if any(v is not None and isinstance(v, bytes) != raw for v in values):
            raise ValueError("RAW 类型与分发等级冲突")
        return values, quality

    def business(
        self, points: Mapping[str, tuple[str, str]], table: str, kind: str
    ) -> ParsedWideEnvelope:
        """仅在评价入口为原有评价算子展开业务映射。"""
        if self.identity.data_level != WideDataLevel.BUSINESS:
            raise ValueError("需要业务数据")
        values, quality = self.values(len(points))
        rows: dict[str, dict[str, Any]] = {}
        for i, name in enumerate(sorted(points, key=str.encode)):
            bid, unit = points[name]
            v = values[i]
            tag: str | None
            if type(v) is int:
                tag = "i64" if v < 0 else "u64"
                encoded: object = str(v)
            else:
                tag = {float: "f64", bool: "bool", str: "text"}.get(type(v))
                encoded = v
            rows[name] = {
                "business_point_id": bid,
                "unit": unit,
                "point_id": name,
                "quality": quality[i],
                "value_type": tag,
                "value": encoded,
                "sample_id": None if quality[i] == "not_collected" else self.record_id,
            }
        return ParsedWideEnvelope(
            self.identity, self.at, rows, self.record_id, table, kind, self.collector, self.task
        )


def ordered_payload(
    index: int, at: int, values: Sequence[Scalar], qualities: Sequence[str]
) -> bytes:
    """编码单条设备成员，不重复传递配置字段。"""
    return Member(index, at, encode_values(values, qualities)).encode()
