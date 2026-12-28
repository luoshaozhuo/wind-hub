"""关闭后只读 Kafka 日志段，按 CRC、分区偏移和原始负载复核。"""

from pathlib import Path
from aiokafka.record.default_records import DefaultRecordBatch
from tests.support.functional_capture import frame, OrderedRecord, utc_stamp
import hashlib, sys, struct
from collections import Counter

d = Path(sys.argv[1])
c = Counter()
for f in sorted((d / "final-kafka").glob("windhub-history-*/*.log")):
    part = int(f.parent.name.split("-")[-1])
    b = f.read_bytes()
    pos = 0
    while pos < len(b):
        length = 12 + struct.unpack_from(">i", b, pos + 8)[0]
        assert length >= 61 and pos + length <= len(b)
        batch = DefaultRecordBatch(b[pos : pos + length])
        assert batch.validate_crc() and not batch.is_control_batch
        pos += length
        for row in batch:
            assert row.offset == c[part]
            c[part] += 1
            record = OrderedRecord.decode(row.value)
            i = record.identity
            route = frame.subject(i.wind_farm_id, record.collector, record.task, i.device_id)
            print(
                "K",
                "windhub-history",
                part,
                row.offset,
                hashlib.sha256(row.value).hexdigest(),
                i.device_id,
                i.data_level.value,
                frame.origin(route, record.at),
                utc_stamp(record.at).isoformat(),
                row.timestamp,
                record.record_id,
            )
assert c
