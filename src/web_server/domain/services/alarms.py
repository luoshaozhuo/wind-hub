"""告警迟滞、维护抑制和延时迁移。缺测不累计连续时间。"""

from typing import Any

from web_server.domain.exceptions import Reason, require


def transition(
    policy: dict[str, Any], values: dict[str, Any], opened: bool, at: int, state: dict[str, Any]
) -> tuple[bool, list[Any]] | None:
    spec = policy["spec"]
    need = [*policy["inputs"], *spec.get("children", [])]
    readings = [values.get(k) for k in need]
    if spec.get("maintenance_role") and (
        values.get(spec["maintenance_role"]) is not False
        and values.get(spec["maintenance_role"]) != 0
    ):
        readings = []
    if not readings or any(v is None for v in readings):
        state.clear()
    else:
        delta = spec.get("hysteresis", 0) if opened else 0

        def abnormal(value: Any) -> bool:
            if type(value) is bool:
                return value
            if int(spec.get("mask", 0)):
                return bool(int(value) & int(spec["mask"]))
            if "low" in spec or "high" in spec:
                return ("low" in spec and value < spec["low"] + delta) or (
                    "high" in spec and value > spec["high"] - delta
                )
            return bool(value)

        logic = spec.get("logic", "").lower()
        require(
            logic in {"", "and", "or", "all", "any", "not"}, Reason.PRECONDITION, "未知告警逻辑"
        )
        combine = all if logic in {"and", "all"} else any
        active = combine(abnormal(value) for value in readings)
        if logic == "not":
            require(len(readings) == 1, Reason.PRECONDITION)
            active = not active
        if active == bool(opened):
            state.clear()
        else:
            since = state.setdefault("since", at)
            delay = int(spec["assert_ms" if active else "clear_ms"])
            if at - since >= delay:
                state.clear()
                return active, readings
    return None
