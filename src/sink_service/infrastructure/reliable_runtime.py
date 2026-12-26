"""Current durable Sink Delivery: broker-confirmed Kafka, safe ACK and DLQ.

No versioned Repository, YAML Snapshot or compatibility fallbacks. Durable
JetStream ownership and the physical Kafka producer are retained until a
confirmed settlement; unknown results are redelivered, never silently ACKed.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import logging
import time
from collections import deque
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import nats
from google.protobuf.message import DecodeError
from nats.aio.client import Client
from nats.js.api import AckPolicy, ConsumerConfig
from nats.js.errors import NotFoundError

from contracts import acquisition_frame as frame
from contracts import configuration_pb2 as pb
from contracts.sample_batch import SampleBatch, SampleItem
from contracts.scalar_codec import decode_scalar
from core.configuration.iec104_history import historical_point_readable
from core.configuration.semantic_archive import SemanticBindingArchive
from core.configuration.semantic_identity import (
    delivery_table,
    device_config_identity,
    point_table_identity,
)
from core.domain.ordered_record import PREFIX, OrderedRecord
from core.domain.protocol_types import normalize_protocol_scalar_type
from sink_service.application.business_projection import HistoricalPointTable
from sink_service.application.delivery_point import DeliveryPoint, project_cycle
from sink_service.application.latency_window import LatencyWindow
from sink_service.application.output_quota import OutputQuota
from sink_service.application.ports.reliable import ReliableMessagePort
from sink_service.application.reliable_engine import ReliableDeliveryEngine
from sink_service.application.reliable_limits import reliable_limits
from sink_service.domain.value_objects.delivery_definition import DeliveryDefinition
from sink_service.infrastructure.adapters.inbound.reliable_message import (
    BoundedPull,
)
from sink_service.infrastructure.adapters.outbound.kafka_wire import (
    encode_kafka_wide,
)
from sink_service.infrastructure.adapters.outbound.realtime_adapters import KafkaOutput
from sink_service.infrastructure.recovery_window import confirm_offset, verify_target_binding
from sink_service.infrastructure.runtime_config import (
    RuntimeDelivery,
    RuntimeSinkPlan,
    bind_projection,
)

_LOG = logging.getLogger(__name__)


def _js_name(value: Any) -> str:
    if isinstance(value, str):
        return value.lower()
    name = getattr(value, "name", None)
    if isinstance(name, str):
        return name.lower()
    raise ValueError("unrecognized JetStream storage or retention declaration")


def _historical_readable_points(table: pb.RuntimePointTable) -> frozenset[str]:
    """Select monitorable columns; the archived full-table identity is unchanged."""
    return frozenset(
        point.point_name
        for point in table.points
        if historical_point_readable(table.protocol, point)
    )


class CurrentReliableDeliveryRuntime(ReliableDeliveryEngine):
    """One serial JetStream Durable Consumer and one Kafka Device-wide ACK owner."""

    def __init__(
        self,
        *,
        source: RuntimeSinkPlan,
        delivery: RuntimeDelivery,
        target: pb.RuntimeSinkTarget,
        points_by_device: dict[str, frozenset[str]],
        archive: SemanticBindingArchive,
        layouts: dict[str, frame.Layout] | None = None,
    ) -> None:
        if delivery.mode != "reliable" or target.target_type != "kafka":
            raise ValueError("Reliable source must target Kafka")
        self._definition = DeliveryDefinition(
            delivery_id=delivery.delivery_id,
            sink_id=delivery.sink_id,
            channel="reliable",
            desired_state="START" if delivery.enabled else "STOP",
        )
        self._selector = {
            "wind_farm_id": source.farm_id,
            "collector_id": delivery.collector_id,
            "points_by_device": points_by_device,
            "layouts": layouts or {},
            "collector_task_id": delivery.collector_task_id,
            "point_group": delivery.point_group,
            "source_interval_ms": delivery.options.get("source_interval_ms", 0),
            "sampling_multiplier": delivery.options.get("sampling_multiplier", 1),
        }
        self._data_level = delivery.data_level
        self._archive = archive
        self._projections: dict[tuple[str, str], HistoricalPointTable] = {}
        self._config_hash = source.config_hash
        settings = source.service_settings
        super().__init__(self)
        self._nats = {
            "servers": [f"nats://{source.broker_address}"],
            "reliable_stream": str(settings["reliable_stream"]),
            "reliable_subject": str(settings["reliable_subject"]),
            "dead_letter_stream": str(settings["dead_letter_stream"]),
            "dead_letter_subject": str(
                delivery.options.get("dead_letter_subject") or settings["dead_letter_subject"]
            ),
            "dlq_max_bytes": int(settings["dlq_max_bytes"]),
            "dlq_max_age_seconds": int(settings["dlq_max_age_seconds"]),
            "max_samples_per_batch": int(settings["max_samples_per_batch"]),
            "max_batch_bytes": int(settings["max_batch_bytes"]),
            "connect_timeout_ms": int(settings["connect_timeout_ms"]),
            "max_reconnect_interval_ms": int(settings["max_reconnect_interval_ms"]),
        }
        if not points_by_device or any(not point_ids for point_ids in points_by_device.values()):
            raise ValueError("Reliable Device PointGroup is empty")
        ext = {field.column: decode_scalar(field.value) for field in target.target_parameters}
        try:
            bootstrap = json.loads(ext["bootstrap_servers"])
        except (TypeError, ValueError, KeyError) as exc:
            raise ValueError("Kafka bootstrap_servers must be a JSON list") from exc
        if (
            not isinstance(bootstrap, list)
            or not bootstrap
            or any(not isinstance(item, str) or not item for item in bootstrap)
        ):
            raise ValueError("Kafka bootstrap_servers must contain addresses")
        # Configuration ScalarFields can encode BOOLEAN as bool or 0/1 int.
        # Both representations must fail closed for false and malformed values.
        idempotence = ext.get("enable_idempotence")
        if ext.get("acks") != "all" or type(idempotence) not in (bool, int) or idempotence != 1:
            raise ValueError("Reliable Kafka requires acks=all and enable_idempotence=1")
        if ext.get("business_duplicate_policy") == "require_dedup":
            raise ValueError("Kafka cross-restart exactly-once identity is not proven")
        self.output_quota: OutputQuota | None = None
        self._servers = bootstrap
        self._topic = str(ext["topic"])
        self._source_epoch = ""
        self.target_binding: tuple[Path, str] | None = None
        self._target_epoch: tuple[str, str] | None = None
        self.confirmed_keys: set[str] = set()
        self.recovery_matches: dict[str, dict[str, Any]] = {}
        self._adapter = KafkaOutput(
            servers=bootstrap,
            topic=self._topic,
            timeout_ms=int(ext["write_timeout_ms"]),
        )
        self._reliable = reliable_limits(settings, delivery.options, int(ext["write_timeout_ms"]))
        self._stop = asyncio.Event()
        self._task: asyncio.Task[None] | None = None
        self._client: Client | None = None
        self._subscription: BoundedPull | None = None
        self.last_error = ""
        self.received_total = 0
        self.received_batches_total = 0
        self.acknowledged_batches_total = 0
        self.filtered_ack_batches_total = 0
        self.filtered_ack_values_total = 0
        self._confirmed_samples: deque[dict[str, str]] = deque(maxlen=4)
        self.rejected_batches_total = 0
        self.input_values_total = 0
        self.delivered_total = 0
        self._backlog: int | None = None
        self._active_io = False
        self._next_replay_at = 0.0
        self.failed_total = 0
        self.write_success_total = 0
        self.reliable_source_fetch_seconds_total = 0.0
        self.reliable_source_fetch_operations_total = 0
        self.reliable_encode_seconds_total = 0.0
        self.reliable_encode_operations_total = 0
        self.reliable_write_seconds_total = 0.0
        self.reliable_write_operations_total = 0
        self.reliable_source_ack_seconds_total = 0.0
        self.reliable_source_ack_operations_total = 0
        self.kafka_lock_seconds_total = 0.0
        self.kafka_metadata_seconds_total = 0.0
        self.kafka_submit_seconds_total = 0.0
        self.kafka_confirm_seconds_total = 0.0
        self.kafka_timed_writes_total = 0
        self.quota_global_seconds_total = 0.0
        self.quota_physical_seconds_total = 0.0
        self.quota_native_seconds_total = 0.0
        self.quota_timed_writes_total = 0
        self.latency_window = LatencyWindow(window_ms=settings["metrics_window_ms"])
        self.retry_total = 0
        self.dlq_total = 0
        self.dlq_invalid_batches_total = 0
        self._started_at = datetime.now(UTC)
        self._source_near_limit = False
        self._capacity_alarm = ""
        self._starvation_alarm = ""
        self._last_capacity_check = 0.0
        self._last_backlog_progress = time.monotonic()

    @property
    def io_inflight(self) -> bool:
        return self._active_io

    @staticmethod
    def _durable_id(delivery_id: str) -> str:
        return "wh_" + hashlib.sha256(delivery_id.encode("utf-8")).hexdigest()[:36]

    def acknowledged_matches(
        self, stream_created: object, consumer_created: object, floor: int
    ) -> set[str]:
        """仅凭同代连续 ACK 水位收缩，不用本地发送结果替代。"""
        if (
            stream_created is None
            or consumer_created is None
            or type(floor) is not int
            or floor < 0
        ):
            return set()
        epoch = f"{stream_created}/{consumer_created}"
        if epoch != self._source_epoch:
            return set()
        return {
            key
            for key, row in self.recovery_matches.items()
            if row["delivery"] == self._definition.delivery_id
            and row["source_epoch"] == epoch
            and row["config_hash"] == self._config_hash
            and row["sequence"] <= floor
        }

    async def _verify_target(self) -> None:
        """每次读取 Broker 身份；连接重建、停止再启动均不自动改绑。"""
        target = await self._adapter.topic_identity()
        if self._target_epoch is None:
            if self.target_binding:
                if any(
                    row["delivery"] == self._definition.delivery_id
                    and (
                        row["topic"] != self._topic
                        or (row["cluster_id"], row["topic_id"]) != target
                    )
                    for row in self.recovery_matches.values()
                ):
                    raise RuntimeError("reliable settlement target generation mismatch")
                directory, service = self.target_binding
                await asyncio.to_thread(
                    verify_target_binding,
                    directory,
                    service,
                    self._definition.sink_id,
                    self._topic,
                    target,
                )
            self._target_epoch = target
        if target != self._target_epoch:
            raise RuntimeError("Kafka generation mismatch")

    async def start(self) -> None:
        if self._task is not None:
            raise RuntimeError("Reliable consumer already started")
        await self._adapter.open()
        client: Client | None = None
        try:
            await self._verify_target()
            client = await nats.connect(
                servers=self._nats["servers"],
                allow_reconnect=True,
                max_reconnect_attempts=-1,
                connect_timeout=self._nats["connect_timeout_ms"] / 1000,
                reconnect_time_wait=self._nats["max_reconnect_interval_ms"] / 1000,
            )
            self._client = client
            js = client.jetstream()
            stream = await js.stream_info(self._nats["reliable_stream"])
            prefix = self._nats["reliable_subject"]
            if f"{prefix}.>" not in (stream.config.subjects or []):
                raise ValueError("JetStream history subjects do not cover Collector records")
            if (
                _js_name(stream.config.storage) != "file"
                or _js_name(stream.config.discard) != "old"
                or _js_name(stream.config.retention) != "limits"
                or (stream.config.max_bytes or 0) <= 0
                or (stream.config.max_age or 0) <= 0
            ):
                raise ValueError(
                    "history Stream must have finite file-based Limits retention and DiscardOld"
                )
            dead = await js.stream_info(self._nats["dead_letter_stream"])
            if (
                self._nats["dead_letter_subject"] not in (dead.config.subjects or [])
                or _js_name(dead.config.storage) != "file"
                or _js_name(dead.config.discard) != "new"
                or _js_name(dead.config.retention) != "limits"
                or dead.config.max_bytes != self._nats["dlq_max_bytes"]
                or dead.config.max_age != self._nats["dlq_max_age_seconds"]
            ):
                raise ValueError("DLQ Stream is not durable and capacity-bounded")
            subject = (
                f"{prefix}.{self._selector['wind_farm_id']}.{self._selector['collector_id']}.>"
            )
            devices = tuple(self._selector["points_by_device"])
            if task := self._selector.get("collector_task_id"):
                subject = subject.removesuffix(">") + f"{task}.*"
            elif len(devices) == 1:
                subject = (
                    f"{prefix}.{self._selector['wind_farm_id']}."
                    f"{self._selector['collector_id']}.{devices[0]}"
                )
            durable = self._durable_id(self._definition.delivery_id)
            try:
                current = await js.consumer_info(self._nats["reliable_stream"], durable)
            except NotFoundError:
                current = None
            limit = self._reliable["pull_max_messages"]
            stream_name = self._nats["reliable_stream"]

            def matches(config: ConsumerConfig) -> bool:
                return (
                    config.filter_subject == subject
                    and not config.deliver_subject
                    and config.ack_policy == AckPolicy.EXPLICIT
                    and config.max_deliver == -1
                    and abs((config.ack_wait or 0) - self._reliable["ack_wait_seconds"]) <= 1e-6
                )

            if current is None:
                await js.add_consumer(
                    stream_name,
                    config=ConsumerConfig(
                        durable_name=durable,
                        filter_subject=subject,
                        ack_policy=AckPolicy.EXPLICIT,
                        ack_wait=float(self._reliable["ack_wait_seconds"]),
                        max_deliver=-1,
                        max_ack_pending=limit,
                    ),
                )
            elif not matches(current.config):
                raise ValueError("JetStream Durable configuration requires explicit migration")
            elif current.config.max_ack_pending != limit:
                # 仅调整可变额度。保留原 Durable 的过滤范围、未确认责任及消费位置。
                await js.add_consumer(
                    stream_name, config=current.config.evolve(max_ack_pending=limit)
                )
            actual = await js.consumer_info(stream_name, durable)
            if not matches(actual.config) or actual.config.max_ack_pending != limit:
                raise ValueError("JetStream Durable did not bind requested source")
            self._source_epoch = (
                f"{getattr(stream, 'created', None)}/{getattr(actual, 'created', None)}"
            )
            self.confirmed_keys.clear()
            for row in self.recovery_matches.values():
                if row["delivery"] == self._definition.delivery_id and (
                    row["config_hash"] != self._config_hash
                    or row["sink"] != self._definition.sink_id
                    or row["topic"] != self._topic
                    or (row["cluster_id"], row["topic_id"]) != self._target_epoch
                    or row["durable"] != durable
                    or row["stream"] != stream_name
                    or row.get("source_epoch") != self._source_epoch
                    or None in (getattr(stream, "created", None), getattr(actual, "created", None))
                ):
                    raise RuntimeError("reliable settlement source generation mismatch")
            if self.recovery_matches:
                self.confirmed_keys.update(
                    self.acknowledged_matches(
                        stream.created, actual.created, actual.ack_floor.stream_seq
                    )
                )
            self._subscription = BoundedPull(
                client,
                stream_name,
                durable,
                messages=limit,
                size=self._reliable["pull_max_bytes"],
                wait_ms=self._reliable["pull_max_wait_ms"],
            )
            self._backlog = actual.num_pending + actual.num_ack_pending
            self._last_backlog_progress = time.monotonic()
            self._stop.clear()
            self._task = asyncio.create_task(
                self._run(), name=f"sink-reliable:{self._definition.delivery_id}"
            )
        except BaseException:
            self._subscription = None
            self._client = None
            try:
                if client is not None:
                    await client.close()
            finally:
                await self._adapter.close()
            raise

    async def stop(self) -> None:
        self._stop.set()
        errors: list[Exception] = []
        task = self._task
        if task is not None:
            try:
                await asyncio.shield(task)
            except asyncio.CancelledError:
                # External cancellation is not proof that the native Kafka
                # Future has settled. Complete the worker's own shutdown.
                owner = asyncio.current_task()
                if owner is not None:
                    owner.uncancel()
                try:
                    await asyncio.shield(task)
                except asyncio.CancelledError:
                    # The source runner itself was cancelled. It has settled
                    # locally, but source ACK and target effects remain UNKNOWN.
                    errors.append(RuntimeError("Reliable source task was cancelled"))
                except Exception as exc:
                    errors.append(exc)
            except Exception as exc:
                errors.append(exc)
            finally:
                if task.done():
                    self._task = None
        if self._task is not None:
            raise RuntimeError("Reliable source task remains unsettled")
        # Never leak Producer or JetStream ownership because _run failed.
        try:
            await asyncio.shield(self._adapter.close())
        except Exception as exc:
            errors.append(exc)
        if self._client is not None:
            try:
                await asyncio.shield(self._client.close())
            except Exception as exc:
                errors.append(exc)
            else:
                self._client = None
                self._subscription = None
        if self._unresolved:
            errors.append(RuntimeError("unresolved native Kafka delivery"))
        if errors:
            raise ExceptionGroup("Reliable Sink shutdown had errors", errors)

    async def _fetch_messages(self) -> list[ReliableMessagePort]:
        if self._subscription is None:
            raise RuntimeError("JetStream Durable is not bound")
        if self.output_quota is not None and self.output_quota.quarantined_for_sink(
            self._definition.sink_id
        ):
            # 终态未知时不再消耗源投递次数，保留 Durable，等待受控结算。
            self.last_error = "KAFKA_CONFIRM_UNKNOWN: endpoint quarantined"
            await self._stop.wait()
            return []
        return await self._subscription.fetch()

    def _identity(self, message: ReliableMessagePort, payload: bytes) -> dict[str, Any]:
        if self._target_epoch is None:
            raise RuntimeError("unbound Kafka generation")
        if payload.startswith(PREFIX):
            decoded = OrderedRecord.decode(payload)
            record = {"record_id": decoded.record_id, "batch_id": decoded.origin}
        else:
            record = json.loads(payload)
        delivery = self._definition.delivery_id
        return {
            "delivery": delivery,
            "durable": self._durable_id(delivery),
            "stream": self._nats["reliable_stream"],
            "source_epoch": self._source_epoch,
            "cluster_id": self._target_epoch[0],
            "topic_id": self._target_epoch[1],
            "sequence": message.metadata.stream_sequence,
            "config_hash": self._config_hash,
            "sink": self._definition.sink_id,
            "topic": self._topic,
            "batch_id": record["batch_id"],
            "record_id": record["record_id"],
            "sha256": hashlib.sha256(payload).hexdigest(),
        }

    def stop_window(self) -> list[dict[str, Any]]:
        """与当前事件循环同步冻结接纳，仅保存未完成源确认的候选记录。"""
        self._stop.set()
        return self.candidates()

    def candidates(self) -> list[dict[str, Any]]:
        """快照含准备提交、写入在途及回执不明的身份，不能据此认定已经写入。"""
        pending = {
            id(item): item
            for item in self._window
            if (item.staged or item.submitted) and not item.finished
        }
        pending.update((id(item), item) for item in self._unresolved)
        return [self._identity(item.message, item.payload) for item in pending.values()]

    def _requires_readback(self, message: ReliableMessagePort) -> bool:
        if not self.recovery_matches:
            return False
        durable = self._durable_id(self._definition.delivery_id)
        key = f"{durable}/{self._nats['reliable_stream']}/{message.metadata.stream_sequence}"
        return key in self.recovery_matches

    async def _previously_written(self, message: ReliableMessagePort, payload: bytes) -> bool:
        durable = self._durable_id(self._definition.delivery_id)
        match = self.recovery_matches.get(
            f"{durable}/{self._nats['reliable_stream']}/{message.metadata.stream_sequence}"
        )
        if match is None:
            raise RuntimeError("recovery proof disappeared")
        row = self._identity(message, payload)
        if any(match.get(k) != v for k, v in row.items()):
            raise RuntimeError("reliable settlement identity mismatch")
        if match["state"] == "NOT_WRITTEN":
            return False
        try:
            await confirm_offset(self._servers, match, payload)
        except Exception as exc:
            # 读回失败不能误入永久错误的 DLQ 分支。
            raise RuntimeError("independent Kafka readback unavailable") from exc
        _LOG.info(
            "Verified prior Kafka delivery=%s seq=%d partition=%d offset=%d",
            row["delivery"],
            row["sequence"],
            match["partition"],
            match["offset"],
        )
        return True

    async def _encode_kafka_wide(
        self, batch: SampleBatch, items: tuple[SampleItem, ...]
    ) -> tuple[bytes, ...]:
        """One complete record, with exact historic semantic pin before Kafka write."""
        if items != batch.samples:
            raise ValueError("reliable Kafka cannot split a source device cycle")
        try:
            binding = self._archive.load(batch.device_config_id, batch.point_table_id)
        except (
            FileNotFoundError,
            IsADirectoryError,
            NotADirectoryError,
            PermissionError,
            DecodeError,
            ValueError,
        ) as exc:
            # The batch names an exact immutable semantic identity. Do not
            # NAK forever on a permanently uninterpretable source record:
            # ReliableDeliveryEngine transfers it to durable DLQ first.
            # Only permanent deployment/config states are caught here; a
            # transient I/O fault (EIO/EBUSY/ENOSPC) must stay on the NAK
            # path rather than be misread as corrupt history.
            raise ValueError("historical semantic binding is missing or invalid") from exc
        if (
            binding.device.device_id != batch.device_id
            or binding.device.device_type != batch.device_type
            or binding.device.farm_id != batch.wind_farm_id
        ):
            raise ValueError("source SampleBatch device identity conflicts with archive")
        # Resolve full source columns from the immutable historical PointTable,
        # not the selected Task PointGroup or the items themselves.
        physical_points = _historical_readable_points(binding.point_table)
        point_types = {
            point.point_name: (
                point.dtype
                if self._data_level == "business"
                else normalize_protocol_scalar_type(
                    binding.point_table.protocol, point.raw_dtype
                ).value
            )
            for point in binding.point_table.points
            if point.point_name in physical_points
        }
        historical_group = frozenset(
            point.point_name
            for point in binding.point_table.points
            if point.point_name in physical_points
            and (
                self._selector["point_group"] == "all"
                or self._selector["point_group"] in point.point_groups
            )
        )
        if historical_group != physical_points and not self._selector.get("collector_task_id"):
            raise ValueError("Kafka Task PointGroup must cover the entire historical PointTable")
        if frozenset(item.point_id for item in items) != physical_points:
            raise ValueError("Kafka source batch is missing historical physical columns")
        if historical_group != physical_points:
            if historical_group != self._selector["points_by_device"][batch.device_id]:
                raise ValueError("分发列与历史绑定不一致")
            projected = delivery_table(binding.point_table, self._selector["point_group"])
            items = tuple(item for item in items if item.point_id in historical_group)
            point_types = {k: v for k, v in point_types.items() if k in historical_group}
            batch = batch.model_copy(
                update={
                    "samples": items,
                    "device_config_id": device_config_identity(binding.device, projected),
                    "point_table_id": point_table_identity(projected),
                }
            )
        business_values = None
        if self._data_level == "business":
            # 每批仍读取并验证归档；相同语义身份无需重复构建整个运行域。
            identity = (batch.device_config_id, batch.point_table_id)
            history = self._projections.get(identity)
            if history is None:
                history = bind_projection(binding.device, binding.point_table, *identity)
                if len(self._projections) >= 16:
                    del self._projections[next(iter(self._projections))]
                self._projections[identity] = history
            try:
                business_values = {
                    item.sample_id: history.project(item.point_id, item.value) for item in items
                }
            except Exception as exc:
                raise ValueError(f"permanent BUSINESS projection failure: {exc}") from exc
        # The Kafka point_id always identifies the immutable source column.
        # 业务身份与单位由消费端的不可变任务解析。
        names = tuple(sorted(point_types, key=str.encode))
        payload = encode_kafka_wide(
            project_cycle(batch, items, self._data_level, business_values),
            device_config_id=batch.device_config_id,
            physical_points=names,
            point_types=point_types,
            delivery_id=(
                self._definition.delivery_id if self._selector.get("collector_task_id") else None
            ),
        )
        # The Kafka Producer's physical Builder has a stricter ceiling than
        # the Collector's source NATS batch. Detect a permanently impossible
        # atomic record BEFORE any Broker submission. The application engine
        # transfers the complete original message to durable DLQ on ValueError.
        if (
            len(payload) + len(batch.wind_farm_id.encode()) + len(batch.device_id.encode()) + 65
            > self._reliable["max_record_bytes"]
        ):
            raise ValueError("permanent Kafka device Record exceeds physical Builder capacity")
        return (payload,)

    async def _dead_letter(
        self,
        message: Any,
        reason: str,
        *,
        sample: DeliveryPoint | None = None,
    ) -> None:
        client = self._client
        if client is None:
            raise RuntimeError("JetStream disconnected")
        config = self._nats
        js = client.jetstream()
        stream = await js.stream_info(config["dead_letter_stream"])
        if config["dead_letter_subject"] not in (stream.config.subjects or []):
            raise ValueError("DLQ Stream does not cover dead-letter subject")
        if _js_name(stream.config.storage) != "file":
            raise ValueError("DLQ Stream must use file storage")
        if _js_name(stream.config.discard) != "new":
            raise ValueError("DLQ Stream must reject overflow")
        native = message.raw
        metadata = native.metadata
        identity = (
            f"{self._definition.delivery_id}:{metadata.stream}:"
            f"{metadata.consumer}:{metadata.sequence.stream}:"
            f"{sample.sample_id if sample is not None else 'invalid-batch'}"
        ).encode()
        dead_letter_id = hashlib.sha256(identity).hexdigest()
        source: Any = None
        try:
            source = json.loads(native.data)
            sample_id = source.get("sample_id", "") if isinstance(source, dict) else ""
        except (UnicodeError, ValueError):
            sample_id = ""
        batch_id = source.get("batch_id", "") if isinstance(source, dict) else ""
        if sample is not None:
            sample_id = sample.sample_id
        payload = native.data
        observed_at = datetime.now(UTC).isoformat()
        # Invalid source batches can approach NATS MaxPayload. Split into
        # independently acknowledged DLQ records; source ACK follows ALL parts.
        chunk_size = 256 * 1024
        chunks = [
            payload[offset : offset + chunk_size] for offset in range(0, len(payload), chunk_size)
        ] or [b""]
        new_record = False
        for index, chunk in enumerate(chunks):
            part_id = hashlib.sha256(f"{dead_letter_id}:{index}".encode("ascii")).hexdigest()
            record = {
                "dead_letter_id": dead_letter_id,
                "part_id": part_id,
                "part_index": index,
                "part_count": len(chunks),
                "delivery_id": self._definition.delivery_id,
                "sample_id": sample_id[:128] if isinstance(sample_id, str) else "",
                "batch_id": batch_id[:128] if isinstance(batch_id, str) else "",
                "payload_sha256": hashlib.sha256(payload).hexdigest(),
                "config_revision": self._config_hash,
                "subject": native.subject,
                "source_stream": metadata.stream,
                "consumer": metadata.consumer,
                "source_sequence": metadata.sequence.stream,
                "source_timestamp": metadata.timestamp.astimezone(UTC).isoformat(),
                "payload_base64": base64.b64encode(chunk).decode("ascii"),
                "classification": "PERMANENT",
                "reason": reason[:1024],
                "first_failed_at": observed_at,
                "last_failed_at": observed_at,
            }
            encoded = json.dumps(
                record, ensure_ascii=False, allow_nan=False, separators=(",", ":")
            ).encode("utf-8")
            ack = await js.publish(
                config["dead_letter_subject"],
                encoded,
                headers={"Nats-Msg-Id": part_id},
                timeout=5,
            )
            if ack.stream != config["dead_letter_stream"]:
                raise ValueError("DLQ PubAck confirms unexpected Stream")
            if not getattr(ack, "duplicate", False):
                new_record = True
        if new_record:
            if sample is None:
                self.dlq_invalid_batches_total += 1
            else:
                self.dlq_total += 1

    async def _check_capacity(self) -> None:
        """Poll Broker-owned capacity every 10 s; never mutate Streams."""
        client = self._client
        if client is None or not client.is_connected:
            self._capacity_alarm = "SOURCE_CAPACITY_UNKNOWN: Broker disconnected"
            return
        cfg = self._nats
        try:
            js = client.jetstream()
            source = await js.stream_info(cfg["reliable_stream"])
            dead_letter = await js.stream_info(cfg["dead_letter_stream"])
            alarms: list[str] = []
            for label, stream in (("SOURCE", source), ("DLQ", dead_letter)):
                cap = stream.config.max_bytes
                if cap is None or cap <= 0:
                    alarms.append(f"{label}_CAPACITY_UNKNOWN: no finite MaxBytes")
                elif label == "SOURCE":
                    # Limits 流会正常滚动，单纯接近容量只告警，不长期降级健康消费者。
                    near = stream.state.bytes >= cap * 0.9
                    if near and not self._source_near_limit:
                        _LOG.warning(
                            "SOURCE_CAPACITY_RISK: %s >=90%% of MaxBytes", cfg["reliable_stream"]
                        )
                    self._source_near_limit = near
                elif stream.state.bytes >= cap * 0.9:
                    alarms.append(f"{label}_CAPACITY_RISK: >=90% of MaxBytes")
            info = await js.consumer_info(
                cfg["reliable_stream"], self._durable_id(self._definition.delivery_id)
            )
            if info.ack_floor and source.state.first_seq > info.ack_floor.stream_seq + 1:
                # 多设备过滤可能产生正常序号空洞，不能把序号差当作确切丢失条数。
                alarms.append(
                    f"SOURCE_RETENTION_RISK: first={source.state.first_seq} "
                    f"ack_floor={info.ack_floor.stream_seq}"
                )
            alarm = "; ".join(alarms)
            if alarm and alarm != self._capacity_alarm:
                _LOG.warning("Reliable %s: %s", self._definition.delivery_id, alarm)
            self._capacity_alarm = alarm
        except Exception as exc:
            self._capacity_alarm = f"SOURCE_CAPACITY_UNKNOWN: {exc}"
