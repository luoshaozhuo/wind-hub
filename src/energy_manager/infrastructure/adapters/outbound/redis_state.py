"""Read only the exact Sink Redis keys supplied by Configuration point bindings.

Sink stores one JSON object per key, including original sample_time and quality.
No wildcard discovery, generated keys or implicit point mapping is permitted.
"""

from __future__ import annotations

import json
import math
import time
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from core.infrastructure.redis_reader import RedisReader, RedisStateError
from energy_manager.domain.value_objects.device import Sample
from energy_manager.infrastructure.business_units import business_number, control_unit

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
    "p_pfr": "kW",
    "delta_p_pfr": "kW",
    "p_inr": "kW",
    "delta_p_inr": "kW",
    "q_pvr": "kvar",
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


class RedisStateReader(RedisReader):
    """Read business samples from the configured logical database."""

    async def read(self, bindings: tuple[RedisPoint, ...]) -> dict[tuple[str, str], Sample]:
        if not bindings:
            return {}
        keys = tuple(item.redis_key for item in bindings)
        started = time.time_ns()
        mono = time.monotonic_ns()
        blobs = await self.mget(keys)
        elapsed = time.monotonic_ns() - mono
        received = time.time_ns()
        result: dict[tuple[str, str], Sample] = {}
        for binding, blob in zip(bindings, blobs, strict=True):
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
                    or (
                        not binding.device_id
                        and len(binding.redis_key.rsplit(":", 2)) == 3
                        and payload.get("device_id") != binding.redis_key.rsplit(":", 2)[1]
                    )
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
                    sample_id=str(payload.get("sample_id") or ""),
                    batch_id=str(payload.get("batch_id") or ""),
                    source_device=str(payload.get("device_id") or ""),
                    device_time=str(payload.get("source_time") or ""),
                    read_ns=started,
                    received_ns=received,
                    read_duration_ns=elapsed,
                )
            except (KeyError, ValueError, TypeError, OverflowError, UnicodeDecodeError) as exc:
                raise RedisStateError(
                    f"invalid Redis sample for {binding.device_id}/{binding.role}"
                ) from exc
        return result
