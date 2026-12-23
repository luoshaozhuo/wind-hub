"""只读订阅 EM 执行证据。断流、跨代和歧义均不得推定试验归属。"""

import asyncio
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass
from threading import Lock
from typing import Any

import grpc
from google.protobuf.message import DecodeError

from contracts import common_pb2 as common
from contracts import common_pb2_grpc as wire
from contracts import energy_manager_pb2 as em
from core.infrastructure.service_endpoint import validate_service_endpoint
from energy_evaluator.infrastructure.adapters.outbound.ledger import Fact


@dataclass(frozen=True)
class Dispatch:
    revision: str
    device: str
    channel: int
    cycle: str
    request: str
    command: str
    submitted: int
    dispatched: int
    trial: str
    round_no: int
    applied: bool


class ExecutionFeed:
    """仅保留有物理下发时间的子命令，同一命令的后续更新替换早期状态。"""

    def __init__(self, endpoint: str, token: str, service: str, farm: str, limit: int) -> None:
        validate_service_endpoint(endpoint)
        if (
            not service
            or not farm
            or limit < 1
            or (len(token) < 32 or not token.isascii() or not token.isprintable() or " " in token)
        ):
            raise ValueError("缺少 EM 只读身份或订阅范围")
        self.endpoint = endpoint
        self.metadata = (("authorization", "Bearer " + token),)
        self.service = service
        self.farm = farm
        self.limit = limit
        self.lock = Lock()
        self.records: OrderedDict[tuple[str, str], Dispatch] = OrderedDict()

    def accept(self, frame: common.WatchFrame) -> None:
        update = em.CommandExecutionUpdate()
        if not frame.data.Unpack(update):
            raise ValueError("执行帧类型错误")
        if (
            not update.cycle_id
            or not update.request_id
            or (not frame.config_hash or update.dispatch_config_hash != frame.config_hash)
        ):
            return
        with self.lock:
            for child in update.items:
                if not child.command_id or not child.HasField("dispatched_at"):
                    continue
                key = (update.request_id, child.command_id)
                self.records[key] = Dispatch(
                    frame.config_hash,
                    child.device_id,
                    child.channel,
                    update.cycle_id,
                    update.request_id,
                    child.command_id,
                    update.submitted_at.ToNanoseconds(),
                    child.dispatched_at.ToNanoseconds(),
                    update.trial_id,
                    update.round_index,
                    child.io_settled and child.progress == em.COMMAND_PROGRESS_APPLIED,
                )
                self.records.move_to_end(key)
                if len(self.records) > self.limit:
                    self.records.popitem(last=False)

    def attach(self, fact: Fact, revision: str) -> None:
        """同对象同通道，执行时刻必须位于目标变化的两个采样时刻之间。"""
        detail = fact.detail
        s = detail.summary
        if s.target_scope != "DEVICE" or s.event_type != "tracking" or s.key.farm_id != self.farm:
            return
        signal = next(
            b
            for b in fact.snapshot.task.options.signal_bindings
            if b.device_id == s.target_id and b.role == "target"
        )
        channel = channel_for_unit(signal.unit)
        at = s.window.start.ToNanoseconds()
        with self.lock:
            matches = [
                r
                for r in self.records.values()
                if r.device == s.target_id
                and r.channel == channel
                and r.revision == revision
                and at - signal.period_ms * 1_000_000 < r.dispatched <= at
            ]
        attach_dispatch(fact, matches)

    async def observe(self, report: Callable[[str], None]) -> None:
        """订阅失败仅影响证据，不阻止独立消费。"""
        request = common.WatchRequest(topic="energy_manager.control_execution")
        request.filter.Pack(em.ControlExecutionWatchFilter(farm_id=self.farm))
        while True:
            try:
                async with grpc.aio.insecure_channel(self.endpoint) as channel:
                    stub: Any = wire.CommonServiceStub(channel)
                    info = await stub.GetServiceInfo(
                        common.Empty(), metadata=self.metadata, timeout=5
                    )
                    if (
                        info.service_id != self.service
                        or info.process_role != "energy_manager"
                        or (not info.runtime_instance_id or info.contract_version != "1")
                    ):
                        raise ValueError("EM 服务身份错误")
                    last = 0
                    async for frame in stub.Watch(request, metadata=self.metadata):
                        if (
                            frame.topic != request.topic
                            or frame.runtime_instance_id != info.runtime_instance_id
                            or frame.sequence != last + 1
                            or not frame.HasField("data")
                        ):
                            raise ValueError("执行证据中断")
                        last = frame.sequence
                        self.accept(frame)
            except (ValueError, DecodeError, grpc.RpcError):
                report("EXECUTION_WATCH_INTERRUPTED")
            finally:
                with self.lock:
                    self.records.clear()
            await asyncio.sleep(2)


def channel_for_unit(unit: str) -> int | None:
    """业务点与指令可分别使用 SI 基本单位与千倍单位。"""
    if unit in {"W", "watt", "kW", "kilowatt"}:
        return em.CONTROL_CHANNEL_P
    if unit in {"var", "kvar", "kilovar"}:
        return em.CONTROL_CHANNEL_Q
    return None


def attach_dispatch(fact: Fact, matches: list[Dispatch]) -> None:
    """在线及历史共用归属及计时规则，不从单独的控制目标推断成功。"""
    detail = fact.detail
    s = detail.summary
    at = s.window.start.ToNanoseconds()
    if (
        len(matches) != 1
        or not matches[0].applied
        or bool(matches[0].trial) != bool(matches[0].round_no)
        or not matches[0].cycle
        or not matches[0].request
    ):
        m = detail.timing_evidence.add(name="dispatch_age_ms", unit="ms")
        m.quality, m.reason = "unavailable", "UNRESOLVED_EXECUTION"
        m.observed_at.CopyFrom(s.window.start)
        return
    record = matches[0]
    detail.cycle_ids.append(record.cycle)
    detail.request_ids.append(record.request)
    detail.command_ids.append(record.command)
    if record.trial and record.round_no:
        s.trial_id, s.round_index = record.trial, record.round_no
    for name, begin, end in (
        ("dispatch_age_ms", record.dispatched, at),
        ("submit_to_dispatch_ms", record.submitted, record.dispatched),
    ):
        m = detail.timing_evidence.add(name=name, unit="ms")
        m.observed_at.CopyFrom(s.window.start)
        if 0 < begin <= end:
            m.value, m.quality = (end - begin) / 1_000_000, "estimated"
        else:
            m.quality, m.reason = "unavailable", "MISSING_OR_UNORDERED_CLOCK"
