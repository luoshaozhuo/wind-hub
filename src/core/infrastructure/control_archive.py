"""Optional asynchronous Storage transport. It has no access to control RPCs."""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import time
from collections import deque
from typing import Any
from uuid import uuid4

import grpc

from contracts import storage_service_pb2 as pb
from contracts import storage_service_pb2_grpc as rpc
from core.infrastructure.service_endpoint import validate_service_endpoint

_LOG = logging.getLogger(__name__)


class ControlArchive:
    """Keep source clocks and immutable evidence keys across transport retries."""

    def __init__(self, role: str, farm: str) -> None:
        self.role = role
        self.mode = os.getenv("WIND_HUB_TRACE_MODE", "basic")
        if self.mode not in ("basic", "full", "incident", "off"):
            raise ValueError("invalid trace mode")
        self._recent: deque[dict[str, Any]] = deque(maxlen=256)
        self._until = 0.0
        self.farm = farm
        self.instance = uuid4().hex
        self.sequence = 0
        self.dropped = 0
        self.confirmed = 0
        self._audit_ack = os.getenv("WIND_HUB_TRACE_LOG_ACK") == "1"
        self._endpoint = os.getenv("WIND_HUB_TRACE_ENDPOINT", "")
        self._token = os.getenv(f"WIND_HUB_STORAGE_{role}_TOKEN", "")
        self._queue: asyncio.Queue[pb.ControlRecord] = asyncio.Queue(4096)
        self._task: asyncio.Task[None] | None = None
        if self._endpoint or self._token:
            validate_service_endpoint(self._endpoint)
            if len(self._token) < 32 or not self._token.isascii() or " " in self._token:
                raise ValueError("incomplete control archive binding")

    def start(self) -> None:
        """启用时在控制循环之外启动唯一发送任务。"""
        if self._endpoint and self._task is None:
            self._task = asyncio.create_task(self._run(), name="control-archive")
            if self.mode != "off":
                _active[asyncio.get_running_loop(), self.role] = self
        elif not self._endpoint:
            _LOG.info("Control archive disabled for instance %s", self.instance)

    def timing(
        self,
        *,
        device: str,
        signal: str,
        at: int,
        detail: dict[str, Any],
        revision: str,
        cycle: str = "",
        request: str = "",
        command: str = "",
        verbose: bool = False,
        abnormal: bool = False,
    ) -> None:
        """记录一组同批时标。诊断拥塞时预留至少一半队列给原有业务证据。"""
        if self._task is None or self.mode == "off" or (verbose and self.mode == "basic"):
            return
        try:
            value = json.dumps(detail, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
            if len(value.encode()) > 4000 or self._queue.qsize() >= self._queue.maxsize // 2:
                self.dropped += 1
                if self.dropped & (self.dropped - 1) == 0:
                    _LOG.warning("Timing gap instance=%s dropped=%d", self.instance, self.dropped)
                return
            item: dict[str, Any] = {
                "device": device,
                "stage": self.role.lower() + "_timing",
                "signal": signal,
                "value": value,
                "source_ns": at,
                "unit": "json",
                "revision": revision,
                "cycle": cycle,
                "request": request,
                "command": command,
            }
            if self.mode == "incident":
                if abnormal:
                    self._until = time.monotonic() + 5
                    while self._recent and self._queue.qsize() < self._queue.maxsize // 2:
                        self.offer(**self._recent.popleft())
                elif verbose and time.monotonic() > self._until:
                    self._recent.append(item)
                    return
            self.offer(**item)
        except (ValueError, TypeError, OverflowError):
            self.dropped += 1
            _LOG.warning("Timing encoding gap instance=%s", self.instance)

    def offer(
        self,
        *,
        device: str,
        stage: str,
        signal: str,
        value: float | int | bool | str,
        source_ns: int,
        unit: str,
        revision: str,
        cycle: str = "",
        request: str = "",
        command: str = "",
        trial: str = "",
        round_no: int = 0,
        quality: str = "GOOD",
    ) -> None:
        """Never wait on a full queue or manufacture a device timestamp."""
        if self._task is None:
            return
        self.sequence += 1
        key = f"{self.instance}:{self.sequence}:{signal}"
        record = pb.ControlRecord(
            farm_id=self.farm,
            device_id=device,
            instance_id=self.instance,
            stage=stage,
            source_ns=source_ns,
            received_ns=time.time_ns(),
            seq=self.sequence,
            clock_source="UTC",
            sync_quality="UNKNOWN",
            resolution_ns=1000,
            config_hash=revision,
            cycle_id=cycle,
            request_id=request,
            command_id=command,
            trial_id=trial,
            round_no=round_no,
            signal_id=signal,
            unit=unit,
            quality=quality,
            evidence_id=hashlib.sha256(key.encode()).hexdigest(),
        )
        if isinstance(value, bool):
            record.value.value_bool = value
        elif isinstance(value, str):
            record.value.value_text = value
        elif isinstance(value, float):
            record.value.value_f64 = value
        elif 0 <= value < 2**64:
            record.value.value_u64 = value
        elif -(2**63) <= value < 0:
            record.value.value_i64 = value
        else:
            self._gap([record])
            return
        try:
            self._queue.put_nowait(record)
        except asyncio.QueueFull:
            self._gap([record])

    def _gap(self, records: list[pb.ControlRecord]) -> None:
        self.dropped += len(records)
        _LOG.warning(
            "Control evidence gap instance=%s first=%d last=%d count=%d",
            self.instance,
            records[0].seq,
            records[-1].seq,
            len(records),
        )

    async def _run(self) -> None:
        async with grpc.aio.insecure_channel(self._endpoint) as channel:
            stub = rpc.StorageServiceStub(channel)
            while True:
                batch = [await self._queue.get()]
                while not self._queue.empty() and len(batch) < 64:
                    batch.append(self._queue.get_nowait())
                pending = batch
                try:
                    attempt = 0
                    while pending:
                        if attempt:
                            await asyncio.sleep(0.1 * 2 ** min(attempt, 4))
                        attempt += 1
                        try:
                            ack = await stub.AppendControl(
                                pb.ControlBatch(records=pending),
                                metadata=(("authorization", f"Bearer {self._token}"),),
                                timeout=2,
                            )
                        except grpc.RpcError as exc:
                            if exc.code() in (
                                grpc.StatusCode.UNAVAILABLE,
                                grpc.StatusCode.DEADLINE_EXCEEDED,
                                grpc.StatusCode.RESOURCE_EXHAUSTED,
                            ):
                                if attempt in (1, 4) or attempt % 30 == 0:
                                    _LOG.warning(
                                        "Control archive retry=%d status=%s queued=%d",
                                        attempt,
                                        exc.code(),
                                        self._queue.qsize(),
                                    )
                                continue
                            _LOG.error("Control archive rejected: %s", exc.code())
                            break
                        if len(ack.item_status) != len(pending):
                            break
                        if self._audit_ack:
                            allowed = {"stored", "duplicate", "retryable", "conflict"}
                            _LOG.info(
                                "Control archive ack instance=%s items=%s",
                                self.instance,
                                ",".join(
                                    f"{r.seq}:{status if status in allowed else 'invalid'}"
                                    for r, status in zip(pending, ack.item_status, strict=True)
                                ),
                            )
                        retry = []
                        for record, result in zip(pending, ack.item_status, strict=True):
                            if result == "retryable":
                                retry.append(record)
                            elif result in {"stored", "duplicate"}:
                                self.confirmed += 1
                            else:
                                self._gap([record])
                        pending = retry
                finally:
                    if pending:
                        self._gap(pending)
                    for _ in batch:
                        self._queue.task_done()

    async def close(self) -> None:
        """Bound shutdown even when the archive is unreachable."""
        if self._task is None:
            return
        key = (asyncio.get_running_loop(), self.role)
        if _active.get(key) is self:
            del _active[key]
        self._recent.clear()
        try:
            await asyncio.wait_for(self._queue.join(), timeout=5)
        except TimeoutError:
            _LOG.warning("Control archive shutdown backlog=%d", self._queue.qsize())
        finally:
            self._task.cancel()
            await asyncio.gather(self._task, return_exceptions=True)
            self._task = None
            while not self._queue.empty():
                remaining: list[pb.ControlRecord] = []
                while not self._queue.empty() and len(remaining) < 64:
                    remaining.append(self._queue.get_nowait())
                    self._queue.task_done()
                self._gap(remaining)
            _LOG.info(
                "Control archive final instance=%s produced=%d confirmed=%d dropped=%d",
                self.instance,
                self.sequence,
                self.confirmed,
                self.dropped,
            )


_active: dict[tuple[asyncio.AbstractEventLoop, str], ControlArchive] = {}


def timing_sink(role: str) -> ControlArchive | None:
    """同进程同事件循环内，仅按生产角色取得独立授权的记录器。"""
    return _active.get((asyncio.get_running_loop(), role)) if _active else None


def start_timing(role: str, farm: str = "") -> ControlArchive | None:
    """仅对显式配置独立生产者凭据的适配器打开追溯。"""
    if not os.getenv(f"WIND_HUB_STORAGE_{role}_TOKEN") or os.getenv("WIND_HUB_TRACE_MODE") == "off":
        return None
    scope = farm or os.environ["WIND_HUB_TRACE_FARM_ID"]
    if not scope or scope == "*":
        raise ValueError("invalid timing farm")
    archive = ControlArchive(role, scope)
    archive.start()
    return archive
