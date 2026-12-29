"""EE 运行意图、许可和实际输入进度。重载沿用人工停止，冷启动按配置恢复。"""

from collections.abc import Callable
from dataclasses import replace
from sqlite3 import Connection

from energy_evaluator.application.use_cases.access import Grant
from energy_evaluator.application.use_cases.tasks import (
    Action,
    Key,
    Settings,
    State,
    committed_progress,
    now_ms,
    reload_intent,
    transition,
)
from energy_evaluator.infrastructure.adapters.outbound.ledger import ConflictError, Ledger


class TaskRegistry:
    """时段提交与任务启停共用结果库串行边界。"""

    def __init__(
        self,
        ledger: Ledger,
        config: Settings,
    ) -> None:
        self.ledger = ledger
        self.ready = False
        self.settings = config
        self.states: dict[str, State] = {}
        self.update(config)

    @staticmethod
    def _interrupt(db: Connection, task_id: str) -> None:
        db.execute(
            "UPDATE ee_coverage SET retry=0 WHERE task=? AND status='PARTIAL' AND pending>0",
            (task_id,),
        )
        db.execute(
            "UPDATE ee_coverage SET status='PARTIAL',reason='TASK_STOPPED',retry=0 "
            "WHERE task=? AND status='PENDING'",
            (task_id,),
        )

    def update(self, config: Settings, affected: set[str] | None = None) -> None:
        with self.ledger.lock:
            self._reload(config, affected or set())

    def _reload(self, config: Settings, affected: set[str]) -> None:
        """许可撤销立即封存，原配置未变的任务保留运行意图和进度。"""
        candidate, stop = reload_intent(self.settings, self.states, config, affected)
        with self.ledger.write() as db:
            for task_id in sorted(stop):
                self._interrupt(db, task_id)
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
                    """SELECT digest,reply FROM ee_operation WHERE actor=?
                   AND farm_id=? AND method=? AND request_id=?""",
                    key,
                ).fetchone()
                if old:
                    if fingerprint != old[0]:
                        raise ConflictError("请求标识已使用")
                    return bytes(old[1])
                at = now_ms()
                reply = transition(state, req.start, self.ready, at)
                if state.requested and not req.start:
                    self._interrupt(db, req.key.task_id)
                receipt = serialize(reply)
                db.execute(
                    "INSERT INTO ee_operation(actor,farm_id,method,request_id,digest,"
                    "reply,at_ms) VALUES(?,?,?,?,?,?,?)",
                    (*key, fingerprint, receipt, at),
                )
            self.states[req.key.task_id] = reply
            return receipt

    def progress(self, task_id: str, at: int) -> None:
        """只有已确认持久化的业务输入可以推进实际状态。"""
        with self.ledger.lock:
            status = self.states[task_id]
            committed_progress(status, at)
