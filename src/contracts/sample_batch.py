"""Strict canonical semantic identity batched NATS telemetry contract.

The batch is the transport and JetStream acknowledgment unit; individual
samples retain independent identities, timestamps, quality, and TTL.
"""

from __future__ import annotations

import math
import re
from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, PrivateAttr, field_validator, model_validator

DeliveryMode = Literal["realtime", "reliable"]
DEFAULT_MAX_SAMPLES_PER_BATCH = 500
DEFAULT_MAX_BATCH_BYTES = 1_048_576


def _is_unsafe_identifier(value: str) -> bool:
    """Control characters cannot occur in wire IDs or NATS headers."""
    return not value.strip() or any(ord(char) < 32 or ord(char) == 127 for char in value)


def validate_subject_token(value: str) -> str:
    """Require one nonempty NATS subject component."""
    if (
        not isinstance(value, str)
        or _is_unsafe_identifier(value)
        or any(char.isspace() or char in ".*>" for char in value)
    ):
        raise ValueError("invalid NATS subject token")
    return value


def _utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("timestamps must be timezone-aware")
    return value.astimezone(UTC)


class SampleItem(BaseModel):
    """One immutable sample within a batch."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    point_id: str
    sample_id: str
    value: float | int | bool | str | None
    quality: Literal["not_collected", "good", "bad", "uncertain"]
    sample_time: datetime
    source_time: datetime | None = None
    receive_time: datetime | None = None
    max_staleness_ms: int | None = Field(default=None, gt=0, le=2**63 - 1)
    raw_payload_hex: str | None = None

    @field_validator("raw_payload_hex")
    @classmethod
    def _raw_payload(cls, value: str | None) -> str | None:
        if value is not None and (
            not 0 < len(value) <= 4096
            or len(value) % 2
            or re.fullmatch(r"[0-9a-f]+", value) is None
        ):
            raise ValueError("RAW payload must be 1..2048 bytes in canonical lowercase hex")
        return value

    @field_validator("point_id")
    @classmethod
    def _point_token(cls, value: str) -> str:
        if _is_unsafe_identifier(value):
            raise ValueError("invalid point_id")
        return value

    @field_validator("sample_id")
    @classmethod
    def _sample_identity(cls, value: str) -> str:
        if _is_unsafe_identifier(value):
            raise ValueError("invalid sample_id")
        return value

    @field_validator("sample_time", "source_time", "receive_time")
    @classmethod
    def _timestamps(cls, value: datetime | None) -> datetime | None:
        return _utc(value)

    @model_validator(mode="after")
    def _finite(self) -> SampleItem:
        if self.quality == "not_collected" and (
            self.value is not None or self.raw_payload_hex is not None
        ):
            raise ValueError("not_collected requires NULL value and no raw bytes")
        if isinstance(self.value, float) and not math.isfinite(self.value):
            raise ValueError("nonfinite sample value")
        if (
            isinstance(self.value, int)
            and not isinstance(self.value, bool)
            and not -(2**63) <= self.value <= 2**64 - 1
        ):
            raise ValueError("sample integer exceeds protobuf scalar range")
        return self


class SampleBatch(BaseModel):
    """Bounded acquisition with a stable source identity."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)

    _frame: bytes = PrivateAttr(default=b"")
    batch_id: str
    mode: DeliveryMode
    wind_farm_id: str
    collector_id: str
    task_id: str
    device_type: str
    device_id: str
    point_table_id: str
    device_config_id: str
    sample_time: datetime
    publish_time: datetime
    samples: tuple[SampleItem, ...]

    @field_validator("wind_farm_id", "collector_id", "task_id", "device_type", "device_id")
    @classmethod
    def _identity_token(cls, value: str) -> str:
        return validate_subject_token(value)

    @field_validator("point_table_id")
    @classmethod
    def _point_table_identity(cls, value: str) -> str:
        if not isinstance(value, str) or re.fullmatch(r"pt_[0-9a-f]{64}", value) is None:
            raise ValueError("point_table_id must bind exact canonical PointTable semantics")
        return value

    @field_validator("device_config_id")
    @classmethod
    def _device_semantics(cls, value: str) -> str:
        if not isinstance(value, str) or re.fullmatch(r"dev_[0-9a-f]{64}", value) is None:
            raise ValueError("device_config_id must bind canonical Device and PointTable semantics")
        return value

    @field_validator("sample_time")
    @classmethod
    def _logical_time(cls, value: datetime) -> datetime:
        normalized = _utc(value)
        assert normalized is not None
        return normalized

    @field_validator("batch_id")
    @classmethod
    def _batch_identity(cls, value: str) -> str:
        if _is_unsafe_identifier(value):
            raise ValueError("invalid batch_id")
        return value

    @field_validator("publish_time")
    @classmethod
    def _publish_timestamp(cls, value: datetime) -> datetime:
        normalized = _utc(value)
        assert normalized is not None
        return normalized

    @model_validator(mode="after")
    def _validate_batch(self) -> SampleBatch:
        if not self.samples:
            raise ValueError("batch must contain samples")
        point_ids = [sample.point_id for sample in self.samples]
        sample_ids = [sample.sample_id for sample in self.samples]
        if len(set(point_ids)) != len(point_ids):
            raise ValueError("duplicate point_id in batch")
        if len(set(sample_ids)) != len(sample_ids):
            raise ValueError("duplicate sample_id in batch")
        for sample in self.samples:
            if sample.sample_time != self.sample_time:
                raise ValueError("device batch points must share logical sample_time")
            if self.mode == "realtime" and sample.max_staleness_ms is None:
                raise ValueError("realtime sample requires max_staleness_ms")
            if self.mode == "reliable" and sample.max_staleness_ms is not None:
                raise ValueError("reliable sample forbids max_staleness_ms")
        return self

    @property
    def identity(self) -> tuple[str, str, str, str, str, str, str, str, str]:
        """Scope a batch ID to its immutable producer identity."""
        return (
            self.wind_farm_id,
            self.collector_id,
            self.task_id,
            self.device_type,
            self.device_id,
            self.point_table_id,
            self.device_config_id,
            self.mode,
            self.batch_id,
        )
