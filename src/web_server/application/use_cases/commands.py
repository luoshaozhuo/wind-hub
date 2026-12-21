"""协调单次命令下发及原操作者的回执核对。"""

from collections.abc import Callable
from typing import Any

from web_server.domain.exceptions import Reason, RejectedError, require


def submit_command(
    body: dict[str, Any],
    op: str,
    check: dict[str, Any],
    confirm: Callable[[], dict[str, Any]],
    reserve: Callable[[], None],
    submit: Callable[[dict[str, Any]], dict[str, Any]],
    bind: Callable[[str], None],
) -> dict[str, Any]:
    saved = confirm()
    require(
        all(
            saved[k] == check[k]
            for k in ("instance", "point_id", "revision", "version", "resolved_value")
        ),
        Reason.CONFLICT,
    )
    value = check["resolved_value"]
    require(isinstance(value, int | float | bool))
    field = "bool_value" if isinstance(value, bool) else "double_value"
    request = {
        "device_id": body["device_id"],
        "point_id": check["point_id"],
        "value": {field: value},
        "expires_at": body["expires_at"],
        "expected_revision": check["revision"],
        "request_id": op,
        "operation_id": body["operation_id"],
    }
    reserve()
    result = submit(request)
    require(result["accepted"], Reason.PRECONDITION, result["error_code"])
    require(result["request_id"] == op, Reason.INVALID_RECEIPT)
    bind(result["command_id"])
    result.update(
        encoded=None,
        readback=None,
        farm_id=body["farm_id"],
        device_id=body["device_id"],
        operation_id=body["operation_id"],
    )
    result["outcome"] = result["outcome"].lower() or "unknown"
    return result


def read_command_result(
    actor: str,
    farm: str,
    key: str,
    receipts: Callable[[], list[tuple[str, str, str, str]]],
    fetch: Callable[[str], dict[str, Any]],
) -> dict[str, Any]:
    """归属不明时不向下游查询，等待后再次核对原操作和设备。"""
    owners = receipts()
    require(len(owners) == 1 and owners[0][:2] == (actor, farm), Reason.MISSING)
    result = fetch(key)
    require(receipts() == owners, Reason.CONFLICT, "指令归属已变化")
    require(
        result.get("command_id") == key and result.get("device_id") == owners[0][3],
        Reason.INVALID_RECEIPT,
    )
    return dict(result, farm_id=farm, protocol_state=result["outcome"])


def reconcile_command(
    actor: str,
    farm: str,
    op: str,
    intent: Callable[[], tuple[str, str, str, str] | None],
    fetch: Callable[[str], dict[str, Any]],
    bind: Callable[[str, str], None],
) -> dict[str, Any]:
    """只查询原请求，不因回执缺失重新下发。"""
    expected = intent()
    if expected is None:
        raise RejectedError(Reason.MISSING, "找不到原指令")
    require(expected[:3] == (actor, farm, op), Reason.MISSING)
    result = fetch(op)
    require(intent() == expected, Reason.CONFLICT)
    commands = result.get("commands")
    require(result.get("request_id") == op, Reason.INVALID_RECEIPT)
    if not isinstance(commands, list) or len(commands) != 1:
        raise RejectedError(Reason.INVALID_RECEIPT, "指令回执数量不符")
    receipt = commands[0]
    require(receipt.get("device_id") == expected[3], Reason.INVALID_RECEIPT)
    bind(expected[3], receipt["command_id"])
    return result
