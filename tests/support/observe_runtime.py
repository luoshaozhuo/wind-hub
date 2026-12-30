"""仅由隔离验收栈挂载的进程探针。缺失记录使验收失败。"""

from __future__ import annotations

import json
import runpy
import sys
from pathlib import Path
from typing import Any
from unittest.mock import patch

ROOT = Path("/observations")


def append(filename: str, data: dict[str, Any]) -> None:
    with (ROOT / filename).open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(data, allow_nan=False) + "\n")


def observe_commands() -> None:
    from commander.application.persistence import BufferedJournal
    from commander.domain.command import TERMINAL_STATES

    accept = BufferedJournal.accept
    transition = BufferedJournal.transition_many

    def capture(buf: BufferedJournal, key: str) -> None:
        r = buf.get_cached(key)
        assert r is not None and r.updated_at
        cmd = r.command
        append(
            "commands.jsonl",
            {
                "command_id": key,
                "request_id": cmd.request_id,
                "caller_id": cmd.caller_id,
                "device_id": cmd.spec.device_id,
                "point_id": cmd.spec.point_id,
                "requested_value": cmd.spec.value,
                "state": r.state.value,
                "occurred_at": r.updated_at.isoformat(),
                "event_type": "COMPLETED" if r.state in TERMINAL_STATES else r.state.value,
                "outcome": r.outcome.value if r.outcome else None,
                "dispatched_at": r.dispatched_at.isoformat() if r.dispatched_at else None,
            },
        )

    def accepted(buf: BufferedJournal, *args: Any, **kwargs: Any) -> Any:
        commands = accept(buf, *args, **kwargs)
        for cmd in commands:
            capture(buf, cmd.command_id)
        return commands

    def changed(buf: BufferedJournal, changes: Any) -> None:
        transition(buf, changes)
        for item in changes:
            capture(buf, item[0])

    patch.object(BufferedJournal, "accept", accepted).start()
    patch.object(BufferedJournal, "transition_many", changed).start()


def observe_generator() -> None:
    from data_generator.application.runtime import Runtime
    from data_generator.domain.model import DataBatch

    snapshot = Runtime._snapshot
    deliver = Runtime._deliver

    def capture(batch: DataBatch, kind: str) -> None:
        append(
            f"{batch.source_id}-{kind}.jsonl",
            {
                "generation_id": batch.source_id,
                "sequence": batch.sequence,
                "produced_at": batch.produced_at.isoformat(),
                "probe": kind,
                "points": [
                    {
                        "device_id": v.device_id,
                        "point_id": v.point_id,
                        "value": v.value,
                        "source_time": v.source_time.isoformat() if v.source_time else None,
                    }
                    for v in batch.points
                ],
            },
        )

    def computed(runtime: Runtime, *args: Any, **kwargs: Any) -> DataBatch:
        batch = snapshot(runtime, *args, **kwargs)
        capture(batch, "model")
        return batch

    async def sending(
        runtime: Runtime, generation: Any, batch: DataBatch, *args: Any, **kwargs: Any
    ) -> str:
        capture(batch, "delivery")
        return await deliver(runtime, generation, batch, *args, **kwargs)

    patch.object(Runtime, "_snapshot", computed).start()
    patch.object(Runtime, "_deliver", sending).start()


if __name__ == "__main__":
    if sys.argv[-1] == "commander":
        observe_commands()
    elif sys.argv[-1] == "data-generator":
        observe_generator()
    else:
        raise ValueError("unsupported observation target")
    runpy.run_module("windhub_entrypoint", run_name="__main__", alter_sys=True)
