"""固定分页窗口、同微秒事件和丢失锚点。"""

import pytest

from contracts import common_pb2 as common
from tests.support.gateway_events import GatewayEvents

pytestmark = [pytest.mark.unit, pytest.mark.functional]


async def test_event_overlap_with_identical_timestamps_and_rolling_history():
    events = []

    async def fetch(query):
        start = int(query.page_token or "0")
        assert query.to_time.ToMicroseconds() == 200
        result = common.GetEventsResponse()
        for key in events[start : start + 500]:
            result.events.add(event_id=str(key)).timestamp.FromMicroseconds(150)
        if start + 500 < len(events):
            result.next_page_token = str(start + 500)
        return result

    reader = GatewayEvents(100)
    events[:] = range(550, 0, -1)
    assert [int(e.event_id) for e in await reader.read(fetch, 200)] == list(range(1, 551))
    events[:] = range(560, 500, -1)
    assert [int(e.event_id) for e in await reader.read(fetch, 200)] == list(range(551, 561))
    events[:] = [580, 579]
    with pytest.raises(RuntimeError, match="overlap"):
        await reader.read(fetch, 200)
    events[:] = [580, 580, 560]
    with pytest.raises(ValueError, match="shifting"):
        await reader.read(fetch, 200)
    events[:] = [580, 560]
    assert [e.event_id for e in await reader.read(fetch, 200)] == ["580"]
