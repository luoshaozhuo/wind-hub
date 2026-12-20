"""正式提交和服务实际生效分别核实。"""

from collections.abc import Callable
from typing import Any

from web_server.domain.exceptions import Reason, RejectedError, require


def validate_publication(
    body: dict[str, Any], instance: str, expected: str, candidate: str
) -> None:
    require(body["target_ids"] == [instance], Reason.CONFLICT)
    require(
        body["expected_digest"] == (body["base_digest"] if expected == candidate else expected),
        Reason.CONFLICT,
    )


def publish_version(
    candidate: str, send: Callable[[], str], record: Callable[[str, str | None], None]
) -> None:
    try:
        actual = send()
    except Exception as exc:
        state = "unknown"
        if isinstance(exc, RejectedError) and not exc.uncertain:
            state = "conflict" if exc.reason == Reason.CONFLICT else "rejected"
        record(state, None)
        raise
    record("published" if actual == candidate else "conflict", actual)
    require(actual == candidate, Reason.INVALID_RECEIPT, "正式版本与发布候选不一致")


def reload_state(expected: str, request: Callable[[], tuple[int, str, str]]) -> str:
    try:
        code, receipt, observed = request()
        return "completed" if code in (1, 2) and observed == receipt == expected else "failed"
    except RejectedError as exc:
        return "unknown" if exc.uncertain else "failed"


def validate_reload(
    body: dict[str, Any],
    instance: str,
    published: list[str],
    base: str,
    effective: str,
    observe: Callable[[], str],
    selected: set[str],
) -> None:
    require(
        published == [instance]
        and base == body["base_digest"] == body["expected_digest"]
        and observe() == effective,
        Reason.CONFLICT,
    )
    require(body["target_ids"] and set(body["target_ids"]) <= selected)
