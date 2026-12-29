"""持久化 FIFO。子进程只读历史数据，主进程分段替换并原子记录进度。"""

import multiprocessing as mp
import os
import sqlite3
import time
from collections.abc import Callable
from multiprocessing.connection import Connection
from pathlib import Path
from threading import Event, Thread
from uuid import uuid4

import grpc

from contracts import energy_evaluator_pb2 as pb
from energy_evaluator.application.use_cases.replay import (
    MissingPredecessorError,
    bounds,
    calculate,
    predecessor,
)
from energy_evaluator.domain.services.continuous import Continuous
from energy_evaluator.domain.services.tracking import Tracking
from energy_evaluator.infrastructure.adapters.inbound.business import DeviceSource
from energy_evaluator.infrastructure.adapters.inbound.rpc import Access
from energy_evaluator.infrastructure.adapters.outbound.history import History
from energy_evaluator.infrastructure.adapters.outbound.ledger import (
    ConflictError,
    Fact,
    Ledger,
    algorithm_hash,
    digest,
    encode,
    micros,
)
from energy_evaluator.infrastructure.adapters.outbound.queries import authorized_window
from energy_evaluator.infrastructure.bindings import Binding
from energy_evaluator.infrastructure.service import Service
from energy_evaluator.infrastructure.storage_scan import read, tracking

type Job = tuple[Binding, DeviceSource, int, int]
ACTIVE = ("QUEUED", "RUNNING", "PAUSED")


def compute(history: History, job: Job, revision: str, *, preview: bool) -> tuple[list[Fact], str]:
    binding, device, left, right = job
    plan = binding.plan
    start, end = bounds(plan, left, right)
    rows = read(history, binding, device, start, end)
    gap = ""
    try:
        events = calculate(plan, left, right, rows)
    except MissingPredecessorError as exc:
        if not preview or not isinstance(plan, Tracking):
            raise
        # 沿用在线逐事件校验，前驱不足的片段永远不能整体替换。
        facts = tracking(binding, plan, rows, left, right).facts
        gap = f"MISSING_PREDECESSOR {exc}"
    else:
        facts = [Fact.from_event(binding.snapshot, e) for e in events]
    for fact in facts:
        history.attach_control(
            fact, revision, start, predecessor(rows, micros(fact.detail.summary.window.start))
        )
    return facts, gap


def _child(history: History, pipe: Connection, revision: str, preview: bool) -> None:
    """spawn 不继承活动 SQLite 连接。每次只接收一个独立分段。"""
    with pipe:
        os.nice(10)
        while True:
            try:
                job = pipe.recv()
                if job is None:
                    return
                pipe.send(compute(history, job, revision, preview=preview))
            except (grpc.RpcError, ValueError, RuntimeError, ArithmeticError, KeyError) as exc:
                pipe.send(str(exc) if isinstance(exc, ValueError) else type(exc).__name__)
            except EOFError:
                return


class Replays:
    def __init__(self, service: Service, history: History | None) -> None:
        self.service = service
        self.ledger = service.tasks.ledger
        self.history = history
        self.stop = Event()
        self.wake = Event()
        self.preview: dict[str, list[pb.EventSummary]] = {}
        with self.ledger.write() as db:
            for row in db.execute(
                "SELECT reply FROM ee_operation WHERE state IN ('RUNNING','PAUSED')"
            ).fetchall():
                op = pb.Operation.FromString(row[0])
                op.state = "QUEUED"
                if not op.request.persist:
                    op.completed_segments = 0
                self._save(db, op)
        self.worker = Thread(target=self._run, name="ee-operations", daemon=True)
        self.worker.start()

    def close(self) -> None:
        self.stop.set()
        self.wake.set()
        self.worker.join()

    def _jobs(
        self, req: pb.RangeRequest, method: str, *, count_only: bool = False
    ) -> tuple[list[Job], str, int]:
        active = self.service.manager.current.resource
        jobs: list[Job] = []
        count = 0
        hashes = [active.config_hash]
        left, right = micros(req.scope.window.start), micros(req.scope.window.end)
        if right > time.time_ns() // 1000:
            raise ValueError("只允许历史区间")
        for target in req.scope.target_ids:
            matches = [
                (f, f.plans[req.task_id, target])
                for f in active.feeds.values()
                if (req.task_id, target) in f.plans
            ]
            if len(matches) != 1:
                raise ValueError("任务或对象不可用")
            feed, binding = matches[0]
            plan = binding.plan
            if binding.snapshot.task.options.target_scope.upper() != req.scope.target_scope:
                raise ValueError("对象层级不符")
            hashes.append(algorithm_hash(binding.snapshot.engine))
            size = 60_000_000
            if method == "StartReplay":
                if self.history is None:
                    raise RuntimeError("未配置 Storage")
                if left < plan.timing.effective_from_ms * 1000 or (
                    plan.timing.effective_to_ms is not None
                    and right > plan.timing.effective_to_ms * 1000
                ):
                    raise ValueError("超出规则有效范围")
                if isinstance(plan, Continuous):
                    bounds(plan, left, right)
                    size = right - left
            count += (right - left + size - 1) // size
            if count > 100000:
                raise OverflowError("操作范围过大")
            if count_only:
                continue
            jobs.extend(
                (binding, feed.devices[plan.source_device], a, min(a + size, right))
                for a in range(left, right, size)
            )
        return jobs, digest(*hashes), count

    def submit(
        self, method: str, request: pb.RangeRequest, access: Access, recheck: Callable[[], None]
    ) -> pb.Operation:
        req = pb.RangeRequest()
        req.CopyFrom(request)
        scope = req.scope
        if (
            not req.task_id
            or not req.request_id.strip()
            or len(req.request_id) > 256
            or req.all_targets == bool(scope.target_ids)
        ):
            raise ValueError("须明确对象或全部对象")
        if method == "DeleteResults" and req.HasField("persist"):
            raise ValueError("删除不接受试算参数")
        if not req.HasField("persist"):
            req.persist = True
        if req.all_targets:
            task = next((t for t in self.service.tasks.config.tasks if t.id == req.task_id), None)
            if task is None:
                raise KeyError(req.task_id)
            scope.target_ids.extend(task.options.target_ids)
            req.all_targets = False
        authorized_window(access.grant, scope)
        key = (access.grant.actor, scope.farm_id, method, req.request_id)
        fingerprint = digest(encode(request).hex())
        with self.ledger.write() as db:
            recheck()
            old = db.execute(
                "SELECT digest,reply FROM ee_operation WHERE actor=? AND farm_id=? "
                "AND method=? AND request_id=?",
                key,
            ).fetchone()
            if old:
                if old[0] != fingerprint:
                    raise ConflictError("请求号冲突")
                previous = pb.Operation.FromString(old[1])
                self._authorize(previous, access)
                return previous
            if (
                db.execute("SELECT count(*) FROM ee_operation WHERE state='QUEUED'").fetchone()[0]
                >= 10
            ):
                raise OverflowError("历史队列已满")
            _, revision, total = self._jobs(req, method, count_only=True)
            op = pb.Operation(
                key=pb.OperationKey(farm_id=scope.farm_id, operation_id=uuid4().hex),
                method=method,
                request=req,
                state="QUEUED",
                total_segments=total,
            )
            db.execute(
                "INSERT INTO ee_operation VALUES(?,?,?,?,?,?,?,?,?,?)",
                (
                    *key,
                    fingerprint,
                    encode(op),
                    time.time_ns() // 1000000,
                    op.key.operation_id,
                    op.state,
                    revision,
                ),
            )
        self.wake.set()
        return op

    @staticmethod
    def _authorize(op: pb.Operation, access: Access) -> None:
        authorized_window(access.grant, op.request.scope)

    @staticmethod
    def _save(db: sqlite3.Connection, op: pb.Operation) -> None:
        db.execute(
            "UPDATE ee_operation SET state=?,reply=? WHERE id=?",
            (op.state, encode(op), op.key.operation_id),
        )

    def get(self, key: pb.OperationKey, access: Access, cancel: bool = False) -> pb.Operation:
        if key.farm_id != access.grant.farm:
            raise PermissionError
        with self.ledger.lock:
            if bool(key.operation_id) == bool(key.start_request_id) or (
                cancel and not key.operation_id
            ):
                raise ValueError("须提供唯一的操作标识")
            if key.operation_id:
                row = self.ledger.db.execute(
                    "SELECT reply,rowid FROM ee_operation WHERE id=? AND farm_id=?",
                    (key.operation_id, key.farm_id),
                ).fetchone()
            else:
                rows = self.ledger.db.execute(
                    "SELECT reply,rowid FROM ee_operation WHERE request_id=? AND "
                    "farm_id=? AND method=? AND id IS NOT NULL",
                    (key.start_request_id, key.farm_id, key.method),
                ).fetchall()
                if len(rows) > 1:
                    raise ConflictError("请求标识有多个来源")
                row = rows[0] if rows else None
            if not row:
                raise KeyError(key.operation_id)
            op = pb.Operation.FromString(row[0])
            self._authorize(op, access)
            if cancel:
                if op.method not in access.methods:
                    raise PermissionError
                if op.state in ACTIVE:
                    op.state = "CANCELLED"
                    with self.ledger.write() as db:
                        self._save(db, op)
                return op
            if op.state == "QUEUED":
                op.queue_position = self.ledger.db.execute(
                    "SELECT count(*) FROM ee_operation WHERE state='QUEUED' AND rowid<=?", (row[1],)
                ).fetchone()[0]
            if not op.request.persist and op.state in {"COMPLETED", "PARTIAL"}:
                if op.key.operation_id not in self.preview:
                    op.reason = f"{op.reason} 试算缓存已过期".strip()
                op.preview.extend(self.preview.get(op.key.operation_id, []))
            return op

    def listing(self, req: pb.OperationQuery, access: Access) -> pb.OperationPage:
        if req.farm_id != access.grant.farm:
            raise PermissionError
        result = pb.OperationPage()
        with self.ledger.lock:
            for row in self.ledger.db.execute(
                "SELECT reply,rowid FROM ee_operation WHERE farm_id=? AND id IS NOT "
                "NULL ORDER BY rowid DESC LIMIT ?",
                (req.farm_id, min(req.limit or 50, 100)),
            ):
                op = pb.Operation.FromString(row[0])
                try:
                    self._authorize(op, access)
                except PermissionError:
                    continue
                if op.state == "QUEUED":
                    op.queue_position = self.ledger.db.execute(
                        "SELECT count(*) FROM ee_operation WHERE state='QUEUED' AND " "rowid<=?",
                        (row[1],),
                    ).fetchone()[0]
                result.items.append(op)
        return result

    def _active(self, op: pb.Operation) -> bool:
        with self.ledger.lock:
            return (
                not self.stop.is_set()
                and self.ledger.db.execute(
                    "SELECT state FROM ee_operation WHERE id=?", (op.key.operation_id,)
                ).fetchone()[0]
                in ACTIVE
            )

    def _run(self) -> None:
        while not self.stop.is_set():
            with self.ledger.lock:
                row = self.ledger.db.execute(
                    "SELECT reply,revision FROM ee_operation WHERE state='QUEUED' "
                    "ORDER BY rowid LIMIT 1"
                ).fetchone()
            if not row:
                self.wake.wait(1)
                self.wake.clear()
                continue
            op = pb.Operation.FromString(row[0])
            try:
                self._execute(op, row[1])
            except Exception as exc:
                with self.ledger.write() as db:
                    if self._active(op):
                        op = pb.Operation.FromString(
                            db.execute(
                                "SELECT reply FROM ee_operation WHERE id=?", (op.key.operation_id,)
                            ).fetchone()[0]
                        )
                        op.state = "PARTIAL" if op.completed_segments else "FAILED"
                        op.reason = str(exc) if isinstance(exc, ValueError) else type(exc).__name__
                        self._save(db, op)
                self.service.record("OPERATION_FAILED")

    def _ready(self, op: pb.Operation) -> bool:
        """按片让出资源。不在持有数据库锁时休眠。"""
        since = time.monotonic()
        while self._active(op):
            pressure = False
            try:
                limit = int(Path("/sys/fs/cgroup/memory.max").read_text())
                used = int(Path("/sys/fs/cgroup/memory.current").read_text())
                pressure = used > limit * 0.85
            except (OSError, ValueError):
                pressure = False
            busy = pressure or self.ledger.online_busy()
            state = "PAUSED" if busy else "RUNNING"
            if op.state != state and (not busy or time.monotonic() - since > 0.5):
                with self.ledger.write() as db:
                    if not self._active(op):
                        return False
                    op.state = state
                    op.reason = ("MEMORY" if pressure else "ONLINE") if busy else ""
                    self._save(db, op)
            if not busy:
                return True
            self.stop.wait(0.25 if pressure else 0.02)
        return False

    def _execute(self, op: pb.Operation, revision: str) -> None:
        req = op.request
        jobs, current, _ = self._jobs(req, op.method)
        if current != revision:
            raise ConflictError("任务配置已改变")
        version = self.service.manager.current.resource.config_hash
        with self.ledger.write() as db:
            if not self._active(op):
                return
            op.state = "RUNNING"
            self._save(db, op)
        ctx = mp.get_context("spawn")
        parent, child = ctx.Pipe()
        proc = None
        preview: list[pb.EventSummary] = []
        try:
            if op.method == "StartReplay":
                proc = ctx.Process(
                    target=_child, args=(self.history, child, version, not req.persist), daemon=True
                )
                proc.start()
                child.close()
            first_gap = ""
            for index, job in enumerate(jobs[op.completed_segments :], op.completed_segments + 1):
                if not self._ready(op):
                    return
                facts = []
                gap = ""
                if proc:
                    parent.send(job)
                    while not parent.poll(0.1):
                        if not self._active(op):
                            return
                    result = parent.recv()
                    failed, _, begin, end = job
                    context = (
                        f"segment={index}/{len(jobs)} target={failed.plan.device} "
                        f"range_us=[{begin},{end})"
                    )
                    if isinstance(result, str):
                        raise ValueError(f"{context} {result}")
                    facts, gap = result
                    if gap:
                        if req.persist:
                            raise ValueError(f"{context} {gap}")
                        first_gap = first_gap or f"{context} {gap}"
                binding, _, left, right = job
                obj = binding.plan.device
                prepared = []
                for fact in facts:
                    summary = fact.detail.summary
                    if (
                        summary.target_id != obj
                        or fact.snapshot != binding.snapshot
                        or not left <= micros(summary.window.start) < right
                    ):
                        raise ValueError("计算结果超出请求范围")
                    prepared.append(
                        Ledger.prepare_result(
                            op.key.operation_id,
                            req.scope.farm_id,
                            fact,
                            left,
                            micros(summary.window.end),
                            False,
                        )
                    )
                if not req.persist:
                    if len(preview) + len(facts) > 256:
                        raise ValueError("试算结果超过256条，请缩短范围")
                    for summary, _ in prepared:
                        summary.key.ClearField("result_id")
                        summary.source = "PREVIEW"
                        preview.append(summary)
                # 一次只提交一个已计算完的片段。在线提交有等待者时先让出写锁。
                while self.ledger.online_busy() and self._active(op):
                    self.stop.wait(0.02)
                with self.ledger.write() as db:
                    if not self._active(op):
                        return
                    if self.service.manager.current.resource.config_hash != version:
                        raise ConflictError("运行配置已变化")
                    if req.persist:
                        params = (req.scope.farm_id, req.task_id, obj, left, right)
                        if db.execute(
                            "SELECT 1 FROM ee_coverage WHERE farm=? AND task=? AND target=? "
                            "AND last>? AND first<? AND status='PENDING' LIMIT 1",
                            params,
                        ).fetchone():
                            raise ConflictError("在线窗口尚未闭合")
                        deleted = db.execute(
                            "DELETE FROM ee_event WHERE farm_id=? AND task_id=? AND "
                            "object_id=? AND start_us>=? AND start_us<?",
                            params,
                        )
                        op.removed += deleted.rowcount
                        for _, values in prepared:
                            Ledger.insert_result(db, values)
                        op.written += len(facts)
                    if not gap:
                        op.completed_segments += 1
                    if index == len(jobs):
                        op.state = "COMPLETED"
                        if first_gap:
                            op.state = "PARTIAL" if preview or op.completed_segments else "FAILED"
                            op.reason = first_gap
                        if not req.persist and op.state != "FAILED":
                            self.preview = {op.key.operation_id: preview}
                    self._save(db, op)
                self.stop.wait(0.01)
            self.service.record("OPERATION_" + op.state)
        finally:
            parent.close()
            child.close()
            if proc and proc.pid:
                proc.join(0.2)
                if proc.is_alive():
                    proc.terminate()
                    proc.join(1)
                proc.close()
