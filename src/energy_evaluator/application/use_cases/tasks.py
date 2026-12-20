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
