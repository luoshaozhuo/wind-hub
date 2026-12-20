"""任务配置、运行指令和持久化回执的传输边界。"""

from collections.abc import Callable
from hashlib import sha256
from sqlite3 import Connection

from contracts import energy_evaluator_config_pb2 as cfg
from contracts import energy_evaluator_pb2 as rpc
from energy_evaluator.application.use_cases.tasks import (
    Action,
    Key,
    Settings,
    State,
    TaskDefinition,
)
from energy_evaluator.infrastructure.adapters.outbound.ledger import Ledger, encode
from energy_evaluator.infrastructure.adapters.outbound.queries import Grant
from energy_evaluator.infrastructure.persistence.tasks import TaskRegistry


def settings(config: cfg.EnergyEvaluatorServiceConfig) -> Settings:
    return Settings(
        config.farm_id,
        config.service_id,
        config.enabled,
        tuple(
            TaskDefinition(
                t.id,
                t.service_id,
                t.enabled,
                t.start_on_boot,
                t.options.target_scope.upper(),
                tuple(t.options.target_ids),
                sha256(encode(t)).hexdigest(),
            )
            for t in config.tasks
        ),
    )


def response(state: State) -> rpc.TaskState:
    row = rpc.TaskState(
        key=rpc.TaskKey(farm_id=state.key.farm_id, task_id=state.key.task_id),
        enabled=state.enabled,
        requested=state.requested,
        state=state.state,
        missing_dependencies=state.missing_dependencies,
    )
    if state.reason:
        row.reason = state.reason
    row.changed_at.FromMilliseconds(state.changed_ms)
    if state.watermark_ms is not None:
        row.watermark.FromMilliseconds(state.watermark_ms)
    return row


class Tasks(TaskRegistry):
    def __init__(
        self,
        ledger: Ledger,
        config: cfg.EnergyEvaluatorServiceConfig,
        seal: Callable[[Connection, str], None],
    ) -> None:
        super().__init__(ledger, settings(config), seal)
        self.config = config

    def reload(
        self, config: cfg.EnergyEvaluatorServiceConfig, affected: set[str] | None = None
    ) -> None:
        with self.ledger.lock:
            self.update(settings(config), affected)
            self.config = config

    def get(self, key: rpc.TaskKey, grant: Grant) -> rpc.TaskState:
        return response(self.read_state(Key(key.farm_id, key.task_id), grant))

    def apply(self, req: rpc.TaskAction, grant: Grant) -> rpc.TaskState:
        action = Action(
            Key(req.key.farm_id, req.key.task_id),
            req.request_id,
            req.start if req.HasField("start") else None,
            sha256(encode(req)).hexdigest(),
        )
        return rpc.TaskState.FromString(
            self.transition(action, grant, lambda state: encode(response(state)))
        )
