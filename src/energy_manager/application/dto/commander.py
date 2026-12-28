"""Application-side command binding and durable request identity."""

from __future__ import annotations

import time
from contextvars import ContextVar
from dataclasses import dataclass, field


@dataclass(slots=True)
class SubmissionTrace:
    """当前异步发送调用独享的元数据。不得放入凭据、异常正文或指令内容。"""

    stage: str = "CANDIDATE"
    deadline: float = float("inf")
    rpc_started: bool = False
    request_id: str = ""
    marks: dict[str, str] = field(default_factory=dict)

    def enter(self, stage: str) -> None:
        self.stage = stage
        self.marks[stage] = str(time.time_ns())


submission_trace: ContextVar[SubmissionTrace | None] = ContextVar("submission_trace", default=None)


@dataclass(frozen=True, slots=True)
class CommandBinding:
    device_id: str
    channel: str
    point_id: str
    expected_revision: str
    unit: str

    def __post_init__(self) -> None:
        if (
            not self.device_id
            or self.channel not in {"p", "q"}
            or not self.point_id
            or not self.expected_revision
            or self.unit not in {"kW", "kvar"}
        ):
            raise ValueError("unverified Commander command binding")


@dataclass(frozen=True, slots=True)
class TrackedRequest:
    request_id: str
    # 双通道按 P、Q 排列，单通道仅保留实际候选的周期。
    cycle_ids: tuple[str, ...]
    command_devices: tuple[str, ...]
    accepted: bool
    progress: str
    io_settled: bool
    point_ids: tuple[str, ...]
    command_ids: tuple[str, ...]
    dispatch_config_hash: str
    submitted_ns: int = 0
    trial_id: str = ""
    round_index: int = 0

    def cycle_for(self, channel: str) -> str:
        """按原始候选周期归属，旧记录缺失时不推测当前周期。"""
        if channel not in {"p", "q"}:
            raise ValueError("unsupported control channel")
        if len(self.cycle_ids) == 1:
            return self.cycle_ids[0]
        if len(self.cycle_ids) == 2:
            return self.cycle_ids[0 if channel == "p" else 1]
        return ""
