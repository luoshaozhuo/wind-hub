"""监控派生量、时标约束和设备状态优先级。"""

import math
from collections.abc import Container, Mapping
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Source:
    unit: str
    role: str
    approved_digest: str


@dataclass(frozen=True)
class SignalRule:
    id: str
    scope: str
    object_id: str
    from_ms: int
    inputs: tuple[str, ...]
    max_skew_ms: int
    operator: str
    unit: str
    role: str
    references: tuple[Source, ...]


@dataclass(frozen=True)
class StateRule:
    scope: str
    object_id: str
    from_ms: int
    conditions: tuple[str, ...]
    logic: str
    priority: int
    axis: str
    state: str


class InvalidConditionError(ValueError):
    """状态规则的逻辑或参数数量无效。"""


def derive(plan: dict[str, Any], values: dict[str, Any]) -> None:
    signals = {k: v for data in values.values() for k, v in data.items()}
    rules: list[SignalRule] = plan["derived"]
    for policy in rules:
        if any(k not in signals for k in policy.inputs):
            continue
        inputs = [signals[k][1] for k in policy.inputs]
        times = [signals[k][2] for k in policy.inputs]
        if min(times) < policy.from_ms or max(times) - min(times) > policy.max_skew_ms:
            continue
        if policy.operator == "ratio":
            if not inputs[1]:
                continue
            result = inputs[0] / inputs[1]
        else:
            refs = policy.references
            if any(x.unit != policy.unit for x in refs):
                continue
            if policy.operator == "available_power" and not all(
                x.approved_digest and x.role.endswith("available_power") for x in refs
            ):
                continue
            result = sum(inputs)
            if policy.operator == "difference":
                result = inputs[0] - inputs[1]
            elif policy.operator == "mean":
                result /= len(inputs)
        if not math.isfinite(result):
            continue
        signals[policy.id] = (policy.role, result, min(times))
        dest = policy.object_id if policy.scope == "device" else plan["station"]
        if policy.scope == "model":
            candidates = {
                k
                for k, data in values.items()
                if set(policy.inputs).intersection(data)
                and plan["devices"][k]["model_id"] == policy.object_id
            }
            dest = next(iter(candidates)) if len(candidates) == 1 else None
        if dest in plan["devices"]:
            values[dest][policy.id] = signals[policy.id]


def apply_states(
    rules: list[StateRule],
    device: str,
    model: str,
    data: Container[str],
    stamps: Mapping[str, int],
    signals: Mapping[str, Any],
    axes: dict[str, Any],
) -> None:
    selected: dict[str, Any] = {}
    for policy in rules:
        if policy.scope == "device" and policy.object_id != device:
            continue
        if policy.scope == "model" and policy.object_id != model:
            continue
        if not policy.conditions or any(
            k not in data or stamps[k] < policy.from_ms for k in policy.conditions
        ):
            continue
        conditions = [bool(signals[k]) for k in policy.conditions]
        logic = policy.logic.lower()
        if logic not in {"all", "and", "any", "or", "not", ""}:
            raise InvalidConditionError
        match = any(conditions) if logic in {"any", "or"} else all(conditions)
        if logic == "not":
            if len(conditions) != 1:
                raise InvalidConditionError
            match = not match
        priority = ({"device": 3, "model": 2, "farm": 1}[policy.scope], policy.priority)
        if match and (policy.axis not in selected or selected[policy.axis] < priority):
            selected[policy.axis] = priority
            axes[policy.axis] = policy.state
