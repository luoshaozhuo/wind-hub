"""Shared wire-format identity and effective-runtime status for business services."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from google.protobuf.timestamp_pb2 import Timestamp

from contracts import common_pb2 as common
from core.application.runtime_reload import RuntimeReloadManager

_RELOAD_VALUES = {
    "APPLIED": common.RELOAD_APPLIED,
    "UNCHANGED": common.RELOAD_UNCHANGED,
    "FAILED": common.RELOAD_FAILED,
    "RESTART_REQUIRED": common.RELOAD_RESTART_REQUIRED,
}


def timestamp(value: datetime) -> Timestamp:
    """Encode a UTC-aware instant for Common gRPC messages."""
    stamp = Timestamp()
    stamp.FromDatetime(value)
    return stamp


@dataclass(frozen=True, slots=True)
class ProcessIdentity:
    """Immutable identity of one live business process."""

    service_id: str
    process_role: str
    software_version: str
    contract_version: str
    started_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    runtime_instance_id: str = field(default_factory=lambda: uuid.uuid4().hex)

    def as_response(self) -> common.GetServiceInfoResponse:
        """Return wire-level process identity without runtime task state."""
        return common.GetServiceInfoResponse(
            service_id=self.service_id,
            process_role=self.process_role,
            software_version=self.software_version,
            contract_version=self.contract_version,
            started_at=timestamp(self.started_at),
            runtime_instance_id=self.runtime_instance_id,
        )


def effective_status(
    manager: RuntimeReloadManager[Any],
    runtime_state: common.RuntimeState.ValueType,
    dependencies: tuple[common.DependencyHealth, ...] = (),
) -> common.GetServiceStatusResponse:
    """Never expose a proposed but not yet applied Configuration revision."""
    applied = manager.current
    outcome = manager.last_outcome
    return common.GetServiceStatusResponse(
        health=common.RuntimeState.Name(runtime_state).removeprefix("RUNTIME_"),
        runtime_state=runtime_state,
        dependencies=dependencies,
        observed_at=timestamp(datetime.now(UTC)),
        config_revision=applied.source.revision,
        config_hash=applied.source.config_hash,
        config_loaded_at=timestamp(applied.loaded_at),
        last_reload_result=(
            _RELOAD_VALUES[outcome.result]
            if outcome is not None
            else common.RELOAD_RESULT_UNSPECIFIED
        ),
        last_reload_message=outcome.message if outcome is not None else "",
    )
