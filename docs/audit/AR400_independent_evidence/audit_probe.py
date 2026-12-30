"""只在取证镜像的 Commander 进程内聚合事件，不逐事件写盘。"""

import collections
import json
import os
import sys
import time

if os.getpid() == 1 and any("commander" in x for x in sys.argv):
    mon = sys.monitoring
    counts = collections.Counter()
    agent = None
    last = 0
    names = {
        "persistence.py": {"_add", "confirm", "stop"},
        "event_repository.py": {
            "append_events",
            "pending_events",
            "mark_published",
            "record_publish_failure",
            "cleanup",
        },
        "nats_audit.py": {"publish"},
        "audit.py": {"_run", "stop"},
    }
    dest = os.open("/tmp/audit400", os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)

    def report(force=False):
        global last
        now = time.time_ns()
        if force or now - last >= 1_000_000_000:
            last = now
            counts["alive"] = int(agent is not None and agent.operational)
            os.write(dest, (json.dumps([now, dict(counts)]) + "\n").encode())

    def begin(code, off):
        global agent, ack
        n = code.co_name
        if (
            n not in names.get(code.co_filename.rsplit("/", 1)[-1], ())
            or "/commander/" not in code.co_filename
        ):
            return mon.DISABLE
        mon.set_local_events(2, code, mon.events.PY_RETURN)
        if n == "_run":
            agent = sys._getframe(1).f_locals["self"]
        if n == "publish":
            ack = time.monotonic_ns()
            counts["send"] += 1
        if n == "stop":
            counts[code.co_filename.split("/")[-1] + "_stop_ns"] = time.time_ns()
            report(True)

    def end(code, off, v):
        n = code.co_name
        counts[n] += 1
        if n == "publish":
            counts["ack_ns"] += time.monotonic_ns() - ack
        if n == "append_events":
            counts["persisted"] += len(sys._getframe(1).f_locals["events"])
        if n == "pending_events":
            counts["batch_" + str(len(v))] += 1
            counts["retry"] += sum(e.get("attempts", 0) > 0 for e in v)
        if n == "cleanup":
            counts["deleted"] += v
        if n == "stop":
            counts[code.co_filename.split("/")[-1] + "_result"] = str(v)
        if n in ("_add", "pending_events", "stop", "mark_published"):
            report(n == "stop")

    mon.use_tool_id(2, "audit400")
    mon.register_callback(2, mon.events.PY_START, begin)
    mon.register_callback(2, mon.events.PY_RETURN, end)
    mon.set_events(2, mon.events.PY_START)
