"""分析结果以冻结作业为依据复核，失败时只保留错误摘要。"""

from collections.abc import Callable
from typing import Any

from web_server.domain.exceptions import Reason, require
from web_server.domain.services.compute import validate_damage


def prepare_archive(
    job: dict[str, Any],
    result: dict[str, Any],
    encode: Callable[[dict[str, Any]], bytes],
    archive: Callable[[bytes, dict[str, Any]], bytes],
) -> tuple[bytes, bytes | None]:
    if error := result.get("error"):
        return encode({"message": error}), None
    try:
        validate_damage(job, result)
        summary = encode({"result": result})
        return summary, archive(summary, job)
    except Exception:
        return encode({"message": "分析结果归档失败"}), None


def cancel_active(state: str, cancel: Callable[[], bool]) -> None:
    require(state in ("pending", "running") and cancel(), Reason.CONFLICT)


def completion(payload: bytes | None) -> str:
    return "failed" if payload is None else "completed"
