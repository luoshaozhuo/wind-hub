import asyncio
import gc
import os
import sys
import time

M = sys.monitoring
fd = os.open("/tmp/wh360", os.O_APPEND | os.O_CREAT | os.O_WRONLY, 0o600)
pid = os.getpid()


def log(*a):
    os.write(fd, (" ".join(map(str, (time.time_ns(), pid, *a))) + "\n").encode())


def collect(ph, x):
    log("gc", ph, x["generation"])


gc.callbacks.append(collect)


def beat(loop, due):
    now = loop.time()
    log("loop", round((now - due) * 1e9))
    loop.call_at(now + 0.02, beat, loop, now + 0.02)


active = False


def mark(c, o, v):
    n = c.co_name
    entry = sys._getframe(1).f_locals
    obj = entry.get("self")
    if n == "_on_message":
        b = entry.get("batch")
        if b:
            log(
                n,
                "end",
                entry["received_ns"],
                b.batch_id,
                obj.routed_values_total,
                sum(e.dropped_total for e in obj._engines.values()),
                sum(s.pending_msgs for s in obj._subscriptions.values()),
            )
    elif n == "decode":
        log("decoded", v.batch_id, len(v.samples))
    elif n == "write_batch":
        a = entry["samples"]
        log(
            n,
            "end",
            len(a),
            a[0].batch_id,
            a[-1].batch_id,
            entry.get("write_ns", 0),
            *[entry.get("results", []).count(i) for i in (1, 0, 2, -1)],
            int(bool(v.error)),
            int(v.native_unknown),
        )
    elif n == "_acquire":
        log("quota", entry["sink_id"], id(asyncio.current_task()))
    elif n == "_send":
        log("send", entry["batch"].batch_id, obj.dropped, obj.failed, obj._queue.qsize())
    elif n == "_mark_publish":
        log(
            "pub",
            entry["batch"].batch_id,
            entry["sent_ns"],
            obj.attempted,
            obj.dropped,
            obj.failed,
            obj._queue.qsize(),
        )
    elif n == "admit":
        log(
            "sample",
            obj.plan.device.device_id,
            round(entry["scheduled"] * 1e9),
            entry["read_start_ns"],
            entry["read_end_ns"],
            entry["skipped"],
            round(entry["read_finished"] * 1e9),
            round(entry["stamp"].timestamp() * 1e6),
        )
    elif n == "_write_locked":
        log("settle", entry["samples"][0].batch_id, int(bool(v.error)))
    elif n == "_integer_array":
        log("reply", len(v))


def got(c, o, v):
    log("got", id(sys._getframe(1).f_locals["self"]), id(asyncio.current_task()))


targets = {
    "nats_consumer.py": ("_on_message",),
    "acquisition_frame.py": ("decode",),
    "realtime_runtime.py": ("write_slot", "_write_locked"),
    "realtime_adapters.py": ("write_batch", "_integer_array"),
    "output_quota.py": ("_acquire",),
    "publisher.py": ("_mark_publish", "_send"),
    "acquisition.py": ("admit",),
}


def start(c, o):
    global active
    n = c.co_name
    if n not in targets.get(c.co_filename.rsplit("/", 1)[-1], ()):
        return M.DISABLE
    if n == "_send" and "/collector/" not in c.co_filename:
        return M.DISABLE
    if n == "write_batch" and c.co_firstlineno > 400:
        return M.DISABLE
    if n in ("decode", "_on_message", "_write_locked", "write_slot", "write_batch", "_acquire"):
        entry = sys._getframe(1).f_locals
        if n == "decode" and entry.get("mode") != "realtime":
            return M.DISABLE
        if n == "_on_message" and not active:
            loop = asyncio.get_running_loop()
            loop.call_later(0.02, beat, loop, loop.time() + 0.02)
            active = True
        if n == "write_slot":
            log("request", id(entry["self"]), id(asyncio.current_task()))
        if n in ("write_batch", "_write_locked"):
            a = entry["samples"]
            log(
                n,
                "start",
                len(a),
                a[0].batch_id,
                a[-1].batch_id,
                id(entry["self"]),
                id(asyncio.current_task()),
                ",".join(dict.fromkeys(x.batch_id for x in a)),
            )
        if n == "_acquire":
            log("ask", entry["sink_id"], id(asyncio.current_task()))
    M.set_local_events(4, c, M.events.PY_YIELD if n == "write_slot" else M.events.PY_RETURN)


M.use_tool_id(4, "audit")
M.register_callback(4, M.events.PY_START, start)
M.register_callback(4, M.events.PY_RETURN, mark)
M.register_callback(4, M.events.PY_YIELD, got)
M.set_events(4, M.events.PY_START)
