"""EE 运行意图、许可和实际输入进度。重载沿用人工停止，冷启动按配置恢复。"""

import time
from collections.abc import Callable
from hashlib import sha256
from sqlite3 import Connection

from contracts import energy_evaluator_config_pb2 as cfg
from contracts import energy_evaluator_pb2 as rpc
from energy_evaluator.infrastructure.adapters.outbound.ledger import ConflictError, Ledger, encode
from energy_evaluator.infrastructure.adapters.outbound.queries import Grant


def now_ms() -> int:
    return time.time_ns() // 1_000_000


class Tasks:
    """位点提交与任务启停共用结果库串行边界。"""

    def __init__(
        self,
        ledger: Ledger,
        config: cfg.EnergyEvaluatorServiceConfig,
        seal: Callable[[Connection, str], None],
    ) -> None:
        self.ledger = ledger
        self.seal = seal
        self.ready = False
        self.config = config
        self.states: dict[str, rpc.TaskState] = {}
        self.reload(config)

    def reload(
        self, config: cfg.EnergyEvaluatorServiceConfig, affected: set[str] | None = None
    ) -> None:
        with self.ledger.lock:
            self._reload(config, affected or set())

    def _reload(self, config: cfg.EnergyEvaluatorServiceConfig, affected: set[str]) -> None:
        """许可撤销立即封存，原配置未变的任务保留运行意图和进度。"""
        if (config.farm_id, config.service_id) != (self.config.farm_id, self.config.service_id):
            raise ValueError("服务身份改变")
        previous = {task.id: task for task in self.config.tasks}
        candidate: dict[str, rpc.TaskState] = {}
        stop = set(self.states)
        for task in config.tasks:
            if not task.id or task.id in candidate or task.service_id != config.service_id:
                raise ValueError("任务归属错误")
            old = self.states.get(task.id)
            enabled = config.enabled and task.enabled
            if (
                task.id not in affected
                and old is not None
                and enabled == old.enabled
                and previous[task.id] == task
            ):
                candidate[task.id] = old
                stop.remove(task.id)
                continue
            requested = enabled and (old.requested if old is not None else task.start_on_boot)
            status = rpc.TaskState(
                key=rpc.TaskKey(farm_id=config.farm_id, task_id=task.id),
                enabled=enabled,
                requested=requested,
                state="WAITING" if requested else "STOPPED",
            )
            status.changed_at.FromMilliseconds(now_ms())
            candidate[task.id] = status
            if not requested:
                stop.add(task.id)
        with self.ledger.write() as db:
            for task_id in sorted(stop):
                self.seal(db, task_id)
        self.states = candidate
        self.config = config

    def _require(self, key: rpc.TaskKey, grant: Grant) -> rpc.TaskState:
        if key.farm_id != self.config.farm_id or key.task_id not in self.states:
            raise PermissionError("任务不可见")
        task = next(t for t in self.config.tasks if t.id == key.task_id)
        grant.require(key.farm_id, task.options.target_scope.upper(), list(task.options.target_ids))
        return self.states[key.task_id]

    def get(self, key: rpc.TaskKey, grant: Grant) -> rpc.TaskState:
        with self.ledger.lock:
            return rpc.TaskState.FromString(encode(self._require(key, grant)))

    def apply(self, req: rpc.TaskAction, grant: Grant) -> rpc.TaskState:
        """持久化请求回执后再返回，重复请求不改变当前状态。"""
        if (
            not req.HasField("start")
            or not req.request_id.strip()
            or len(req.request_id.encode()) > 256
        ):
            raise ValueError("必须提供请求标识及显式启停意图")
        key = (grant.actor, req.key.farm_id, "SetTaskState", req.request_id)
        fingerprint = sha256(encode(req)).hexdigest()
        with self.ledger.lock:
            state = self._require(req.key, grant)
            with self.ledger.write() as db:
                old = db.execute(
                    """SELECT digest,reply FROM ee_request WHERE actor=?
                   AND farm_id=? AND method=? AND request_id=?""",
                    key,
                ).fetchone()
                if old:
                    if fingerprint != old[0]:
                        raise ConflictError("请求标识已使用")
                    return rpc.TaskState.FromString(old[1])
                if not self.ready or (
                    req.start and (not state.enabled or state.state == "FAULTED")
                ):
                    raise RuntimeError("服务或任务未就绪")
                reply = rpc.TaskState.FromString(encode(state))
                at = now_ms()
                if state.requested != req.start:
                    if not req.start:
                        self.seal(db, req.key.task_id)
                    reply.requested = req.start
                    reply.state = "WAITING" if req.start else "STOPPED"
                    reply.reason = ""
                    reply.changed_at.FromMilliseconds(at)
                    reply.ClearField("watermark")
                    reply.ClearField("missing_dependencies")
                db.execute(
                    "INSERT INTO ee_request VALUES(?,?,?,?,?,?,?)",
                    (*key, fingerprint, encode(reply), at),
                )
            state.CopyFrom(reply)
            return reply

    def progress(self, task_id: str, at: int) -> None:
        """只有已确认持久化的业务输入可以推进实际状态。"""
        with self.ledger.lock:
            status = self.states[task_id]
            if not status.requested or status.state == "FAULTED":
                return
            if status.state != "RUNNING":
                status.state = "RUNNING"
                status.changed_at.FromMilliseconds(now_ms())
            if not status.HasField("watermark") or status.watermark.ToMilliseconds() < at:
                status.watermark.FromMilliseconds(at)
