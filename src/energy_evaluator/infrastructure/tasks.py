"""EE 运行意图、许可和实际输入进度。重载沿用人工停止，冷启动按配置恢复。"""

import time
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from sqlite3 import Connection

from energy_evaluator.infrastructure.adapters.outbound.ledger import ConflictError, Ledger
from energy_evaluator.infrastructure.adapters.outbound.queries import Grant


def now_ms() -> int:
    return time.time_ns() // 1_000_000


@dataclass(frozen=True)
class TaskDefinition:
    id: str
    service_id: str
    enabled: bool
    start_on_boot: bool
    scope: str
    targets: tuple[str, ...]
    revision: str


@dataclass(frozen=True)
class Settings:
    farm_id: str
    service_id: str
    enabled: bool
    tasks: tuple[TaskDefinition, ...]


@dataclass(frozen=True)
class Key:
    farm_id: str
    task_id: str


@dataclass
class State:
    key: Key
    enabled: bool
    requested: bool
    state: str
    changed_ms: int = field(default_factory=now_ms)
    watermark_ms: int | None = None
    reason: str = ""
    missing_dependencies: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Action:
    key: Key
    request_id: str
    start: bool | None
    fingerprint: str


class TaskRegistry:
    """位点提交与任务启停共用结果库串行边界。"""

    def __init__(
        self,
        ledger: Ledger,
        config: Settings,
        seal: Callable[[Connection, str], None],
    ) -> None:
        self.ledger = ledger
        self.seal = seal
        self.ready = False
        self.settings = config
        self.states: dict[str, State] = {}
        self.update(config)

    def update(self, config: Settings, affected: set[str] | None = None) -> None:
        with self.ledger.lock:
            self._reload(config, affected or set())

    def _reload(self, config: Settings, affected: set[str]) -> None:
        """许可撤销立即封存，原配置未变的任务保留运行意图和进度。"""
        if (config.farm_id, config.service_id) != (self.settings.farm_id, self.settings.service_id):
            raise ValueError("服务身份改变")
        previous = {task.id: task for task in self.settings.tasks}
        candidate: dict[str, State] = {}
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
            status = State(
                key=Key(farm_id=config.farm_id, task_id=task.id),
                enabled=enabled,
                requested=requested,
                state="WAITING" if requested else "STOPPED",
            )
            candidate[task.id] = status
            if not requested:
                stop.add(task.id)
        with self.ledger.write() as db:
            for task_id in sorted(stop):
                self.seal(db, task_id)
        self.states = candidate
        self.settings = config

    def _require(self, key: Key, grant: Grant) -> State:
        if key.farm_id != self.settings.farm_id or key.task_id not in self.states:
            raise PermissionError("任务不可见")
        task = next(t for t in self.settings.tasks if t.id == key.task_id)
        grant.require(key.farm_id, task.scope, list(task.targets))
        return self.states[key.task_id]

    def read_state(self, key: Key, grant: Grant) -> State:
        with self.ledger.lock:
            state = self._require(key, grant)
            return replace(state, missing_dependencies=state.missing_dependencies.copy())

    def transition(self, req: Action, grant: Grant, serialize: Callable[[State], bytes]) -> bytes:
        """持久化请求回执后再返回，重复请求不改变当前状态。"""
        if req.start is None or not req.request_id.strip() or len(req.request_id.encode()) > 256:
            raise ValueError("必须提供请求标识及显式启停意图")
        key = (grant.actor, req.key.farm_id, "SetTaskState", req.request_id)
        fingerprint = req.fingerprint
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
                    return bytes(old[1])
                if not self.ready or (
                    req.start and (not state.enabled or state.state == "FAULTED")
                ):
                    raise RuntimeError("服务或任务未就绪")
                reply = replace(state, missing_dependencies=state.missing_dependencies.copy())
                at = now_ms()
                if state.requested != req.start:
                    if not req.start:
                        self.seal(db, req.key.task_id)
                    reply.requested = req.start
                    reply.state = "WAITING" if req.start else "STOPPED"
                    reply.reason = ""
                    reply.changed_ms = at
                    reply.watermark_ms = None
                    reply.missing_dependencies.clear()
                receipt = serialize(reply)
                db.execute(
                    "INSERT INTO ee_request VALUES(?,?,?,?,?,?,?)",
                    (*key, fingerprint, receipt, at),
                )
            self.states[req.key.task_id] = reply
            return receipt

    def progress(self, task_id: str, at: int) -> None:
        """只有已确认持久化的业务输入可以推进实际状态。"""
        with self.ledger.lock:
            status = self.states[task_id]
            if not status.requested or status.state == "FAULTED":
                return
            if status.state != "RUNNING":
                status.state = "RUNNING"
                status.changed_ms = now_ms()
            if status.watermark_ms is None or status.watermark_ms < at:
                status.watermark_ms = at
