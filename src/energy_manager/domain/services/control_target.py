"""电厂 P/Q 控制目标纯计算与 PFR/INR 事件基准管理。"""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum


class TargetError(ValueError):
    """输入失效、模式冲突或不支持的控制律。"""


class ControlLaw(str, Enum):
    DIRECT = "direct"
    P = "p"


class TargetKind(str, Enum):
    ABSOLUTE = "absolute"
    INCREMENT = "increment"


@dataclass(frozen=True, slots=True)
class ControlEvent:
    """一次有效动作事件的冻结基准，重发不得覆盖。"""

    event_id: str
    p_0: float
    p_agc_0: float

    def __post_init__(self) -> None:
        if not self.event_id or not all(
            math.isfinite(value) for value in (self.p_0, self.p_agc_0)
        ):
            raise TargetError("invalid control event baseline")


class EventBaselines:
    """相同事件身份只建立一次基准；退出事件必须显式释放。"""

    def __init__(self) -> None:
        self._active: dict[str, ControlEvent] = {}

    def enter(
        self, mode: str, event_id: str, *, p_0: float, p_agc_0: float = 0.0
    ) -> ControlEvent:
        if mode not in {"pfr", "inr"}:
            raise TargetError("event baseline only applies to PFR/INR")
        old = self._active.get(mode)
        if old is not None and old.event_id == event_id:
            return old
        new = ControlEvent(event_id=event_id, p_0=p_0, p_agc_0=p_agc_0)
        self._active[mode] = new
        return new

    def get(self, mode: str, event_id: str) -> ControlEvent:
        value = self._active.get(mode)
        if value is None or value.event_id != event_id:
            raise TargetError("missing or expired control event")
        return value

    def exit(self, mode: str, event_id: str) -> None:
        current = self._active.get(mode)
        if current is not None and current.event_id == event_id:
            del self._active[mode]

    def clear(self, mode: str) -> None:
        """离开该动作模式时丢弃锁定事件基准。"""
        self._active.pop(mode, None)


def _finite(**values: float) -> None:
    if not all(math.isfinite(value) for value in values.values()):
        raise TargetError("non-finite control target input")


def _control(reference: float, feedback: float, law: ControlLaw, kp: float) -> float:
    _finite(reference=reference, feedback=feedback, kp=kp)
    if law is ControlLaw.DIRECT:
        return reference
    if law is ControlLaw.P and kp >= 0:
        result = feedback + kp * (reference - feedback)
        if math.isfinite(result):
            return result
    raise TargetError("unsupported control law or gain")


def agc_target(*, p_agc: float, p_filt: float,
               law: ControlLaw, kp_p: float = 1.0) -> float:
    """AGC 输入必须是绝对功率目标，输出也是绝对目标。"""
    return _control(p_agc, p_filt, law, kp_p)


def pfr_target(
    *,
    event: ControlEvent,
    p_filt: float,
    p_agc: float,
    agc_valid: bool,
    p_pfr: float | None,
    delta_p_pfr: float | None,
    target_kind: TargetKind,
    pfr_target_mode: int = 1,
    k_agc_set: float = 1.0,
    law: ControlLaw = ControlLaw.P,
    kp_pfr: float = 1.0,
) -> float:
    """实现冻结设计 PFR 模式 0/1/2 的不同 AGC 方向协调语义。"""
    _finite(p_filt=p_filt, p_agc=p_agc, k_agc_set=k_agc_set)
    if k_agc_set < 0:
        raise TargetError("negative AGC mix factor")
    if target_kind is TargetKind.ABSOLUTE:
        if p_pfr is None or delta_p_pfr is not None:
            raise TargetError("PFR absolute target required exclusively")
        _finite(p_pfr=p_pfr)
        delta = p_pfr - event.p_0
    elif target_kind is TargetKind.INCREMENT:
        if delta_p_pfr is None or p_pfr is not None:
            raise TargetError("PFR increment required exclusively")
        _finite(delta_p_pfr=delta_p_pfr)
        delta = delta_p_pfr
    else:
        raise TargetError("invalid PFR input kind")

    delta_agc = p_agc - event.p_agc_0
    same_direction = agc_valid and delta * delta_agc > 0
    if pfr_target_mode == 0:
        if p_pfr is None:
            raise TargetError("PFR mode 0 requires absolute target")
        reference = p_pfr
    elif pfr_target_mode == 1:
        reference = event.p_0 + delta + (
            k_agc_set * delta_agc if same_direction else 0.0
        )
    elif pfr_target_mode == 2:
        if p_pfr is None:
            raise TargetError("PFR mode 2 requires absolute target")
        reference = event.p_0 + delta_agc if same_direction else p_pfr
    else:
        raise TargetError("invalid PFR compatibility mode")
    return _control(reference, p_filt, law, kp_pfr)


def inr_target(
    *,
    event: ControlEvent,
    kind: TargetKind | None,
    p_inr: float | None = None,
    delta_p_inr: float | None = None,
    df_dt_filt: float | None = None,
    k_j: float | None = None,
    baseline_mode: str = "event_locked",
    p_meas: float | None = None,
) -> float:
    """惯量控制优先级由应用层仲裁；此处只形成绝对功率目标。"""
    if baseline_mode not in {"event_locked", "realtime"}:
        raise TargetError("unknown INR baseline mode")
    if kind is TargetKind.ABSOLUTE:
        if p_inr is None or delta_p_inr is not None or df_dt_filt is not None:
            raise TargetError("invalid INR absolute input")
        result = p_inr
    elif kind is TargetKind.INCREMENT:
        if delta_p_inr is None or p_inr is not None or df_dt_filt is not None:
            raise TargetError("invalid INR increment input")
        if baseline_mode == "realtime":
            if p_meas is None or not math.isfinite(p_meas):
                raise TargetError("realtime INR requires valid measured power")
            result = p_meas + delta_p_inr
        else:
            result = event.p_0 + delta_p_inr
    elif kind is None:
        if (df_dt_filt is None or k_j is None
                or p_inr is not None or delta_p_inr is not None or k_j < 0):
            raise TargetError("invalid internally computed INR input")
        result = event.p_0 - k_j * df_dt_filt
    else:
        raise TargetError("unsupported INR input kind")
    _finite(result=result)
    return result


def avc_target(
    *,
    avc_mode: str,
    q_avc: float | None = None,
    q_0: float | None = None,
    u_ref: float | None = None,
    u_filt: float | None = None,
    k_u: float | None = None,
    p_filt: float | None = None,
    power_factor_ref: float | None = None,
    q_direction: int | None = None,
) -> float:
    """三种 AVC 目标生成模式互斥，不混用反馈量纲。"""
    if avc_mode == "reactive":
        if q_avc is None or any(value is not None for value in (
            q_0, u_ref, u_filt, k_u, p_filt, power_factor_ref, q_direction
        )):
            raise TargetError("missing or mixed reactive target")
        result = q_avc
    elif avc_mode == "voltage":
        if (None in (q_0, u_ref, u_filt, k_u)
                or any(value is not None for value in (
                    q_avc, p_filt, power_factor_ref, q_direction
                ))):
            raise TargetError("missing voltage-control input")
        assert q_0 is not None and u_ref is not None
        assert u_filt is not None and k_u is not None
        result = q_0 + k_u * (u_ref - u_filt)
    elif avc_mode == "power_factor":
        if (p_filt is None or power_factor_ref is None or q_direction not in (-1, 1)
                or any(value is not None for value in (
                    q_avc, q_0, u_ref, u_filt, k_u
                ))):
            raise TargetError("invalid power factor input")
        if not 0 < abs(power_factor_ref) <= 1:
            raise TargetError("power factor outside admissible range")
        result = q_direction * p_filt * math.tan(math.acos(abs(power_factor_ref)))
    else:
        raise TargetError("unsupported AVC mode")
    _finite(result=result)
    return result


def pvr_target(*, q_pvr: float | None = None, q_0: float | None = None,
               u_ref: float | None = None, u_filt: float | None = None,
               k_qu: float | None = None) -> float:
    """一次调压使用外部无功绝对目标或内部电压下垂目标。"""
    if q_pvr is not None:
        if any(value is not None for value in (q_0, u_ref, u_filt, k_qu)):
            raise TargetError("mixed external and internal PVR targets")
        result = q_pvr
    else:
        if any(value is None for value in (q_0, u_ref, u_filt, k_qu)):
            raise TargetError("missing internal PVR inputs")
        assert q_0 is not None and u_ref is not None
        assert u_filt is not None and k_qu is not None
        result = q_0 + k_qu * (u_ref - u_filt)
    _finite(result=result)
    return result
