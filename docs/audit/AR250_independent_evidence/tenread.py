import asyncio, time, os
from tests.support import functional_capture as witness
import json

source = witness.source_lines


def capture(seq, subject, msg_id, data, layouts):
    rows = source(seq, subject, msg_id, data, layouts)
    decoded = witness.frame.decode(
        subject,
        data,
        layouts[subject],
        mode="reliable",
        max_samples=65535,
        max_bytes=16777216,
    )
    batch = decoded.model_dump(mode="json")
    if batch["device_id"].startswith("WTG"):
        for point in batch["samples"]:
            rows.append(
                "I "
                + str(seq)
                + " "
                + batch["device_id"]
                + " "
                + json.dumps(point, separators=(",", ":"))
            )
    return rows


witness.source_lines = capture


async def reread():
    assert os.getenv("AR100_ISOLATED") == "simulation"
    end = time.monotonic()
    await witness.jetstream(end)


asyncio.run(reread())
