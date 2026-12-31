"""Build Commander execution and device protection from current Configuration DTO."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from commander.application.config_manager import CurrentCommanderConfigManager
from commander.application.ports.write import OperationCheck
from commander.application.service_lifecycle import CommanderService
from commander.application.settings import ServiceSettings
from commander.domain.command import CommandResult
from commander.infrastructure.adapters.inbound.configuration import project_commander
from commander.infrastructure.adapters.outbound.protocol import ProtocolSession
from commander.infrastructure.persistence.safety_store import SafetyStore
from commander.infrastructure.runtime_config import commander_plan
from contracts.scalar_codec import decode_scalar
from core.application import records
from core.application.protocol_registry import ProtocolRegistry
from core.configuration.run_records import identity
from core.infrastructure.protocol import ADSDriver, IEC104Driver, ModbusDriver
from core.infrastructure.runtime_config import CurrentRuntimeConfig


def _required(values: dict[str, Any], name: str, expected: type) -> Any:
    value = values.get(name)
    if type(value) is not expected:
        raise ValueError(f"Commander requires typed configuration field {name}")
    return value


def _observe_state(results: tuple[CommandResult, ...]) -> None:
    """批量请求终结后一次提交。保留缺失时刻及各指令的原始次序。"""
    if not records.enabled():
        return

    def micros(value: datetime | None) -> int | None:
        return round(value.timestamp() * 1e6) if value is not None else None

    def submit(receiver: records.Receiver) -> None:
        first = results[0].command
        start = round(first.received_at.timestamp() * 1e6)
        codes = {
            "EXPIRED": 1,
            "UNKNOWN": 2,
            "FAILED": 3,
            "SUCCEEDED": 4,
            "CANCELLED": 5,
            "INTERRUPTED": 6,
        }
        states = tuple(codes[r.state.value] for r in results)
        sent = tuple(micros(r.dispatched_at) for r in results)
        replies = tuple(micros(r.response_at) for r in results)
        sends = [t for t in sent if t is not None]
        responses = [t for t in replies if t is not None]
        devices = {device: i for i, device in enumerate(receiver.devices)}
        specs = tuple(r.command.spec for r in results)
        receiver.submit(
            start,
            (
                identity(first.request_id) if first.request_id.startswith("cycle-") else None,
                identity((first.caller_id, first.request_id)),
                start,
                len(results),
                states.count(4),
                states.count(3),
                states.count(1),
                states.count(2),
                min(sends, default=None),
                max(sends, default=None),
                min(responses, default=None),
                max(responses, default=None),
                tuple(identity(r.command.command_id) for r in results),
                tuple(devices[s.device_id] for s in specs),
                tuple(receiver.axes.get(s.point_id) for s in specs),
                tuple(s.value if not isinstance(s.value, str) else None for s in specs),
                tuple(micros(s.expires_at) for s in specs),
                sent,
                replies,
                states,
                tuple(identity(r.error_code, 31) if r.error_code else None for r in results),
            ),
            identity(tuple(r.command.command_id for r in results)),
        )

    records.capture(submit)


def build_commander(
    source: CurrentRuntimeConfig,
    *,
    operation_check: OperationCheck | None = None,
) -> tuple[CommanderService, CurrentCommanderConfigManager]:
    """Assemble Commander execution, safety state from typed configuration."""
    plan = commander_plan(source)
    dto = source.config.commander
    params = {item.column: decode_scalar(item.value) for item in dto.service_parameters.fields}
    sqlite_path = Path(_required(params, "sqlite_path", str))
    if not sqlite_path.is_absolute():
        raise ValueError("Commander safety database must use an absolute path")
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
        shutdown_grace_seconds=float(_required(params, "shutdown_grace_s", int)),
        persistence_interval_seconds=_required(params, "persistence_interval_ms", int) / 1000,
        persistence_batch_size=_required(params, "persistence_batch_size", int),
        persistence_max_events=_required(params, "persistence_max_events", int),
        max_request_id_bytes=_required(params, "max_request_id_bytes", int),
        accept_commit_timeout=_required(params, "accept_commit_timeout_ms", int) / 1000,
        service_id=plan.service_id,
    )
    manager = CurrentCommanderConfigManager(project_commander(source), settings)
    registry = ProtocolRegistry()
    registry.register("modbus", ModbusDriver)
    registry.register("ads", ADSDriver)
    registry.register("iec104", IEC104Driver)

    def session(device_id: str) -> ProtocolSession:
        endpoint, table, options = manager.device_connection(device_id)
        driver = registry.create(endpoint, table, options)
        return ProtocolSession(device_id, driver, protocol=table.protocol.name)

    service = CommanderService(
        protocol_registry=registry,
        journal_factory=lambda current: SafetyStore(
            current.sqlite_path,
            max_storage_bytes=current.max_storage_bytes,
        ),
        operation_check=operation_check,
        observe=_observe_state,
        session_factory=session,
        configuration_manager=manager,
    )
    return service, manager
