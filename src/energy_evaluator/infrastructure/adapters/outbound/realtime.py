"""独立的实时观测，不可用作历史评价的补样。"""

from collections.abc import Sequence

from contracts.redis_frame import Result
from core.configuration.redis_layout import ReadLayouts
from core.infrastructure.redis_reader import RedisReader


class RealtimeObservation:
    def __init__(self, reader: RedisReader, layouts: ReadLayouts, refs: tuple[str, ...]):
        layouts.bind(refs)
        reader.layouts = layouts
        self.reader = reader
        self.refs = refs

    async def read(self) -> Sequence[Result]:
        return await self.reader.read_points(self.refs)
