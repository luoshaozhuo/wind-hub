"""对一批已核对的策略先全量检查，再由工作库事务写入。"""

from collections.abc import Mapping
from dataclasses import dataclass


class EnabledPolicyError(ValueError):
    """启用状态下禁止变更审批证据。"""


@dataclass(frozen=True)
class Approval:
    key: str
    digest: str
    actor: str
    stamp: int


def approve(
    ids: list[str], hashes: list[str], enabled: Mapping[str, bool], actor: str, stamp: int
) -> list[Approval]:
    if any(enabled[key] for key in ids):
        raise EnabledPolicyError
    return [Approval(key, value, actor, stamp) for key, value in zip(ids, hashes, strict=True)]
