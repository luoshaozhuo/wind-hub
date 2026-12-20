"""复核链与采用权限。"""

VERDICTS = frozenset({"PASS", "FAIL", "NOT_APPLICABLE", "INCOMPLETE", "EXEMPT", "REVIEW_PENDING"})


class ConflictError(Exception):
    """位点、复核前驱或结果选择已改变。"""


def require_review(
    actor: str,
    farm: str,
    rid: str,
    key: str,
    opinion: str,
    refs: tuple[str, ...],
    verdict: str,
    selecting: bool,
    adopt: bool,
) -> None:
    if (
        not all(x.strip() for x in (actor, farm, rid, key, opinion, *refs))
        or not refs
        or verdict not in VERDICTS
    ):
        raise ValueError("复核信息不完整")
    if selecting and not adopt:
        raise PermissionError("无采用权限")


def check_selection(previous: str | None, current: str | None, expected: str | None) -> bool:
    if previous != current:
        raise ConflictError("复核前驱已改变")
    if expected == "":
        raise ConflictError("选中结果已改变")
    return expected is not None
