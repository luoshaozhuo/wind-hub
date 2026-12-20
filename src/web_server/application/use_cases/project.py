"""工作库以不可变候选版切换，失败继续使用原指针。"""

from collections.abc import Callable

from web_server.domain.exceptions import Reason, require


def switch_version(
    expected: str,
    check: Callable[[str], None],
    candidate: Callable[[], str],
    backup: Callable[[str], None],
    activate: Callable[[str], None],
) -> None:
    check(expected)
    version = candidate()
    if version == expected:
        return
    backup(version)
    check(expected)
    activate(version)


def authorize_import(
    actor: str,
    owner: str,
    expiry: int,
    at: int,
    record: dict[str, str],
    base: str,
    candidate: str,
    check: Callable[[str], None],
    read_digest: Callable[[], str],
) -> None:
    require(actor == owner and at < expiry, Reason.EXPIRED)
    check(base)
    require(
        record["base_digest"] == base and record["candidate_digest"] == read_digest() == candidate,
        Reason.CONFLICT,
    )
