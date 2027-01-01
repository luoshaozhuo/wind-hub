"""Read only the exact Sink Redis keys supplied by Configuration point bindings.

Sink stores device frames with individual sample times and quality.
No wildcard discovery, generated keys or implicit point mapping is permitted.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from contracts.redis_frame import PointView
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
    "p_substation_meas": "kW",
    "q_substation_meas": "kvar",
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
    point_id: str = field(init=False)
    origin: str | None = field(init=False)
    target_unit: str = field(init=False)

    def business_value(self, payload: dict[str, Any] | PointView) -> float | bool | str:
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
            or control_unit(unit) != self.target_unit
        ):
            raise RedisStateError("invalid Sink business binding")
        value = payload["value"]
        target = self.target_unit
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
        parts = self.redis_key.rsplit(":", 2)
        object.__setattr__(self, "point_id", parts[-1])
        object.__setattr__(
            self, "origin", self.device_id or (parts[1] if len(parts) == 3 else None)
        )
        object.__setattr__(self, "target_unit", control_unit(self.unit))
        if (
            not self.farm_id
            or not self.role
            or not self.redis_key
            or not self.unit
            or (self.role in _CONTROL_UNITS and self.target_unit != _CONTROL_UNITS[self.role])
            or not math.isfinite(self.valid_for_s)
            or self.valid_for_s <= 0
        ):
            raise RedisStateError("incomplete Redis point binding")


class RedisStateReader(RedisReader):
    """Read business samples from the configured logical database."""

    nil_count: int | None = None
    _bindings: tuple[RedisPoint, ...] = ()
    _keys: tuple[str, ...] = ()
    _reported: tuple[str, ...] = ()
    _destinations: tuple[tuple[str, str], ...] = ()

    async def read(self, bindings: tuple[RedisPoint, ...]) -> dict[tuple[str, str], Sample]:
        self.nil_count = None
        if not bindings:
            return {}
        if bindings is not self._bindings:
            self._keys = tuple(item.redis_key for item in bindings)
            self._destinations = tuple((item.device_id, item.role) for item in bindings)
            self._bindings = bindings
            self._reported = tuple(
                b.device_id for b in bindings if b.device_id and b.role == "comm_state_rep"
            )
        keys = self._keys
        blobs = await self.read_points(keys)
        self.nil_count = blobs.count(None)
        result: dict[tuple[str, str], Sample] = {}
        for binding, blob, key in zip(bindings, blobs, self._destinations, strict=True):
            if blob is None:
                continue
            try:
                payload: Any = blob
                if not isinstance(payload, dict | PointView):
                    raise TypeError("Redis sample must be object")
                if (
                    payload.get("wind_farm_id") != binding.farm_id
                    or (binding.origin is not None and payload.get("device_id") != binding.origin)
                    or payload.get("point_id") != binding.point_id
                ):
                    raise RedisStateError("Redis sample identity mismatch")
                # 缺测点不参与本槽，不让一个 NULL 连带废弃其他设备。
                quality = str(payload["quality"]).upper()
                if quality != "GOOD" or payload["value"] is None:
                    continue
                raw = binding.business_value(payload)
                if isinstance(payload, PointView):
                    source_timestamp = payload.at / 1000000
                else:
                    original = datetime.fromisoformat(
                        str(payload["sample_time"]).replace("Z", "+00:00")
                    )
                    if original.tzinfo is None:
                        raise RedisStateError("source timestamp must be timezone-aware")
                    source_timestamp = original.timestamp()
                result[key] = Sample(
                    value=raw,
                    source_timestamp=source_timestamp,
                    quality=quality,
                    valid_for_s=min(binding.valid_for_s, 0.5),
                    sample_id=str(payload.get("sample_id") or ""),
                    batch_id=str(payload.get("batch_id") or ""),
                    source_device=str(payload.get("device_id") or ""),
                    device_time=str(payload.get("source_time") or ""),
                )
            except (KeyError, ValueError, TypeError, OverflowError, UnicodeDecodeError) as exc:
                raise RedisStateError(
                    f"invalid Redis sample for {binding.device_id}/{binding.role}"
                ) from exc
        # 显式绑定通信状态时，缺键或坏质量不得退回仅凭两轴功率推断在线。
        for device in self._reported:
            if (device, "comm_state_rep") not in result:
                result.pop((device, "p_meas"), None)
                result.pop((device, "q_meas"), None)
        return result
