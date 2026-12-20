"""评价对象授权，查询和回放共用。"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Grant:
    """由认证层提供，权限显式绑定对象层级和 ID。"""

    actor: str
    farm: str
    targets: frozenset[tuple[str, str]]

    def require(self, farm: str, level: str, targets: list[str]) -> None:
        if (
            not self.actor.strip()
            or not farm
            or farm != self.farm
            or not targets
            or level not in {"FARM", "GROUP", "DEVICE"}
            or any(not value.strip() or (level, value) not in self.targets for value in targets)
        ):
            raise PermissionError("请求超出授权范围")
