"""Test-only Storage capacity probe loaded by the isolated E2E Python process.

Enabled only when STORAGE_WIDE_PROBE_PATH is set. The service writes one JSON
record per observed operation; no production module is edited by this probe.
"""

from __future__ import annotations

import atexit
import functools
import json
import os
import time
from pathlib import Path
from typing import Any

_output = os.environ.get("STORAGE_WIDE_PROBE_PATH")
if _output:
    Path(_output).parent.mkdir(parents=True, exist_ok=True)
    stream = Path(_output).open("a", encoding="utf-8", buffering=1)  # noqa: SIM115
    duration_samples: dict[str, list[float]] = {"decode_total": [], "schema_resolve": []}
    last_duration_flush = time.monotonic()

    def flush_durations() -> None:
        for kind, samples in duration_samples.items():
            if samples:
                stream.write(json.dumps({"kind": kind, "samples": samples}) + "\n")
                samples.clear()

    def finalize() -> None:
        flush_durations()
        stream.close()

    atexit.register(finalize)

    def emit(kind: str, **values: object) -> None:
        global last_duration_flush
        if kind in duration_samples:
            duration_samples[kind].append(float(values["seconds"]))
            now = time.monotonic()
            if now - last_duration_flush >= 1.0:
                flush_durations()
                last_duration_flush = now
            return
        stream.write(json.dumps({"kind": kind, "monotonic": time.monotonic(), **values}) + "\n")

    from storage_service.application import wide_ingestion
    from storage_service.infrastructure.adapters.outbound import kafka_consumer

    original_start = kafka_consumer.KafkaStorageConsumer.start

    @functools.wraps(original_start)
    async def observed_start(self: Any) -> None:
        await original_start(self)
        original_getmany = self._consumer.getmany

        @functools.wraps(original_getmany)
        async def observed_getmany(**kwargs: object) -> object:
            started = time.perf_counter()
            batches = await original_getmany(**kwargs)
            emit(
                "poll",
                seconds=time.perf_counter() - started,
                records=sum(len(records) for records in batches.values()),
                partitions={
                    str(partition.partition): len(records) for partition, records in batches.items()
                },
            )
            return batches

        self._consumer.getmany = observed_getmany

    kafka_consumer.KafkaStorageConsumer.start = observed_start

    original_resolve = wide_ingestion.WideIngestionService._resolve

    # Wrap each resolver instance during service construction for exact nested timing.
    original_init = wide_ingestion.WideIngestionService.__init__

    @functools.wraps(original_init)
    def observed_init(self: Any, *args: Any, **kwargs: object) -> None:
        original_init(self, *args, **kwargs)
        original_schema_resolve = self._resolver.resolve_wide_schema

        @functools.wraps(original_schema_resolve)
        async def observed_schema_resolve(*args: Any, **kwargs: object) -> object:
            started = time.perf_counter()
            result = await original_schema_resolve(*args, **kwargs)
            emit("schema_resolve", seconds=time.perf_counter() - started)
            return result

        self._resolver.resolve_wide_schema = observed_schema_resolve
        original_permits = self._write_permits

        class ObservedPermits:
            async def __aenter__(self) -> None:
                started = time.perf_counter()
                await original_permits.acquire()
                emit("writer_permit", seconds=time.perf_counter() - started)

            async def __aexit__(self, *args: object) -> None:
                original_permits.release()

        self._write_permits = ObservedPermits()

    wide_ingestion.WideIngestionService.__init__ = observed_init

    @functools.wraps(original_resolve)
    async def exact_resolve(self: Any, source: Any) -> object:
        started = time.perf_counter()
        result = await original_resolve(self, source)
        emit("decode_total", seconds=time.perf_counter() - started)
        return result

    wide_ingestion.WideIngestionService._resolve = exact_resolve

    original_flush = wide_ingestion.WideIngestionService._flush

    @functools.wraps(original_flush)
    async def observed_flush(self: Any, pending: Any, **kwargs: object) -> int:
        started = time.perf_counter()
        result = await original_flush(self, pending, **kwargs)
        emit(
            "flush",
            seconds=time.perf_counter() - started,
            records=len(pending),
            partitions=sorted({entry.source.partition for entry in pending}),
            first_offset=pending[0].source.offset,
            last_offset=pending[-1].source.offset,
        )
        return result

    wide_ingestion.WideIngestionService._flush = observed_flush
