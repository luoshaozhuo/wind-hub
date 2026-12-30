"""Build Commander execution and device protection from current Configuration DTO."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from commander.application.config_manager import CurrentCommanderConfigManager
from commander.application.ports.write import OperationCheck
from commander.application.service_lifecycle import CommanderService
from commander.application.settings import ServiceSettings
from commander.domain.command import CommandResult, CommandState
from commander.infrastructure.adapters.inbound.configuration import project_commander
from commander.infrastructure.adapters.outbound.protocol import ProtocolSession
from commander.infrastructure.persistence.safety_store import SafetyStore
from commander.infrastructure.runtime_config import commander_plan
from contracts.scalar_codec import decode_scalar
from core.application import records
from core.application.protocol_registry import ProtocolRegistry
from core.configuration.run_records import identity
from core.infrastructure.control_archive import timing_sink
from core.infrastructure.protocol import ADSDriver, IEC104Driver, ModbusDriver
from core.infrastructure.runtime_config import CurrentRuntimeConfig


def _required(values: dict[str, Any], name: str, expected: type) -> Any:
    value = values.get(name)
    if type(value) is not expected:
        raise ValueError(f"Commander requires typed configuration field {name}")
    return value


def _observe_state(result: CommandResult) -> None:
    """只投递时标，不读取安全库，不在当前调用等待网络。"""
    if result.completed_at and records.enabled():

        def submit(receiver: records.Receiver) -> None:
            command = result.command
            spec = command.spec
            start = int(command.received_at.timestamp() * 1e6)
            code = {
                "EXPIRED": 1,
                "UNKNOWN": 2,
                "FAILED": 3,
                "SUCCEEDED": 4,
                "CANCELLED": 5,
                "INTERRUPTED": 6,
            }[result.state.value]
            receiver.submit(
                start,
                (
                    identity(command.request_id)
                    if command.request_id.startswith("cycle-")
                    else None,
                    receiver.devices.index(spec.device_id),
                    receiver.axes.get(spec.point_id),
                    spec.value if not isinstance(spec.value, str) else None,
                    start,
                    int(spec.expires_at.timestamp() * 1e6) if spec.expires_at else None,
                    int(result.dispatched_at.timestamp() * 1e6) if result.dispatched_at else None,
                    int(result.response_at.timestamp() * 1e6) if result.response_at else None,
                    code,
                    identity(result.error_code, 31) if result.error_code else None,
                ),
                identity(command.command_id),
            )

        records.capture(submit)
    sink = timing_sink("COMMANDER")
    if sink is None or result.updated_at is None:
        return
    cmd = result.command
    node = {CommandState.ACCEPTED: "T20", CommandState.EXECUTING: "T21"}.get(result.state, "T24")
    stamp = result.updated_at
    at = int(stamp.timestamp()) * 1_000_000_000 + stamp.microsecond * 1000
    sink.timing(
        device=cmd.spec.device_id,
        signal=node,
        at=at,
        revision=cmd.spec.config_reference,
        request=cmd.request_id,
        command=cmd.command_id,
        detail={node: str(at), "state": result.state.value},
        abnormal=result.state is CommandState.UNKNOWN,
    )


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
