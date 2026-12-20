"""独立订阅 EM 两类 Watch。丢帧或撤权终止连接。"""

import asyncio
import queue
import threading
import time
from collections.abc import AsyncIterator
from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse
from starlette.datastructures import State

from web_server.domain.exceptions import Reason, require
from web_server.infrastructure.adapters.inbound.access import authorize
from web_server.infrastructure.adapters.inbound.energy import EM
from web_server.infrastructure.adapters.inbound.routes import Protected
from web_server.infrastructure.adapters.outbound.config_codec import effective
from web_server.infrastructure.adapters.outbound.rpc import binding, connection
from web_server.infrastructure.persistence.store import digest, encode, now

router = APIRouter(route_class=Protected)
CONTROL = "energy_manager.device_control"
EXECUTION = "energy_manager.control_execution"


def evidence(frame: Any, farm: str, device: str) -> list[Any]:
    from contracts import energy_manager_pb2 as em

    records: list[dict[str, Any]] = []
    received = str(time.time_ns())

    def add(
        stage: str,
        source: Any,
        cycle: Any,
        signal: str,
        value: Any,
        unit: str,
        quality: str,
        request: str = "",
        command: str = "",
        trial: str = "",
        round_no: int = 0,
    ) -> None:
        ident = [
            frame.runtime_instance_id,
            frame.topic,
            frame.sequence,
            device,
            len(records),
            signal,
        ]
        records.append(
            {
                "farm_id": farm,
                "device_id": device,
                "instance_id": frame.runtime_instance_id,
                "stage": stage,
                "source_ns": str(source.ToNanoseconds()) if source.ByteSize() else None,
                "received_ns": received,
                "seq": str(frame.sequence),
                "clock_source": "UTC",
                "sync_quality": "UNKNOWN",
                "resolution_ns": "1000",
                "config_hash": frame.config_hash,
                "cycle_id": cycle,
                "request_id": request,
                "command_id": command,
                "trial_id": trial,
                "round_no": round_no,
                "signal_id": signal,
                "unit": unit,
                "quality": quality,
                "value": value,
                "evidence_id": digest(encode(ident)),
            }
        )

    if frame.topic == EXECUTION:
        update = em.CommandExecutionUpdate()
        require(frame.data.Unpack(update), Reason.INVALID_RECEIPT)
        for item in update.items:
            require(item.device_id == device, Reason.INVALID_RECEIPT)
            for field, stage, source in (
                ("submitted_at", "output", update),
                ("dispatched_at", "dispatch", item),
            ):
                if (
                    update.HasField("submitted_at")
                    if source is update
                    else item.HasField("dispatched_at")
                ):
                    add(
                        stage,
                        getattr(source, field),
                        update.cycle_id,
                        field,
                        None,
                        "",
                        item.outcome or em.CommandProgress.Name(item.progress),
                        update.request_id,
                        item.command_id,
                        update.trial_id,
                        update.round_index,
                    )
        return records

    observation = em.EnergyControlObservation()
    require(frame.data.Unpack(observation), Reason.INVALID_RECEIPT)

    def sample(cycle: Any, name: str, data: Any, stage: str) -> None:
        key = data.value.WhichOneof("kind")
        value = getattr(data.value, key) if key and data.valid else None
        add(
            stage,
            data.source_timestamp,
            cycle,
            name,
            value if isinstance(value, int | float) else None,
            data.unit,
            em.DataQuality.Name(data.quality).removeprefix("DATA_QUALITY_"),
        )

    if observation.HasField("calculation"):
        calc = observation.calculation
        for entry in calc.inputs:
            sample(calc.cycle_id, entry.name, entry.sample, "sample")
        for entry in calc.intermediate_values:
            sample(calc.cycle_id, entry.name, entry.sample, "compute")
    else:
        cycle = observation.allocation
        for state in cycle.device_states:
            require(state.device_id == device, Reason.INVALID_RECEIPT)
            for descriptor, value in state.ListFields():
                if isinstance(value, em.SampledValue):
                    sample(cycle.cycle_id, descriptor.name, value, "sample")
        for output in cycle.allocations:
            require(output.device_id == device, Reason.INVALID_RECEIPT)
            for key, unit in (("p_set_kw", "kW"), ("q_set_kvar", "kvar")):
                if (
                    output.HasField("p_set_kw")
                    if key == "p_set_kw"
                    else output.HasField("q_set_kvar")
                ):
                    add(
                        "compute",
                        cycle.snapshot_at,
                        cycle.cycle_id,
                        key,
                        getattr(output, key),
                        unit,
                        "GOOD" if cycle.feasible else "UNCERTAIN",
                    )
    return records


@router.get("/observations")
def subscribe(r: Request, farm_id: str, device_ids: str) -> StreamingResponse:
    from contracts import energy_manager_pb2 as em

    authorize(r, farm_id)
    target = binding(r, farm_id, EM)
    model, version, _ = effective(target, farm_id)
    require(device_ids in model.device_ids, Reason.FORBIDDEN)
    topics = r.query_params.getlist("topics")
    require(sorted(topics) == sorted([CONTROL, EXECUTION]))
    pending: queue.Queue[dict[str, Any]] = queue.Queue(
        maxsize=r.app.state.config.get("stream_queue_frames", 256)
    )
    stopped = threading.Event()
    streams = {}

    def pump(topic: str) -> None:
        try:
            with connection(target, "Watch", common=True) as (rpc, factory, metadata):
                request = factory(topic=topic)
                if topic == CONTROL:
                    request.filter.Pack(
                        em.DeviceControlWatchFilter(
                            scope=em.SUBSCRIPTION_SCOPE_DEVICE,
                            device_ids=[device_ids],
                            include_inputs=True,
                            include_intermediate=True,
                            include_output=True,
                            channel=em.CONTROL_CHANNEL_BOTH,
                        )
                    )
                else:
                    request.filter.Pack(
                        em.ControlExecutionWatchFilter(
                            farm_id=farm_id,
                            device_ids=[device_ids],
                            channel=em.CONTROL_CHANNEL_BOTH,
                        )
                    )
                stream = rpc(request, metadata=metadata, timeout=1800)
                streams[topic] = stream
                if stopped.is_set():
                    stream.cancel()
                    return
                for frame in stream:
                    if stopped.is_set():
                        return
                    require(
                        frame.topic == topic
                        and frame.config_hash == version
                        and frame.HasField("data"),
                        Reason.CONFLICT,
                    )
                    pending.put_nowait(
                        {
                            "farm_id": farm_id,
                            "device_id": device_ids,
                            "service_id": target["id"],
                            "topic": topic,
                            "sequence": str(frame.sequence),
                            "config_hash": version,
                            "runtime_instance_id": frame.runtime_instance_id,
                            "records": evidence(frame, farm_id, device_ids),
                        }
                    )
        except Exception:
            stopped.set()
        finally:
            stopped.set()

    async def stream_events() -> AsyncIterator[bytes]:
        seen: set[str] = set()
        try:
            for topic in topics:
                threading.Thread(target=pump, args=(topic,), daemon=True).start()
            while not stopped.is_set():
                async with r.app.state.lock:
                    session = r.app.state.db.execute(
                        "SELECT 1 FROM session WHERE token_hash=? AND revoked_ms IS NULL "
                        "AND expires_ms>? AND last_ms>?",
                        (r.state.sid, now(), now() - 1800000),
                    ).fetchone()
                if not session:
                    return
                try:
                    data = pending.get_nowait()
                except queue.Empty:
                    await asyncio.sleep(0.1)
                    continue
                kind = "data" if data["topic"] in seen else "snapshot"
                seen.add(data["topic"])
                yield b"event: " + kind.encode() + b"\ndata: " + encode(data) + b"\n\n"
            gap = {
                "farm_id": farm_id,
                "device_id": device_ids,
                "reason": "观测中断或发生缺帧，请重建订阅",
            }
            yield b"event: gap\ndata: " + encode(gap) + b"\n\n"
        finally:
            stopped.set()
            for stream in list(streams.values()):
                stream.cancel()

    return StreamingResponse(
        stream_events(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"}
    )


def farm_feed(state: State, farm: str, target: dict[str, Any], stop: threading.Event) -> None:
    """用单独连接追踪场级样本，失联后立即撤下旧快照。"""
    import logging
    import math

    from contracts import energy_manager_pb2 as em

    topic = "energy_manager.farm_statistics"
    while not stop.is_set():
        try:
            _, version, _ = effective(target, farm)
            with connection(target, "Watch", common=True) as (rpc, factory, metadata):
                request = factory(topic=topic, min_emit_interval_ms=500)
                request.filter.Pack(
                    em.FarmStatisticsWatchFilter(farm_id=farm, channel=em.CONTROL_CHANNEL_BOTH)
                )
                for frame in rpc(request, metadata=metadata, timeout=60):
                    if stop.is_set():
                        return
                    packet = em.FarmStatistics()
                    require(
                        frame.topic == topic
                        and frame.HasField("data")
                        and frame.data.Unpack(packet)
                        and packet.farm_id == farm
                        and packet.config_hash == version == frame.config_hash,
                        Reason.CONFLICT,
                    )
                    fields = {}
                    for entry in packet.statistics:
                        sample = entry.sample
                        key = sample.value.WhichOneof("kind")
                        if sample.valid and sample.quality == em.DATA_QUALITY_GOOD and key:
                            value = getattr(sample.value, key)
                            if type(value) in (int, float, bool) and math.isfinite(value):
                                fields[entry.name] = (
                                    value,
                                    sample.source_timestamp.ToMilliseconds(),
                                    sample.unit,
                                )
                    state.energy_feeds[farm] = (version, frame.runtime_instance_id, fields)
        except Exception as exc:
            logging.getLogger(__name__).warning(
                "farm Watch farm=%s error=%s", farm, type(exc).__name__
            )
        finally:
            state.energy_feeds.pop(farm, None)
        stop.wait(3)
