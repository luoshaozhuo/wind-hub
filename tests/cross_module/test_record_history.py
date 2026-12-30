"""运行记录查询的空任务、异常边界和浏览器身份精度。"""

from pathlib import Path
from unittest.mock import Mock

import pytest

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
    assert tables.query(task, 1, 2) == []
    assert "information_schema.ins_tables" in db.query.call_args.args[0]
    db.query.side_effect = TimeoutError()
    with pytest.raises(TimeoutError):
        tables.query(task, 1, 2)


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
    request = server.pb.RunRecordQuery(farm_id="demo", role=task.role, from_us=1, to_us=2)
    read = server.StorageServicer.QueryRunRecords.__wrapped__
    tables.query.return_value = [{"value": "风"}] * 500
    result = await read(owner, request, Mock())
    assert len(result.records_json) == 500
    for length in (2_999_987, 3_000_001):
        tables.query.return_value = [{"value": "x" * length}]
        with pytest.raises(ValueError, match="请缩小查询范围"):
            await read(owner, request, Mock())
    assert tables.close.call_count == 3
