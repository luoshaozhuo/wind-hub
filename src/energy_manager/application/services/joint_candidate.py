"""P/Q 独立计算候选的设备级联合安全仲裁（不执行设备写入）。"""

from __future__ import annotations

import math
from dataclasses import dataclass

from energy_manager.application.services.control_cycle import AllocationCandidate
from energy_manager.application.use_cases.control_input import ControlInputManager
from energy_manager.domain.entities.device import DeviceState


class JointSafetyError(ValueError):
    """候选跨版本、权限失效或无法证明 P/Q 过渡安全。"""


@dataclass(frozen=True, slots=True)
class JointSetpoint:
    device_id: str
    p_set: float | None
    q_set: float | None
    p_witness: float
    q_witness: float


@dataclass(frozen=True, slots=True)
class JointCandidate:
    config_hash: str
    state_revision: int
    p_cycle_id: str | None
    q_cycle_id: str | None
    expires_at: float
    setpoints: tuple[JointSetpoint, ...]


_VALIDITY_ROLES = (
    "p_meas",
    "q_meas",
    "comm_state_rep",
    "is_fault",
    "is_maintenance",
    "is_test",
    "is_grid_connected",
    "local_state_rep",
    "p_enabled",
    "q_enabled",
    "p_external",
    "q_external",
    "p_min_rep",
    "p_max_rep",
    "q_min_rep",
    "q_max_rep",
    "p_avail",
    "p_ch_max",
    "p_dis_max",
)


class OutputPipeline:
    """输出阶段固定执行 P/Q 联合可行性与控制权安全校核。

    必需物理/权限验证不能通过配置绕过；如将来增加输出平滑，
    必须先以修改后的全部设定和贡献重算全场残差。
    """

    def process(
        self,
        *,
        p_candidate: AllocationCandidate | None,
        q_candidate: AllocationCandidate | None,
        states: tuple[DeviceState, ...],
        inputs: ControlInputManager,
        config_hash: str,
        state_revision: int,
        now: float,
    ) -> JointCandidate | None:
        """形成设备级联合安全见证，缺少另一通道证据时拒绝而非假定为零。

        这是 UR-04 提交前安全复核的 Application 前置条件；Commander Adapter
        携带预核验的点位修订，并检查 UNKNOWN 隔离状态。
        """
        if not math.isfinite(now) or not config_hash or state_revision < 1:
            raise JointSafetyError("invalid joint arbitration identity")
        candidates = (p_candidate, q_candidate)
        if all(candidate is None for candidate in candidates):
            return None
        for candidate in candidates:
            if candidate is None:
                continue
            if (
                candidate.config_hash != config_hash
                or candidate.state_revision != state_revision
                or not math.isfinite(candidate.expires_at)
                or now >= candidate.expires_at
                or candidate.channel not in {"p", "q"}
            ):
                raise JointSafetyError("superseded or expired channel candidate")
        if p_candidate is not None and p_candidate.channel != "p":
            raise JointSafetyError("P candidate channel mismatch")
        if q_candidate is not None and q_candidate.channel != "q":
            raise JointSafetyError("Q candidate channel mismatch")
        p_items = (
            {item.device_id: item for item in p_candidate.plan.devices}
            if p_candidate is not None
            else {}
        )
        q_items = (
            {item.device_id: item for item in q_candidate.plan.devices}
            if q_candidate is not None
            else {}
        )
        identities = {state.definition.device_id for state in states}
        if (
            len(identities) != len(states)
            or (p_candidate and len(p_items) != len(p_candidate.plan.devices))
            or (q_candidate and len(q_items) != len(q_candidate.plan.devices))
        ):
            raise JointSafetyError("duplicate device in joint arbitration")
        if set(p_items) - identities or set(q_items) - identities:
            raise JointSafetyError("unknown device in channel candidate")

        deadline = min(candidate.expires_at for candidate in candidates if candidate is not None)
        joint: list[JointSetpoint] = []
        for state in states:
            ident = state.definition.device_id
            p = p_items.get(ident)
            q = q_items.get(ident)
            p_set = p.setpoint if p is not None else None
            q_set = q.setpoint if q is not None else None
            if p_set is None and q_set is None:
                continue
            if p_set is not None and (
                not inputs.device_enabled(ident, "p") or not state.controllable("p", now)
            ):
                raise JointSafetyError(f"{ident}: P authorization revoked")
            if q_set is not None and (
                not inputs.device_enabled(ident, "q") or not state.controllable("q", now)
            ):
                raise JointSafetyError(f"{ident}: Q authorization revoked")
            p_meas = state.numeric("p_meas", now)
            q_meas = state.numeric("q_meas", now)
            if p_meas is None or q_meas is None:
                raise JointSafetyError(f"{ident}: P-Q operating point unknown")
            # 限发解除命令数值并非预计物理出力；只采用经验证的贡献。
            p_witness = p.expected_contribution if p is not None else p_meas
            q_witness = q.expected_contribution if q is not None else q_meas
            if not state.safe_pair(p_witness, q_witness, now):
                raise JointSafetyError(f"{ident}: unsafe joint P-Q transition")
            for role in _VALIDITY_ROLES:
                sample = state.signal(role, now)
                if sample is not None:
                    expiry = sample.source_timestamp + sample.valid_for_s
                    if expiry < deadline:
                        deadline = expiry
            joint.append(JointSetpoint(ident, p_set, q_set, p_witness, q_witness))
        return JointCandidate(
            config_hash=config_hash,
            state_revision=state_revision,
            p_cycle_id=p_candidate.cycle_id if p_candidate is not None else None,
            q_cycle_id=q_candidate.cycle_id if q_candidate is not None else None,
            expires_at=deadline,
            setpoints=tuple(joint),
        )
