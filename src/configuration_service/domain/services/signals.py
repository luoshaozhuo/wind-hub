"""直接信号、派生运算和授权时效的纯规则。"""


def validate_signal(
    role: str,
    unit: str,
    point: str,
    device: str,
    operator: str,
    inputs: int,
    review: tuple[bool, ...],
) -> None:
    if not role.strip() or not unit:
        raise ValueError("missing signal role or unit")
    if not point:
        if (
            not inputs
            or any(review)
            or device
            or operator not in {"sum", "mean", "difference", "ratio", "available_power"}
            or (operator in {"difference", "ratio"} and inputs != 2)
        ):
            raise ValueError("invalid derived signal")
    elif inputs or operator not in {"", "direct"}:
        raise ValueError("unresolved direct signal")


def direct_point(
    scope: str,
    object_id: str,
    device: str,
    unit: str,
    rows: list[dict[str, object]],
    uses: set[str],
) -> bool:
    if (
        len(rows) != 1
        or (scope == "device" and device != object_id)
        or (scope == "model" and rows[0]["model_id"] != object_id)
        or rows[0]["unit"] != unit
    ):
        raise ValueError("unresolved direct signal")
    r = rows[0]
    write = "control" in uses
    if write and (
        len(uses) > 1
        or r["register_type"] in {"input", "discrete_input"}
        or str(r["type_name"]).startswith("M_")
    ):
        raise ValueError("signal is not an exclusive writable point")
    return write


def validate_approval(
    enabled: bool, review: tuple[bool, ...], reviewer: str, at: int, approved: str, digest: str
) -> None:
    if (enabled or any(review)) and (
        not all(review) or not reviewer.strip() or at <= 0 or approved != digest
    ):
        raise ValueError("missing or stale signal approval")


def check_source(access: str, start: int, end: int, sources: list[tuple[int, int]]) -> None:
    if access != "read" or any(start < b and a < end for a, b in sources):
        raise ValueError("EnergyManager requires a unique read-only Redis source")
