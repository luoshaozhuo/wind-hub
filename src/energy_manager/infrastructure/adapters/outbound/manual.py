"""Manual device ownership in the same transaction as a Commander request."""

from __future__ import annotations

import json
import math
import sqlite3
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC

from contracts import commander_pb2 as cmd
from energy_manager.infrastructure.runtime_schema import initialize


@dataclass(frozen=True, slots=True)
class ManualRequest:
    device: str
    channel: str
    operation: str
    release: bool
    value: float
    source_time: float
    expires: float
    digest: str
    tolerance: float
    receipt: bytes


Observation = tuple[float, float]
ObserveOperation = Callable[[str, str, str], Observation | None]


class ManualJournal:
    def __init__(self, db: sqlite3.Connection) -> None:
        self.observe: ObserveOperation | None = None
        self.db = db
        initialize(db)
        if db.execute("""SELECT 1 FROM em_override a WHERE
            a.state NOT IN ('PENDING','HELD','ISOLATED','RELEASED') OR
            (a.state='PENDING' AND NOT EXISTS(SELECT 1 FROM pending p
              WHERE p.request_id=a.request_id))""").fetchone():
            raise ValueError("invalid manual ownership journal")
        self._restored = {
            r[0] for r in db.execute("SELECT request_id FROM em_override WHERE state='PENDING'")
        }
        db.execute("UPDATE em_override SET state='ISOLATED' WHERE state='HELD'")

    def replay(self, key: str, digest: str) -> bytes | None:
        row = self.db.execute(
            """SELECT digest,reply FROM em_receipt WHERE actor='control'
            AND method='SetControlTarget' AND request_id=?""",
            (key,),
        ).fetchone()
        if not row:
            return None
        if row[0] != digest:
            raise FileExistsError("manual request identity conflict")
        if not row[1]:
            raise RuntimeError("manual outcome is unresolved or isolated")
        return bytes(row[1])

    def blocks_automatic(self, channel: str) -> bool:
        """占用超时不构成解除，等待独立回读完成。"""
        return (
            self.db.execute(
                "SELECT 1 FROM em_override WHERE channel=? AND state!='RELEASED' LIMIT 1",
                (channel,),
            ).fetchone()
            is not None
        )

    def holds(self, now: float, revision: str) -> dict[tuple[str, str], float | None]:
        result: dict[tuple[str, str], float | None] = {}
        isolated = set()
        for (
            device,
            channel,
            state,
            target,
        ) in self.db.execute("""SELECT device_id,channel,state,target
            FROM em_override WHERE state!='RELEASED'"""):
            item = json.loads(target)
            if state == "HELD" and item["revision"] == revision:
                if now < item["expires"]:
                    result[device, channel] = item["value"]
                else:
                    result[device, channel] = None
            else:
                isolated.add(device)
        for device in isolated:
            result[device, "p"] = None
            result[device, "q"] = None
        return result

    def reserve(self, key: str, item: ManualRequest, expected: float, revision: str) -> None:
        for channel, status, target in self.db.execute(
            "SELECT channel,state,target FROM em_override WHERE device_id=?", (item.device,)
        ):
            old = json.loads(target)
            if channel == item.channel and item.source_time <= old["source"]:
                raise ValueError("out of order device command")
            if (
                not item.release
                and status != "RELEASED"
                and (status != "HELD" or old["revision"] != revision)
            ):
                raise PermissionError("device requires a confirmed release")
        target = json.dumps(
            {
                "release": item.release,
                "value": item.value,
                "expected": expected,
                "tolerance": item.tolerance,
                "source": item.source_time,
                "expires": item.expires,
                "revision": revision,
                "operation": item.operation,
            },
            allow_nan=False,
        ).encode()
        self.db.execute(
            """INSERT INTO em_receipt VALUES
            ('control','SetControlTarget',?,?,NULL,?,?)""",
            (key, item.digest, b"", time.time_ns() // 1000000),
        )
        self.db.execute(
            """INSERT OR REPLACE INTO em_override VALUES
            (?,?,?,'control',?,'PENDING',?)""",
            (item.device, item.channel, key, int(item.expires * 1000), target),
        )

    def confirmed(self, key: str, result: cmd.GetRequestResultResponse) -> str | None:
        row = self.db.execute(
            """SELECT target FROM em_override WHERE request_id=?
            AND state='PENDING'""",
            (key,),
        ).fetchone()
        if not row:
            return None
        data = json.loads(row[0])
        release, expected, tolerance, source, expiry = (
            data[k] for k in ("release", "expected", "tolerance", "source", "expires")
        )
        if result.state != "SUCCEEDED" or len(result.commands) != 1:
            return "ISOLATED"
        item = result.commands[0]
        if (
            not item.io_settled
            or item.outcome != "CONFIRMED_SUCCESS"
            or not item.HasField("dispatched_at")
            or not item.HasField("updated_at")
        ):
            return "ISOLATED"
        sent = item.dispatched_at.ToDatetime(tzinfo=UTC).timestamp()
        completed = item.updated_at.ToDatetime(tzinfo=UTC).timestamp()
        now = time.time()
        if not source <= sent <= completed <= now or completed >= expiry or now >= expiry:
            return "ISOLATED"
        evidence = (
            self.observe(data["operation"], item.device_id, data["revision"])
            if self.observe
            else None
        )
        if evidence is None or not completed < evidence[0] <= now:
            return "PENDING"
        at, value = evidence
        if not math.isfinite(value) or abs(value - expected) > tolerance:
            return "PENDING"
        data["observation"] = {"sample_time": at, "value": value}
        self.db.execute(
            "UPDATE em_override SET target=? WHERE request_id=? AND state='PENDING'",
            (json.dumps(data, allow_nan=False).encode(), key),
        )
        if release:
            return "RELEASED"
        return "ISOLATED" if key in self._restored else "HELD"

    def finish(self, key: str, status: str) -> None:
        self.db.execute(
            "UPDATE em_override SET state=? WHERE request_id=? AND state='PENDING'", (status, key)
        )

    def acknowledge(self, key: str, reply: bytes) -> None:
        self.db.execute(
            """UPDATE em_receipt SET reply=? WHERE actor='control'
            AND method='SetControlTarget' AND request_id=?""",
            (reply, key),
        )
