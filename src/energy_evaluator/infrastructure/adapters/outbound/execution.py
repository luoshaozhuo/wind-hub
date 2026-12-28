"""只读关联 Storage 控制归档。缺证、跨代和歧义均不得推定试验归属。"""

from dataclasses import dataclass

from contracts import energy_manager_pb2 as em
from energy_evaluator.infrastructure.adapters.outbound.ledger import Fact


@dataclass(frozen=True)
class Dispatch:
    revision: str
    device: str
    channel: int
    cycle: str
    request: str
    command: str
    submitted: int
    dispatched: int
    trial: str
    round_no: int
    applied: bool


def channel_for_unit(unit: str) -> int | None:
    """业务点与指令可分别使用 SI 基本单位与千倍单位。"""
    if unit in {"W", "watt", "kW", "kilowatt"}:
        return em.CONTROL_CHANNEL_P
    if unit in {"var", "kvar", "kilovar"}:
        return em.CONTROL_CHANNEL_Q
    return None


def attach_dispatch(fact: Fact, matches: list[Dispatch]) -> None:
    """在线及历史共用归属及计时规则，不从单独的控制目标推断成功。"""
    detail = fact.detail
    s = detail.summary
    at = s.window.start.ToNanoseconds()
    if (
        len(matches) != 1
        or not matches[0].applied
        or bool(matches[0].trial) != bool(matches[0].round_no)
        or not matches[0].cycle
        or not matches[0].request
    ):
        m = detail.timing_evidence.add(name="dispatch_age_ms", unit="ms")
        m.quality, m.reason = "unavailable", "UNRESOLVED_EXECUTION"
        m.observed_at.CopyFrom(s.window.start)
        return
    record = matches[0]
    detail.cycle_ids.append(record.cycle)
    detail.request_ids.append(record.request)
    detail.command_ids.append(record.command)
    if record.trial and record.round_no:
        s.trial_id, s.round_index = record.trial, record.round_no
    for name, begin, end in (
        ("dispatch_age_ms", record.dispatched, at),
        ("submit_to_dispatch_ms", record.submitted, record.dispatched),
    ):
        m = detail.timing_evidence.add(name=name, unit="ms")
        m.observed_at.CopyFrom(s.window.start)
        if 0 < begin <= end:
            m.value, m.quality = (end - begin) / 1_000_000, "estimated"
        else:
            m.quality, m.reason = "unavailable", "MISSING_OR_UNORDERED_CLOCK"
