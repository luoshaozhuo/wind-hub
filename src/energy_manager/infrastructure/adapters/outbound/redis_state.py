"""Read only the exact Sink Redis keys supplied by Configuration point bindings.

Sink stores one JSON object per key, including original sample_time and quality.
No wildcard discovery, generated keys or implicit point mapping is permitted.
"""

from __future__ import annotations

import asyncio
import json
import math
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from energy_manager.domain.value_objects.device import Sample
from energy_manager.infrastructure.business_units import business_number, control_unit


class RedisStateError(ValueError):
    """Redis payload does not satisfy the configured point contract."""


def _command(*parts: str) -> bytes:
    chunks = [f"*{len(parts)}\r\n".encode("ascii")]
    for part in parts:
        value = part.encode("utf-8")
        chunks.extend((f"${len(value)}\r\n".encode("ascii"), value, b"\r\n"))
    return b"".join(chunks)


_CONTROL_UNITS = {
    **dict.fromkeys(
        (
            "p_meas",
            "p_fb",
            "p_avail_rep",
            "p_min_rep",
            "p_max_rep",
            "p_ch_max",
            "p_dis_max",
            "p_agc",
        ),
        "kW",
    ),
    **dict.fromkeys(("q_meas", "q_fb", "q_min_rep", "q_max_rep", "q_avc"), "kvar"),
    "u_meas": "V",
    "u_ref": "V",
    "f_meas": "Hz",
    "rocof": "Hz/s",
}


@dataclass(frozen=True, slots=True)
class RedisPoint:
    farm_id: str
    device_id: str
    role: str
    redis_key: str
    valid_for_s: float
    unit: str
    business_point_id: str = ""

    def business_value(self, payload: dict[str, Any]) -> float | bool | str:
        """拒绝旧协议值、业务点错配和跨物理量输入。"""
        identity = payload.get("business_point_id")
        unit = payload.get("unit")
        if (
            payload.get("data_level") != "business"
            or not isinstance(identity, str)
            or not identity.strip()
            or (self.business_point_id and self.business_point_id != identity)
            or not isinstance(unit, str)
            or not unit
            or control_unit(unit) != control_unit(self.unit)
        ):
            raise RedisStateError("invalid Sink business binding")
        value = payload["value"]
        target = control_unit(self.unit)
        if self.role == "local_state_rep" and identity == "device_remote_control_enabled":
            if self.business_point_id != identity or target != "1" or type(value) is not bool:
                raise RedisStateError("invalid remote-control status binding")
            return "REMOTE" if value else "LOCAL"
        if target in {"kW", "kvar", "V", "Hz", "Hz/s"}:
            if type(value) not in (int, float):
                raise RedisStateError("numeric business measurement required")
            return business_number(value, unit, target)
        if not isinstance(value, float | int | str):
            raise RedisStateError("unsupported Redis sample value")
        if isinstance(value, float | int) and not math.isfinite(value):
            raise RedisStateError("nonfinite Redis sample")
        return value

    def __post_init__(self) -> None:
        if (
            not self.farm_id
            or not self.role
            or not self.redis_key
            or not self.unit
            or (
                self.role in _CONTROL_UNITS and control_unit(self.unit) != _CONTROL_UNITS[self.role]
            )
            or not math.isfinite(self.valid_for_s)
            or self.valid_for_s <= 0
        ):
            raise RedisStateError("incomplete Redis point binding")


class RedisStateReader:
    """Short-lived RESP2 MGET requests with timeout, strict JSON and sample validation."""

    def __init__(
        self, endpoint: str, *, timeout_s: float, password: str | None = None, db_index: int = 0
    ) -> None:
        host, sep, port = endpoint.rpartition(":")
        if not sep or not host or not port.isdecimal() or not 1 <= int(port) <= 65535:
            raise RedisStateError("Redis endpoint must be host:port")
        if not math.isfinite(timeout_s) or timeout_s <= 0:
            raise RedisStateError("invalid Redis read timeout")
        self._host, self._port, self._timeout = host, int(port), timeout_s
        if type(db_index) is not int or db_index < 0:
            raise RedisStateError("invalid Redis database index")
        self._db_index = db_index
        self._password = password

    async def _line(self, reader: asyncio.StreamReader) -> bytes:
        value = await asyncio.wait_for(reader.readline(), self._timeout)
        if not value.endswith(b"\r\n"):
            raise RedisStateError("incomplete Redis response")
        if value.startswith(b"-"):
            raise RedisStateError("Redis returned an error")
        return value[:-2]

    async def _bulk(self, reader: asyncio.StreamReader) -> bytes | None:
        header = await self._line(reader)
        if not header.startswith(b"$"):
            raise RedisStateError("unexpected Redis bulk response")
        length = int(header[1:])
        if length == -1:
            return None
        if not 0 <= length <= 1_048_576:
            raise RedisStateError("Redis sample too large")
        value = await asyncio.wait_for(reader.readexactly(length + 2), self._timeout)
        if not value.endswith(b"\r\n"):
            raise RedisStateError("corrupt Redis bulk payload")
        return value[:-2]

    async def _select(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        """认证和逻辑库选择均为连接级状态，失败时禁止回落到默认库。"""
        if self._password is not None:
            writer.write(_command("AUTH", self._password))
            await asyncio.wait_for(writer.drain(), self._timeout)
            if await self._line(reader) != b"+OK":
                raise RedisStateError("Redis authentication failed")
        if self._db_index:
            writer.write(_command("SELECT", str(self._db_index)))
            await asyncio.wait_for(writer.drain(), self._timeout)
            if await self._line(reader) != b"+OK":
                raise RedisStateError("Redis database selection failed")

    async def ping(self) -> None:
        """Probe the real configured Redis dependency without fabricating sample health."""
        reader, writer = await asyncio.wait_for(
            asyncio.open_connection(self._host, self._port), self._timeout
        )
        try:
            await self._select(reader, writer)
            writer.write(_command("PING"))
            await asyncio.wait_for(writer.drain(), self._timeout)
            if await self._line(reader) != b"+PONG":
                raise RedisStateError("Redis did not acknowledge PING")
        finally:
            writer.close()
            await writer.wait_closed()

    async def read(self, bindings: tuple[RedisPoint, ...]) -> dict[tuple[str, str], Sample]:
        if not bindings:
            return {}
        if len(bindings) > 4096 or len({b.redis_key for b in bindings}) != len(bindings):
            raise RedisStateError("duplicate or oversized Redis point selection")
        reader, writer = await asyncio.wait_for(
            asyncio.open_connection(self._host, self._port), self._timeout
        )
        try:
            await self._select(reader, writer)
            writer.write(_command("MGET", *(item.redis_key for item in bindings)))
            await asyncio.wait_for(writer.drain(), self._timeout)
            header = await self._line(reader)
            if not header.startswith(b"*") or int(header[1:]) != len(bindings):
                raise RedisStateError("Redis MGET length mismatch")
            result: dict[tuple[str, str], Sample] = {}
            for binding in bindings:
                blob = await self._bulk(reader)
                if blob is None:
                    continue
                try:
                    payload: Any = json.loads(blob)
                    if not isinstance(payload, dict):
                        raise TypeError("Redis sample must be object")
                    if (
                        payload.get("wind_farm_id") != binding.farm_id
                        or (binding.device_id and payload.get("device_id") != binding.device_id)
                        or payload.get("point_id") != binding.redis_key.split(":")[-1]
                    ):
                        raise RedisStateError("Redis sample identity mismatch")
                    raw = binding.business_value(payload)
                    original = datetime.fromisoformat(
                        str(payload["sample_time"]).replace("Z", "+00:00")
                    )
                    if original.tzinfo is None:
                        raise RedisStateError("source timestamp must be timezone-aware")
                    quality = str(payload["quality"]).upper()
                    result[(binding.device_id, binding.role)] = Sample(
                        value=raw,
                        source_timestamp=original.timestamp(),
                        quality=quality,
                        valid_for_s=binding.valid_for_s,
                    )
                except (KeyError, ValueError, TypeError, OverflowError, UnicodeDecodeError) as exc:
                    raise RedisStateError(
                        f"invalid Redis sample for {binding.device_id}/{binding.role}"
                    ) from exc
            return result
        finally:
            writer.close()
            await writer.wait_closed()
