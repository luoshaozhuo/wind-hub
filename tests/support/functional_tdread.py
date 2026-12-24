"""固定归档上界，在 Storage 容器内按子表有界导出并逐条验证摘要。"""

import hashlib
import os
import re
import sys
from typing import Any, TextIO

from google.protobuf.json_format import MessageToJson

from storage_service.infrastructure.adapters.outbound.control_trace import _COLUMNS, _TAGS, _record


def export(db: Any, output: TextIO, limit: int = 512) -> tuple[int, int]:
    if not 1 <= limit <= 1024:
        raise ValueError("invalid page size")
    database = "wh_ctl_" + hashlib.sha256(b"storage-main").hexdigest()[:24]
    table = database + ".control_trace"
    scope = "farm_id='simulation'"
    ((end,),) = db.query(f"SELECT MAX(CAST(archived_at AS BIGINT)) FROM {table} WHERE {scope}")
    if not isinstance(end, int) or end <= 0:
        raise ValueError("missing watermark")
    scope += f" AND archived_at<={end}"
    ((expected,),) = db.query(f"SELECT COUNT(*) FROM {table} WHERE {scope}")
    count = 0
    names = list(db.query(f"SELECT DISTINCT tbname FROM {table} WHERE {scope}"))
    for (name,) in names:
        if not re.fullmatch(r"c_[0-9a-f]{64}", name):
            raise ValueError("invalid subtable")
        last = 0
        while True:
            rows = db.query(
                f"SELECT {','.join((*_TAGS,*_COLUMNS))},digest,CAST(archived_at AS BIGINT) "
                f"FROM {database}.{name} WHERE archived_at>{last} AND archived_at<={end} "
                f"ORDER BY archived_at ASC LIMIT {limit}"
            )
            before = count
            for row in rows:
                record = _record(row[:-1])
                if not last < row[-1] <= end or record.farm_id != "simulation":
                    raise ValueError("invalid archive boundary")
                last = row[-1]
                print(
                    MessageToJson(record, indent=None, preserving_proto_field_name=True),
                    file=output,
                )
                count += 1
            if count - before < limit:
                break
    if not count or count != expected:
        raise ValueError("incomplete storage export")
    return end, count


if __name__ == "__main__":
    from importlib import import_module

    db = import_module("taosws").connect(
        user=os.environ["WIND_HUB_TDENGINE_USER"],
        password=os.environ["TDENGINE_PASSWORD"],
        host="tdengine",
        port=6041,
        read_timeout="5",
    )
    try:
        print("END", *export(db, sys.stdout), file=sys.stderr)
    finally:
        db.close()
