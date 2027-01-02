"""Collector process entrypoint using Configuration SQLite runtime RPC."""

from __future__ import annotations

import argparse
import asyncio
import gc
import importlib.util
import json
import logging
import signal
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import grpc

from collector.application.acquisition import AcquisitionPlan, CollectorAcquisition
from collector.application.telemetry import CollectorTelemetry
from collector.infrastructure.adapters.inbound.grpc.service import (
    CollectorCommonService,
    CollectorRpcService,
)
from collector.infrastructure.adapters.outbound.dispatch import Limits
from collector.infrastructure.adapters.outbound.metrics_publisher import CollectorMetricsPublisher
from collector.infrastructure.adapters.outbound.publisher import CollectorPublisher
from collector.infrastructure.adapters.outbound.redis_sender import RedisSender
from collector.infrastructure.runtime_config import collector_plan
from contracts import collector_pb2_grpc, common_pb2_grpc
from contracts import configuration_pb2 as config_pb
from core.application import ProtocolPort, ProtocolRegistry
from core.application.runtime_reload import (
    EffectiveConfiguration,
    RestartRequiredError,
    RuntimeReloadManager,
)
from core.domain import Device, PointTable
from core.infrastructure.executor import configure_default_thread_pool
from core.infrastructure.process_gc import freeze_startup_objects
from core.infrastructure.protocol import ADSDriver, IEC104Driver
from core.infrastructure.protocol.modbus.driver import PollModbusDriver as ModbusDriver
from core.infrastructure.rpc_auth import (
    ScopedBearerInterceptor,
    load_role_tokens,
    method_scopes,
)
from core.infrastructure.runtime_config import (
    CurrentRuntimeConfig,
    RuntimeBootstrap,
    get_runtime_config,
)

_LOG = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class CollectorCandidate:
    source: CurrentRuntimeConfig
    plan: AcquisitionPlan


def _parameters(source: CurrentRuntimeConfig) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for field in source.config.collector.service_parameters.fields:
        kind = field.value.WhichOneof("kind")
        if kind is None:
            raise ValueError(f"invalid Collector parameter {field.column}")
        result[field.column] = getattr(field.value, kind)
    return result


def _static_signature(source: CurrentRuntimeConfig) -> tuple[object, ...]:
    dto = source.config.collector
    base = dto.service
    params = _parameters(source)
    # Permission switches are safe to hot-apply: switch_task_state recomputes
    # per-device permission and forces a runtime STOP where the persistent
    # enable is gone. serv_collector_view exposes farm_enabled/effective_enabled
    # as derived columns, so they must be excluded here or a Farm/Service enable
    # toggle would masquerade as a static change and demand a restart.
    for hot_parameter in (
        "enabled",
        "farm_enabled",
        "effective_enabled",
        "read_timeout_s",
        "connect_timeout_s",
        "watchdog_interval_s",
        "shutdown_timeout_s",
        "health_timeout_s",
        "max_staleness_ms",
        "queue_capacity",
        "max_samples_per_batch",
        "max_batch_bytes",
        "enqueue_timeout_s",
        "metrics_enabled",
        "metrics_windows_s",
        "metrics_publish_interval_s",
        "metrics_max_staleness_s",
        "metrics_event_capacity",
        "metrics_pending_capacity",
    ):
        params.pop(hot_parameter, None)
    return (
        base.service_id,
        base.hostname,
        base.bind_host,
        base.port,
        base.farm_id,
        dto.broker.SerializeToString(deterministic=True),
        dto.reliable_stream,
        tuple(
            x.SerializeToString(deterministic=True)
            for x in (*dto.redis_targets, *dto.redis_sources, *source.config.policies)
        ),
        tuple((t.id, t.interval_ms) for t in dto.tasks if t.requires_ack),
        tuple(
            (d.device_id, d.group, d.model_id)
            for d in dto.devices
            if any(t.requires_ack for t in dto.tasks)
        ),
        tuple(sorted(params.items())),
        tuple(sorted((t.id, t.requires_ack) for t in dto.tasks if t.model_id)),
    )


def build_publisher(
    initial: CurrentRuntimeConfig, plan: AcquisitionPlan, telemetry: CollectorTelemetry
) -> CollectorPublisher:
    """在启动前按各设备冻结周期计算可靠容量，包含在途帧。"""
    config = initial.config.collector
    settings = _parameters(initial)
    limits = Limits.parse(settings)
    intervals = {t.id: t.interval_ms for t in config.tasks if t.requires_ack}
    window = limits.reliable_buffer_minutes * 60000
    capacity = sum(
        (window + intervals[d.task_id] - 1) // intervals[d.task_id]
        for d in plan.devices
        if d.task_id in intervals
    )
    if intervals and not config.reliable_stream:
        raise ValueError("缺少可靠流")
    if config.redis_sources and int(settings.get("max_staleness_ms") or 500) != 500:
        raise ValueError("实时输入有效期必须为500ms")
    return CollectorPublisher(
        limits=limits,
        stream=config.reliable_stream,
        live_tasks=frozenset(),
        reliable_capacity=max(1, capacity),
        shutdown_timeout_s=plan.shutdown_timeout,
        redis_senders=tuple(
            RedisSender(initial.config, target, limits, telemetry)
            for target in config.redis_targets
        ),
        servers=[f"nats://{config.broker.hostname}:{config.broker.port}"],
        site_id=config.farm.farm_id,
        collector_id=config.service.service_id,
        delivery="reliable",
        confirmed_tasks=frozenset(intervals),
        max_staleness_ms=int(settings.get("max_staleness_ms", 500)),
        capacity=int(settings["queue_capacity"]),
        max_samples_per_batch=int(settings["max_samples_per_batch"]),
        max_batch_bytes=int(settings["max_batch_bytes"]),
        enqueue_timeout_s=float(settings["enqueue_timeout_s"]),
        telemetry=telemetry,
    )


async def serve(bootstrap: RuntimeBootstrap | None = None) -> None:
    bootstrap = bootstrap or RuntimeBootstrap.from_environment()
    delay = 0.5
    failures = 0
    while True:
        try:
            initial = await get_runtime_config(bootstrap, config_pb.SERVICE_COLLECTOR)
            break
        except (grpc.RpcError, OSError, TimeoutError) as exc:
            # No stale/local configuration fallback. Readiness is impossible
            # until the authoritative Configuration RPC returns a valid DTO.
            _LOG.warning("Collector is waiting for Configuration: %s", exc)
            failures += 1
            await asyncio.sleep(delay)
            delay = min(10.0, delay * 2)
    # Invalid Configuration DTO is a deterministic error, not a DNS outage.
    plan = collector_plan(initial.config)
    config = initial.config.collector
    settings = _parameters(initial)
    configure_default_thread_pool(int(settings["max_workers"]))
    windows = json.loads(settings["metrics_windows_s"])
    telemetry = CollectorTelemetry(
        event_limit=int(settings["metrics_event_capacity"]),
        windows_seconds=tuple(windows),
        enabled=bool(settings["metrics_enabled"]),
        publish_interval_s=float(settings["metrics_publish_interval_s"]),
        max_staleness_s=float(settings["metrics_max_staleness_s"]),
        pending_capacity=int(settings["metrics_pending_capacity"]),
    )
    publisher = build_publisher(initial, plan, telemetry)
    registry = ProtocolRegistry()
    registry.register("ads", ADSDriver)
    registry.register("modbus", ModbusDriver)
    registry.register("iec104", IEC104Driver)

    def driver(device: Device, table: PointTable) -> ProtocolPort:
        return registry.create(device.endpoint, table, device.protocol_options)

    metrics_publisher = CollectorMetricsPublisher(
        servers=[f"nats://{config.broker.hostname}:{config.broker.port}"],
        collector_id=bootstrap.service_id,
        site_id=config.farm.farm_id,
        telemetry=telemetry,
        delivery_mode="unified",
    )
    acquisition = CollectorAcquisition(
        driver, publisher, telemetry=telemetry, metrics_subject=metrics_publisher
    )
    effective = EffectiveConfiguration(
        source=initial,
        resource=CollectorCandidate(initial, plan),
        loaded_at=datetime.now(UTC),
    )
    static_signature = _static_signature(initial)

    async def fetch() -> CurrentRuntimeConfig:
        return await get_runtime_config(bootstrap, config_pb.SERVICE_COLLECTOR)

    async def prepare(source: CurrentRuntimeConfig) -> CollectorCandidate:
        candidate = CollectorCandidate(
            source=source, plan=await asyncio.to_thread(collector_plan, source.config)
        )
        if _static_signature(source) != static_signature:
            raise RestartRequiredError(
                "Collector connection, listener or runtime parameters changed"
            )
        return candidate

    async def activate(candidate: CollectorCandidate) -> None:
        values = _parameters(candidate.source)
        windows = tuple(json.loads(values["metrics_windows_s"]))
        # Validate resource policy while the old generation remains active.
        # The synchronous commit callback executes after old changed Sessions
        # settle but before the new generation is visible or allowed to sample.
        telemetry.validate_policy(
            event_limit=int(values["metrics_event_capacity"]),
            windows_seconds=windows,
            publish_interval_s=float(values["metrics_publish_interval_s"]),
            max_staleness_s=float(values["metrics_max_staleness_s"]),
            pending_capacity=int(values["metrics_pending_capacity"]),
        )

        def apply_runtime() -> None:
            old = _parameters(manager.current.source)
            try:
                # Publish policy and telemetry change in one no-await barrier.
                # On failure, restore both previous policies before the
                # acquisition generation is allowed to become visible.
                publisher.reconfigure(
                    max_staleness_ms=int(values.get("max_staleness_ms") or 500),
                    capacity=int(values["queue_capacity"]),
                    max_samples_per_batch=int(values["max_samples_per_batch"]),
                    max_batch_bytes=int(values["max_batch_bytes"]),
                    enqueue_timeout_s=float(values["enqueue_timeout_s"]),
                )
                telemetry.reconfigure(
                    enabled=bool(values["metrics_enabled"]),
                    event_limit=int(values["metrics_event_capacity"]),
                    windows_seconds=windows,
                    publish_interval_s=float(values["metrics_publish_interval_s"]),
                    max_staleness_s=float(values["metrics_max_staleness_s"]),
                    pending_capacity=int(values["metrics_pending_capacity"]),
                )
            except Exception:
                publisher.reconfigure(
                    max_staleness_ms=int(old.get("max_staleness_ms") or 500),
                    capacity=int(old["queue_capacity"]),
                    max_samples_per_batch=int(old["max_samples_per_batch"]),
                    max_batch_bytes=int(old["max_batch_bytes"]),
                    enqueue_timeout_s=float(old["enqueue_timeout_s"]),
                )
                telemetry.reconfigure(
                    enabled=bool(old["metrics_enabled"]),
                    event_limit=int(old["metrics_event_capacity"]),
                    windows_seconds=tuple(json.loads(old["metrics_windows_s"])),
                    publish_interval_s=float(old["metrics_publish_interval_s"]),
                    max_staleness_s=float(old["metrics_max_staleness_s"]),
                    pending_capacity=int(old["metrics_pending_capacity"]),
                )
                raise
            metrics_publisher.refresh()

        await acquisition.switch_task_state(
            candidate.plan,
            revision=candidate.source.config_hash,
            apply_runtime=apply_runtime,
        )

    async def discard(_candidate: CollectorCandidate) -> None:
        return None

    async def close_old(_previous: CollectorCandidate) -> None:
        return None

    manager: RuntimeReloadManager[CollectorCandidate] = RuntimeReloadManager(
        effective,
        fetch=fetch,
        prepare=prepare,
        activate=activate,
        discard=discard,
        close_old=close_old,
    )
    scopes = method_scopes(
        "windhub.collector.CollectorService",
        {
            "ListDevices",
            "GetDevice",
            "ListPoints",
            "GetPoint",
            "ReadPoints",
            "ListTasks",
            "GetTask",
            "GetPublishingStatus",
        },
        {"StartTask", "StopTask", "InterrogateDevice"},
    )
    authorizer = ScopedBearerInterceptor(
        load_role_tokens("COLLECTOR", ("query", "control", "config")),
        scopes,
    )
    server = grpc.aio.server(interceptors=[authorizer])
    common_pb2_grpc.add_CommonServiceServicer_to_server(
        CollectorCommonService(bootstrap.service_id, manager, acquisition, publisher, telemetry),
        server,
    )
    collector_pb2_grpc.add_CollectorServiceServicer_to_server(
        CollectorRpcService(manager, acquisition, publisher),
        server,
    )
    host = config.service.bind_host
    endpoint = f"[{host}]:{config.service.port}" if ":" in host else f"{host}:{config.service.port}"
    if not server.add_insecure_port(endpoint):
        raise RuntimeError("Collector cannot bind gRPC endpoint")
    stopped = asyncio.Event()
    loop = asyncio.get_running_loop()
    for signum in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(signum, stopped.set)
    started_acquisition = False
    started_server = False
    started_metrics = False
    gc.callbacks.append(telemetry.observe_gc)
    try:
        await acquisition.start(plan, revision=initial.config_hash)
        # 在首次就绪前回收初始化期间的临时对象，保留自动 GC。
        gc.collect(2)
        configure_poll_gc(len(plan.devices))
        started_acquisition = True
        if acquisition.errors:
            _LOG.warning("Collector degraded devices: %s", acquisition.errors)
        await metrics_publisher.start()
        started_metrics = True
        await server.start()
        started_server = True
        _LOG.info("Collector %s listening at %s", bootstrap.service_id, endpoint)
        if failures:
            _LOG.info(
                "%s CONFIGURATION_RECOVERED service=%s failures=%d config_hash=%s",
                "Collector",
                bootstrap.service_id,
                failures,
                initial.config_hash,
            )
        del initial, effective, config, plan  # 热更新后由运行时持有当前配置。
        await stopped.wait()
    finally:
        gc.callbacks.remove(telemetry.observe_gc)
        try:
            if started_server:
                await server.stop(grace=5)
        finally:
            try:
                if started_metrics:
                    await metrics_publisher.stop()
            finally:
                if started_acquisition:
                    await acquisition.stop()


def configure_poll_gc(devices: int) -> None:
    """按并发规模容纳短命请求，保留自动分代回收与外部更高阈值。"""
    young, middle, old = gc.get_threshold()
    threshold = min(8192, devices * 64)
    if gc.isenabled() and 0 < young < threshold:
        gc.set_threshold(threshold, middle, old)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="windhub-collector")
    parser.add_argument("--configuration-endpoint")
    parser.add_argument("--service-id")
    args = parser.parse_args(argv)
    freeze_startup_objects()
    logging.basicConfig(level=logging.INFO)
    try:
        if args.configuration_endpoint is None and args.service_id is None:
            bootstrap = RuntimeBootstrap.from_environment()
        elif args.configuration_endpoint and args.service_id:
            endpoint = args.configuration_endpoint
            host, separator, port = endpoint.partition(":")
            if (
                args.service_id.strip() != args.service_id
                or host != "configuration"
                or separator != ":"
                or not port.isascii()
                or not port.isdecimal()
                or not 1 <= int(port) <= 65535
            ):
                raise ValueError("invalid Collector runtime bootstrap arguments")
            bootstrap = RuntimeBootstrap(
                service_id=args.service_id,
                configuration_endpoint=endpoint,
            )
        else:
            raise ValueError("both --service-id and --configuration-endpoint are required")
        if importlib.util.find_spec("uvloop") is not None:
            import uvloop

            asyncio.run(serve(bootstrap), loop_factory=uvloop.new_event_loop)
        else:
            asyncio.run(serve(bootstrap))
    except (ValueError, RuntimeError, OSError, grpc.RpcError) as exc:
        _LOG.error("Collector process stopped: %s", exc)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
