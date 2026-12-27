"""为隔离采集旁路增加工业输入和独立反馈点的逐点解码。"""

import sys, asyncio, json
from tests.support import functional_capture as f

source = f.source_lines


def emit(seq, subject, key, data, layouts):
    rows = source(seq, subject, key, data, layouts)
    msg = f.frame.decode(
        subject,
        data,
        layouts[subject],
        mode="reliable",
        max_samples=65535,
        max_bytes=16777216,
    ).model_dump(mode="json")
    rows = rows[:2]
    for point in msg["samples"]:
        rows.append(
            f"V {seq} {msg['device_id']} " + json.dumps(point, separators=(",", ":"))
        )
        if msg["device_id"] in ("AGC01", "AVC01", "FAST01", "SUB01") or point[
            "point_id"
        ].startswith("readback_"):
            rows.append(
                f"I {seq} {msg['device_id']} "
                + json.dumps(point, separators=(",", ":"))
            )
    return rows


f.source_lines = emit
asyncio.run(f.main(int(sys.argv[1])))
