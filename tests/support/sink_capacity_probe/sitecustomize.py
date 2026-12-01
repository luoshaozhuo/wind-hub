"""Test-only Sink probe for Kafka device-lock hold durations.

The original adapter already reports lock wait in kafka_stage_seconds[0]. For
normal completed writes, total method time minus that wait is the held interval.
Samples are flushed once per second to avoid per-record synchronous file I/O.
"""

from __future__ import annotations

import atexit
import functools
import json
import os
import time
from pathlib import Path
from typing import Any

_output = os.environ.get("SINK_PROBE_PATH")
if _output:
    Path(_output).parent.mkdir(parents=True, exist_ok=True)
    stream = Path(_output).open("a", encoding="utf-8", buffering=1)  # noqa: SIM115
    samples: list[float] = []
    last_flush = time.monotonic()

    def flush() -> None:
        global last_flush
        if samples:
            stream.write(json.dumps({"kind": "device_lock_hold", "samples": samples}) + "\n")
            samples.clear()
        last_flush = time.monotonic()

    def finalize() -> None:
        flush()
        stream.close()

    atexit.register(finalize)

    from sink_service.infrastructure.adapters.outbound import realtime_adapters

    original = realtime_adapters.KafkaOutput.write_encoded_batch

    @functools.wraps(original)
    async def observed_write(self: Any, *args: Any, **kwargs: object) -> object:
        started = time.perf_counter()
        outcome = await original(self, *args, **kwargs)
        stages = outcome.kafka_stage_seconds
        if stages is not None:
            samples.append(max(0.0, time.perf_counter() - started - stages[0]))
            if time.monotonic() - last_flush >= 1.0:
                flush()
        return outcome

    realtime_adapters.KafkaOutput.write_encoded_batch = observed_write
