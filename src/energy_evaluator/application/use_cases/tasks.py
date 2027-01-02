"""任务运行意图与状态转换。"""

import time
from dataclasses import dataclass, field, replace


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


def transition(state: State, start: bool, ready: bool, at: int) -> State:
    if not ready or (start and (not state.enabled or state.state == "FAULTED")):
        raise RuntimeError("服务或任务未就绪")
    reply = replace(state, missing_dependencies=state.missing_dependencies.copy())
    if state.requested != start:
        reply.requested = start
        reply.state = "WAITING" if start else "STOPPED"
        reply.reason = ""
        reply.changed_ms = at
        reply.watermark_ms = None
        reply.missing_dependencies.clear()
    return reply


def reload_intent(
    settings: Settings, states: dict[str, State], config: Settings, affected: set[str]
) -> tuple[dict[str, State], set[str]]:
    if (config.farm_id, config.service_id) != (settings.farm_id, settings.service_id):
        raise ValueError("服务身份改变")
    previous = {task.id: task for task in settings.tasks}
    candidate: dict[str, State] = {}
    stop = set(states)
    for task in config.tasks:
        if not task.id or task.id in candidate or task.service_id != config.service_id:
            raise ValueError("任务归属错误")
        old = states.get(task.id)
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
    return candidate, stop


def committed_progress(status: State, at: int) -> None:
    if not status.requested or status.state == "FAULTED":
        return
    if status.state != "RUNNING":
        status.state = "RUNNING"
        status.reason = ""
        status.changed_ms = now_ms()
    if status.watermark_ms is None or status.watermark_ms < at:
        status.watermark_ms = at
