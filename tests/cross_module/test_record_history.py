"""运行记录查询的空任务、异常边界和浏览器身份精度。"""

import inspect
from pathlib import Path
from unittest.mock import Mock

import pytest

from contracts import storage_service_pb2 as pb
from core.configuration.record_catalog import Catalog, Task
from storage_service.infrastructure.run_records import Tables
from web_server.infrastructure.adapters.inbound.history import _record_item

pytestmark = [pytest.mark.cross_module, pytest.mark.functional]


def test_long_record_identity() -> None:
    values = _record_item(
        '{"values":{"parent_record_id":5545042926914375001,"value":12.5,"actor":null,'
        '"object_id":13,"event_id":9223372036854775807}}'
    )["values"]
    assert values == {
        "parent_record_id": "5545042926914375001",
        "value": 12.5,
        "actor": None,
        "object_id": "13",
        "event_id": "9223372036854775807",
    }


def test_uncreated_table_is_empty_but_connection_failure_is_not(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("storage_service.infrastructure.run_records.import_module", Mock())
    task = Task(role="commander", task=1, revision="test")
    tables = Tables(tmp_path, Catalog(farm="demo", tasks=(task,)))
    db = Mock()
    tables.db = db
    db.query.return_value = []
    assert list(tables.query(task, 1, 2)) == []
    assert "information_schema.ins_tables" in db.query.call_args.args[0]
    db.query.side_effect = TimeoutError()
    with pytest.raises(TimeoutError):
        list(tables.query(task, 1, 2))


@pytest.mark.asyncio
async def test_record_page_counts_utf8_and_protobuf_overhead(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from storage_service.infrastructure.adapters.inbound import grpc_server as server

    monkeypatch.setenv("WIND_HUB_RECORD_CATALOG", str(tmp_path))
    task = Task(role="commander", task=1, revision="test")
    monkeypatch.setattr(Catalog, "load", Mock(return_value=Catalog(farm="demo", tasks=(task,))))
    tables = Mock()
    monkeypatch.setattr(server, "Tables", Mock(return_value=tables))
    owner = Mock()
    request = pb.RunRecordQuery(farm_id="demo", role=task.role, from_us=1, to_us=2)
    read = inspect.unwrap(server.StorageServicer.QueryRunRecords)
    tables.query.return_value = [{"value": "风"}] * 500
    result = await read(owner, request, Mock())
    assert len(result.records_json) == 500
    for length in (2_999_987, 3_000_001):
        tables.query.return_value = [{"value": "x" * length}]
        with pytest.raises(ValueError, match="请缩小查询范围"):
            await read(owner, request, Mock())
    assert tables.close.call_count == 3


@pytest.mark.asyncio
async def test_page_stops_reading_on_overflow(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from collections.abc import Iterator

    from storage_service.infrastructure.adapters.inbound import grpc_server as server

    task = Task(role="commander", task=1, revision="test")
    monkeypatch.setenv("WIND_HUB_RECORD_CATALOG", str(tmp_path))
    monkeypatch.setattr(Catalog, "load", Mock(return_value=Catalog(farm="demo", tasks=(task,))))
    tables = Mock()
    monkeypatch.setattr(server, "Tables", Mock(return_value=tables))

    def rows() -> Iterator[dict[str, str]]:
        yield {"value": "x" * 1_600_000}
        yield {"value": "y" * 1_600_000}
        pytest.fail("超出页限制后仍继续读取")

    tables.query.return_value = rows()
    request = pb.RunRecordQuery(farm_id="demo", role=task.role, from_us=1, to_us=2)
    with pytest.raises(ValueError, match="请缩小查询范围"):
        await inspect.unwrap(server.StorageServicer.QueryRunRecords)(Mock(), request, Mock())
    tables.close.assert_called_once()


def test_record_query_is_lazy_across_layouts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from collections.abc import Iterator
    from typing import Any

    from core.configuration.run_records import HEADER
    from storage_service.infrastructure import run_records as records

    monkeypatch.setattr(records, "import_module", Mock())
    task = Task(role="commander", task=1, revision="first", points=("p",))
    second = task.model_copy(update={"revision": "second", "points": ("q",)})
    layouts = [task.layout(), second.layout()]
    monkeypatch.setattr(records, "load_layout", Mock(side_effect=layouts))
    seen: list[int] = []

    def rows() -> Iterator[tuple[Any, ...]]:
        for i, layout in enumerate(layouts, 1):
            seen.append(i)
            data = layout.encode(i, i, i, tuple((1,) if f.shape else 1 for f in layout.fields))
            yield (*HEADER.unpack_from(data), data[HEADER.size :])

    tables = Tables(tmp_path, Catalog(farm="demo", tasks=(task,)))
    tables.db = Mock()
    tables.db.query.side_effect = [[("records",)], rows()]
    stream = tables.query(task, 1, 3)
    assert next(stream)["points"] == ["p"] and seen == [1]
    assert next(stream)["points"] == ["q"] and seen == [1, 2]


@pytest.mark.asyncio
async def test_cancelled_page_closes_in_reader(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import asyncio
    from collections.abc import Iterator
    from threading import Event

    from storage_service.infrastructure.adapters.inbound import grpc_server as server

    task = Task(role="commander", task=1, revision="test")
    monkeypatch.setenv("WIND_HUB_RECORD_CATALOG", str(tmp_path))
    monkeypatch.setattr(Catalog, "load", Mock(return_value=Catalog(farm="demo", tasks=(task,))))
    tables = Mock()
    monkeypatch.setattr(server, "Tables", Mock(return_value=tables))
    waiting, release, closed = Event(), Event(), Event()
    seen: list[int] = []

    def rows() -> Iterator[dict[str, int]]:
        waiting.set()
        release.wait(3)
        for i in range(10):
            seen.append(i)
            yield {"value": i}

    tables.query.return_value = rows()
    tables.close.side_effect = closed.set
    request = pb.RunRecordQuery(farm_id="demo", role=task.role, from_us=1, to_us=2)
    reader = inspect.unwrap(server.StorageServicer.QueryRunRecords)
    future = asyncio.create_task(reader(Mock(), request, Mock()))
    try:
        assert await asyncio.to_thread(waiting.wait, 2)
        future.cancel()
        with pytest.raises(asyncio.CancelledError):
            await future
    finally:
        release.set()
    assert await asyncio.to_thread(closed.wait, 2)
    assert seen == [0]
    tables.close.assert_called_once()


def test_record_pages_keep_authenticated_frames(monkeypatch: pytest.MonkeyPatch) -> None:
    import hmac
    from types import SimpleNamespace

    from core.configuration.run_records import HEADER, SIZE
    from storage_service.infrastructure.run_records import _pages

    secret = b"k" * 32
    monkeypatch.setattr("storage_service.infrastructure.run_records.key", lambda role: secret)
    task = Task(role="data-generator", task=1, enabled=True, store=True, revision="a")

    def message(body: bytes) -> SimpleNamespace:
        return SimpleNamespace(topic="dg", value=hmac.digest(secret, b"dg" + body, "sha256") + body)

    frame = SIZE.pack(HEADER.size) + bytes(HEADER.size)
    messages = [message(frame)] * 127 + [message(frame * 2)]
    assert [len(page) for page in _pages(messages, task)] == [127, 2]
    broken = message(frame)
    broken.value += b"x"
    with pytest.raises(ValueError, match="签名"):
        list(_pages([messages[0], broken], task))
    with pytest.raises(ValueError, match="帧"):
        list(_pages([message(frame[:-1]), message(frame[-1:])], task))
