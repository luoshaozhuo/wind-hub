"""Kafka 有序设备记录。保留历史设备绑定供 Storage 在查询物理列之前定位归档。"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from contracts.ordered_values import Scalar, decode_values, encode_values, instant
from core.domain.kafka_wire import ParsedWideEnvelope, WideDataLevel, WideIdentity

PREFIX = b"WHK1"
MAX_BYTES = 16 * 1024 * 1024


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

    def encode(self) -> bytes:
        header = self._header()
        if len(header) > 4096 or len(header) + len(self.body) + 6 > MAX_BYTES:
            raise ValueError("Kafka 设备记录超限")
        return PREFIX + len(header).to_bytes(2, "big") + header + self.body

    @classmethod
    def decode(cls, raw: bytes) -> OrderedRecord:
        if not raw.startswith(PREFIX) or not 6 < len(raw) <= MAX_BYTES:
            raise ValueError("无效 Kafka 有序记录")
        end = int.from_bytes(raw[4:6], "big") + 6
        if end > 4102 or end >= len(raw):
            raise ValueError("无效 Kafka 路由头长度")
        try:
            data = json.loads(raw[6:end].decode())
        except RecursionError as exc:
            raise ValueError("无效 Kafka 路由头") from exc
        if (
            not isinstance(data, list)
            or len(data) != 8
            or any(
                not isinstance(x, str)
                or not x.strip()
                or len(x.encode()) > 256
                or any(ord(c) < 32 for c in x)
                for x in data[:7]
            )
        ):
            raise ValueError("缺少 Kafka 路由身份")
        farm, device, revision, level, delivery, collector, task, at = data
        instant(at)
        if ":" in farm or ":" in device:
            raise ValueError("无效设备分区键")
        h = WideIdentity(farm, revision, device, WideDataLevel(level))
        result = cls(h, delivery, collector, task, at, raw[end:])
        if result._header() != raw[6:end]:
            raise ValueError("非规范 Kafka 路由头")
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
    identity: WideIdentity,
    delivery: str,
    collector: str,
    task: str,
    at: int,
    values: Sequence[Scalar],
    qualities: Sequence[str],
) -> bytes:
    """业务值已由源端不可变点表完成换算。"""
    return OrderedRecord(
        identity, delivery, collector, task, at, encode_values(values, qualities)
    ).encode()
