"""十机短场按固定截止时间读取 G2 事件，保留相邻批次交叠证据。"""

from collections.abc import Awaitable, Callable

from contracts import common_pb2 as common


class GatewayEvents:
    """每个实例独占一个进程的事件序列，每次返回按发生顺序排列的增量。"""

    def __init__(self, start_us: int) -> None:
        self._start = start_us
        self._last = start_us
        self._anchor = ""

    async def read(
        self,
        fetch: Callable[[common.GetEventsRequest], Awaitable[common.GetEventsResponse]],
        until_us: int,
    ) -> list[common.Event]:
        if until_us < self._last:
            raise ValueError("event observation clock moved backwards")
        pending: list[common.Event] = []
        seen: set[str] = set()
        token = ""
        while True:
            query = common.GetEventsRequest(page_size=500, page_token=token)
            query.from_time.FromMicroseconds(self._start)
            query.to_time.FromMicroseconds(until_us)
            page = await fetch(query)
            for event in page.events:
                if not event.event_id or event.event_id in seen:
                    raise ValueError("invalid or shifting event page")
                if (
                    not event.HasField("timestamp")
                    or not self._start <= event.timestamp.ToMicroseconds() <= until_us
                ):
                    raise ValueError("event outside frozen interval")
                seen.add(event.event_id)
                if event.event_id == self._anchor:
                    break
                pending.append(event)
            else:
                if len(pending) >= 4096:
                    raise RuntimeError("Gateway history may have rolled over")
                if page.next_page_token:
                    if not page.events or token == page.next_page_token:
                        raise ValueError("event cursor stalled")
                    token = page.next_page_token
                    continue
                if self._anchor:
                    raise RuntimeError("Gateway event overlap lost")
            break
        if pending:
            self._anchor = pending[0].event_id
            self._start = pending[0].timestamp.ToMicroseconds()
        self._last = until_us
        pending.reverse()
        return pending
