"""评价条件的本地求值接口。"""

from collections.abc import Mapping
from typing import Protocol


class Group(Protocol):
    def test(
        self,
        values: Mapping[str, bool | str | float | None],
        leaves: list[tuple[str, bool | None]],
        failures: frozenset[str] = frozenset(),
    ) -> bool | None: ...
