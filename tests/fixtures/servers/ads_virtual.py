"""pyads AdsTestServer 封装的 ADS 虚拟设备，供 Core ADSDriver 互操作测试使用。

自 D10 收敛移除 scripts/protocol_servers.py 后，ADS 虚拟对端测试基建
迁入 tests/fixtures/servers；只保留互操作测试所需的 EndpointPlan 与
_ADSVirtualServer，不携带旧的手工验收入口。
"""

from __future__ import annotations

import asyncio
import random
import struct
from collections import deque
from dataclasses import dataclass
from typing import Any

from pyads import constants as ads_constants  # type: ignore[import-untyped]
from pyads.testserver import (  # type: ignore[import-untyped]
    AdsTestServer,
    AdvancedHandler,
    PLCVariable,
)

from core.domain import DataType, Point

_ADS_TCP_PORT = 48898

_ADS_FORMAT: dict[DataType, tuple[str, str, str]] = {
    DataType.BOOL: ("ADST_BIT", "BOOL", "?"),
    DataType.INT8: ("ADST_INT8", "SINT", "b"),
    DataType.UINT8: ("ADST_UINT8", "USINT", "B"),
    DataType.INT16: ("ADST_INT16", "INT", "h"),
    DataType.UINT16: ("ADST_UINT16", "UINT", "H"),
    DataType.INT32: ("ADST_INT32", "DINT", "i"),
    DataType.UINT32: ("ADST_UINT32", "UDINT", "I"),
    DataType.INT64: ("ADST_INT64", "LINT", "q"),
    DataType.UINT64: ("ADST_UINT64", "ULINT", "Q"),
    DataType.FLOAT32: ("ADST_REAL32", "REAL", "f"),
    DataType.FLOAT64: ("ADST_REAL64", "LREAL", "d"),
}


@dataclass(frozen=True, slots=True)
class EndpointPlan:
    """按设备模型展开的最终协议身份，不修改用户配置。"""

    device_id: str
    protocol: str
    host: str
    port: int
    options: dict[str, Any]
    points: tuple[Point, ...]
    data_types: dict[str, DataType]

    @property
    def address(self) -> tuple[str, int]:
        return self.host, self.port


def random_scalar(kind: DataType, rng: random.Random) -> bool | int | float | str:
    """确定种子时可复现，遵守协议整数溢出限制。"""
    if kind is DataType.BOOL:
        return bool(rng.getrandbits(1))
    if kind is DataType.STRING:
        return f"sim-{rng.randrange(10000):04d}"
    if kind in (DataType.FLOAT32, DataType.FLOAT64):
        return round(rng.uniform(0, 100), 3)
    signed = kind.value.startswith("int")
    bits = int(kind.value.removeprefix("uint" if not signed else "int"))
    max_value = min((1 << (bits - (1 if signed else 0))) - 1, 10000)
    return rng.randrange(max_value + 1)


def _ads_value(kind: DataType, value: bool | int | float | str) -> bytes:
    if kind is DataType.STRING:
        return str(value).encode("utf-8")[:80].ljust(81, b"\x00")
    return struct.pack("<" + _ADS_FORMAT[kind][2], value)


class _ADSVirtualServer:
    """pyads testserver 对每个配置 Symbol 提供 AMS/TCP 访问。"""

    def __init__(self, plan: EndpointPlan) -> None:
        self.plan = plan
        self.server: AdsTestServer | None = None
        self.variables: list[tuple[PLCVariable, DataType]] = []

    async def start(self) -> None:
        handler = AdvancedHandler()
        for point in self.plan.points:
            kind = self.plan.data_types[point.point_id]
            symbol = str(point.ext.get("symbol", ""))
            if not symbol:
                raise ValueError(f"{self.plan.device_id}.{point.point_id}: symbol required")
            if kind is DataType.STRING:
                ads_type = ads_constants.ADST_STRING
                symbol_type = "STRING(80)"
            else:
                ads_constant, symbol_type, _ = _ADS_FORMAT[kind]
                ads_type = getattr(ads_constants, ads_constant)
            variable = PLCVariable(
                name=symbol,
                value=_ads_value(kind, random_scalar(kind, random.Random(0))),
                ads_type=ads_type,
                symbol_type=symbol_type,
            )
            handler.add_variable(variable)
            self.variables.append((variable, kind))
        server = AdsTestServer(
            handler=handler,
            ip_address=self.plan.host,
            port=_ADS_TCP_PORT,
            logging=False,
        )
        # pyads testserver 无界保存每个 AMS 请求，长稳测试会耗尽内存。
        # 只保留最近的诊断记录，不改变请求处理与响应行为。
        server.request_history = deque(maxlen=1024)
        self.server = server
        server.start()

    def update(self, rng: random.Random) -> None:
        for variable, kind in self.variables:
            variable.write(_ads_value(kind, random_scalar(kind, rng)))

    async def stop(self) -> None:
        if self.server is not None:
            server, self.server = self.server, None
            server.close()
            await asyncio.to_thread(server.join, 5.0)
