"""隔离十机复测。复用已鉴权的 EM 客户端和同实例的实时 decision 流。"""

from __future__ import annotations

import asyncio
import time
from collections.abc import AsyncIterator, Mapping
from dataclasses import dataclass
from uuid import uuid4

from contracts import energy_manager_pb2 as em
from contracts import energy_manager_pb2_grpc as rpc

_PERIOD_NS = 200_000_000


@dataclass(frozen=True, slots=True)
class SwitchReceipt:
    """同机单调钟记录发送与返回，服务端 UTC 处理时间另存。"""

    slot: int
    request_id: str
    sent_ns: int
    processed_utc_ns: int
    returned_ns: int
    due_ns: int


async def switch_at_boundary(
    api: rpc.EnergyManagerServiceAsyncStub,
    decisions: AsyncIterator[Mapping[str, object]],
    *,
    metadata: tuple[tuple[str, str], ...],
    begin_ns: int,
    first_due_ns: int,
    generation: int,
    first_slot: int,
    slot: int,
    not_before_ns: int,
) -> SwitchReceipt:
    """仅用于同机仿真。BEGIN、首槽 due 和调用下界均为预先固定的单调时刻。

    调用方先核验实例与配置，按原顺序提供该实例的 decision 载荷。
    超时或回执异常必须判失败，禁止补发或调整原计划。
    """
    if slot not in (30, 60) or not 0 <= first_due_ns - begin_ns < _PERIOD_NS:
        raise ValueError("invalid reentry plan")
    due = first_due_ns + slot * _PERIOD_NS
    if not begin_ns + slot * _PERIOD_NS <= not_before_ns < due:
        raise ValueError("switch outside fixed boundary")
    previous = first_slot + slot - 1
    async with asyncio.timeout((due - time.monotonic_ns()) / 1e9):
        async for row in decisions:
            if row["generation"] != generation:
                raise RuntimeError("EM generation changed")
            index = row["slot_index"]
            if type(index) is not int or index > previous:
                raise RuntimeError("previous slot not confirmed")
            if index != previous or row["decision"] == "SUBMITTING":
                continue
            deadline = row["deadline_monotonic"]
            if (
                row["decision"] != "SUBMITTED"
                or row["skipped_before"] != 0
                or row["errors"]
                or not isinstance(deadline, float)
                or abs(round(deadline * 1e9) - due) > 1
            ):
                raise RuntimeError("previous slot invalid")
            break
        else:
            raise RuntimeError("decision stream ended")
        while (remaining := not_before_ns - time.monotonic_ns()) > 0:
            await asyncio.sleep(remaining / 1e9)
        request = em.SetControlEnabledRequest(
            request_id=uuid4().hex,
            scope=em.CONTROL_SCOPE_DEVICE,
            device_id="WTG_SIM10",
            channel=em.CONTROL_CHANNEL_BOTH,
            enabled=slot == 60,
        )
        sent = time.monotonic_ns()
        if sent >= due:
            raise TimeoutError("missed switch boundary")
        response = await api.SetControlEnabled(
            request, metadata=metadata, timeout=(due - sent) / 1e9
        )
        returned = time.monotonic_ns()
    if returned >= due:
        raise TimeoutError("late switch confirmation")
    if (
        response.request_id != request.request_id
        or not response.accepted
        or response.effective_enabled != request.enabled
        or not response.HasField("processed_at")
        or response.processed_at.ToNanoseconds() <= 0
    ):
        raise RuntimeError("unconfirmed device switch")
    return SwitchReceipt(
        slot, request.request_id, sent, response.processed_at.ToNanoseconds(), returned, due
    )
