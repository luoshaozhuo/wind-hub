"""变量租约的身份、释放与写入范围约束。"""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class TargetLease:
    owner_id: str
    principal: str
    token: str
    names: frozenset[str]
    expires_at: float

    def permits(self, principal: str, requested: set[str] | frozenset[str]) -> bool:
        return self.principal == principal and requested <= self.names

    def matches(self, owner: str, principal: str, names: frozenset[str]) -> bool:
        return self.owner_id == owner and self.principal == principal and self.names == names
