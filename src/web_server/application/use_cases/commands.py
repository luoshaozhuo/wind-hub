"""在确认的版本和实例上只下发一次，持久化后按相同请求号核对。"""

from collections.abc import Callable
from typing import Any

from web_server.domain.exceptions import Reason, require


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
