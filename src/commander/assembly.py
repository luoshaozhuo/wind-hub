"""Build Commander execution and durable audit from current Configuration DTO."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from commander.application.config_manager import CurrentCommanderConfigManager
from commander.application.ports.write import OperationCheck
from commander.application.service_lifecycle import CommanderService
from commander.application.settings import ServiceSettings
from commander.infrastructure.adapters.inbound.configuration import project_commander
from commander.infrastructure.adapters.outbound.nats_audit import NatsAuditTransport
from commander.infrastructure.adapters.outbound.protocol import ProtocolSession
from commander.infrastructure.persistence.event_repository import EventRepository
from commander.infrastructure.runtime_config import commander_plan
from contracts.scalar_codec import decode_scalar
from core.application.protocol_registry import ProtocolRegistry
from core.infrastructure.protocol import ADSDriver, IEC104Driver, ModbusDriver
from core.infrastructure.runtime_config import CurrentRuntimeConfig


def _required(values: dict[str, Any], name: str, expected: type) -> Any:
    value = values.get(name)
    if type(value) is not expected:
        raise ValueError(f"Commander requires typed configuration field {name}")
    return value


def build_commander(
    source: CurrentRuntimeConfig,
    *,
    operation_check: OperationCheck | None = None,
) -> tuple[CommanderService, CurrentCommanderConfigManager]:
    """Assemble Commander execution, persistence and audit from typed configuration."""
    plan = commander_plan(source)
    dto = source.config.commander
    params = {item.column: decode_scalar(item.value) for item in dto.service_parameters.fields}
    raw_servers = _required(params, "audit_nats_servers", str)
    try:
        nats_servers = json.loads(raw_servers)
    except json.JSONDecodeError as exc:
        raise ValueError("invalid Commander NATS server list") from exc
    if (
        not isinstance(nats_servers, list)
        or not nats_servers
        or any(not isinstance(item, str) or not item.startswith("nats://") for item in nats_servers)
    ):
        raise ValueError("Commander audit NATS endpoints must be explicit")
    sqlite_path = Path(_required(params, "sqlite_path", str))
    if not sqlite_path.is_absolute():
        raise ValueError("Commander durable audit database must use an absolute path")
    settings = ServiceSettings(
        continuous_outputs=frozenset(
            (task.device_id, name)
            for task in dto.tasks
            if task.effective_enabled
            for name, kind in task.control_points.items()
            if kind == "continuous"
        ),
        queue_timeout=_required(params, "queue_default_ms", int) / 1000,
        connect_timeout=_required(params, "connect_ms", int) / 1000,
        write_timeout=_required(params, "write_default_ms", int) / 1000,
        idle_timeout=30.0,
        watchdog_interval=1.0,
        global_capacity=_required(params, "max_concurrency", int),
        max_queued_batches_per_device=_required(params, "max_pending_per_device", int),
        max_queued_batches_global=_required(params, "max_pending_global", int),
        max_batch_points=_required(params, "max_batch_size", int),
        sqlite_path=sqlite_path,
        max_storage_bytes=_required(params, "max_storage_bytes", int),
        reserved_storage_bytes=_required(params, "reserved_storage_bytes", int),
        admission_stop_ratio=_required(params, "admission_stop_ratio", float),
        retention_seconds=_required(params, "retention_seconds", int),
        cleanup_interval_seconds=float(_required(params, "cleanup_interval_seconds", int)),
        audit_stream=_required(params, "audit_stream", str),
        audit_subject=_required(params, "audit_subject", str),
        nats_servers=tuple(nats_servers),
        audit_retry_base=_required(params, "audit_retry_base_ms", int) / 1000,
        audit_retry_max=_required(params, "audit_retry_max_ms", int) / 1000,
        shutdown_grace_seconds=float(_required(params, "shutdown_grace_s", int)),
        persistence_interval_seconds=_required(params, "persistence_interval_ms", int) / 1000,
        persistence_batch_size=_required(params, "persistence_batch_size", int),
        persistence_max_events=_required(params, "persistence_max_events", int),
        max_request_id_bytes=_required(params, "max_request_id_bytes", int),
        accept_commit_timeout=_required(params, "accept_commit_timeout_ms", int) / 1000,
        service_id=plan.service_id,
    )
    manager = CurrentCommanderConfigManager(project_commander(source), settings)
    audit = NatsAuditTransport(
        settings.nats_servers, stream=settings.audit_stream, subject=settings.audit_subject
    )
    registry = ProtocolRegistry()
    registry.register("modbus", ModbusDriver)
    registry.register("ads", ADSDriver)
    registry.register("iec104", IEC104Driver)

    def session(device_id: str) -> ProtocolSession:
        endpoint, table, options = manager.device_connection(device_id)
        driver = registry.create(endpoint, table, options)
        return ProtocolSession(
            device_id, driver, manager.prepare_write, protocol=table.protocol.name
        )

    service = CommanderService(
        protocol_registry=registry,
        audit_transport=audit,
        journal_factory=lambda current: EventRepository(
            current.sqlite_path,
            max_storage_bytes=current.max_storage_bytes,
            retention_seconds=current.retention_seconds,
        ),
        operation_check=operation_check,
        session_factory=session,
        configuration_manager=manager,
    )
    return service, manager
