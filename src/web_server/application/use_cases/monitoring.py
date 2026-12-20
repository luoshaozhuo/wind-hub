"""只回补同一风场、版本和有效订阅内的有限缺口。"""


def gap(at: int, version: str, current: str, end: int, threshold: int) -> bool:
    return version == current and threshold < end - at <= 3600000


def may_restore(
    ready: bool, observed: str, version: str, expires: int, at: int, subscribed: bool
) -> bool:
    return ready and observed == version and at < expires and subscribed
