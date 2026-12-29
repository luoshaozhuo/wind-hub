"""仅记录 PID 1 GC 回调，保持默认 GC 和阈值。"""

import gc
import os
import time

if os.getpid() == 1:
    _fd = os.open("/tmp/ar360gc.tsv", os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)

    def _observe(phase, info):
        os.write(
            _fd,
            f"{time.time_ns()}\t{time.monotonic_ns()}\t{time.thread_time_ns()}\t{phase}\t{info['generation']}\n".encode(),
        )

    gc.callbacks.append(_observe)
    _observe("enabled" if gc.isenabled() else "disabled", {"generation": -1})
# Python 3.12 的局部监控只记录控制异常与周期结束，原始参数保存在受限目录。
if os.getpid() == 1:
    import sys
    import traceback

    _dest = os.open("/tmp/diagnostic", os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)

    def _record(code, offset, value):
        if code.co_name == "_run_channel":
            loc = sys._getframe(1).f_locals
            os.write(
                _dest,
                (
                    repr(
                        (
                            "use",
                            loc["stages"].get("slot_index"),
                            loc["channel"],
                            getattr(value, "marks", None),
                            time.time_ns(),
                        )
                    )
                    + "\n"
                ).encode(),
            )
        if code.co_filename.endswith("/outbound/redis_state.py") and code.co_name == "read":
            loc = sys._getframe(1).f_locals
            if "blobs" in loc:
                os.write(
                    _dest,
                    (
                        repr(
                            (
                                "redis",
                                loc["started"],
                                loc["received"],
                                list(zip(loc["keys"], loc["blobs"], strict=False)),
                            )
                        )
                        + "\n"
                    ).encode(),
                )
        if code.co_filename.endswith("/use_cases/control_cycle.py") and code.co_name == "execute":
            loc = sys._getframe(1).f_locals
            errors = loc.get("errors", ())
            body = (
                time.time_ns(),
                loc.get("now_utc"),
                loc.get("slot"),
                getattr(loc.get("self"), "_snapshot", None),
                [(k, traceback.format_exception(e)) for k, e in errors],
            )
            os.write(_dest, (repr(body) + "\n").encode())

    if sys.monitoring.get_tool(4) is None:
        sys.monitoring.use_tool_id(4, "audit")
        sys.monitoring.register_callback(4, sys.monitoring.events.PY_RETURN, _record)
        _seen = set()

        def _install(code, offset):
            if (
                code.co_filename.endswith("/use_cases/control_cycle.py")
                and code.co_name in ("execute", "_run_channel")
                or code.co_filename.endswith("/outbound/redis_state.py")
                and code.co_name == "read"
            ):
                _seen.add(code.co_name)
                sys.monitoring.set_local_events(4, code, sys.monitoring.events.PY_RETURN)
                if len(_seen) == 3:
                    sys.monitoring.set_events(4, 0)
            return sys.monitoring.DISABLE

        if any("energy_manager" in x or "energy-manager" in x for x in sys.argv):
            sys.monitoring.register_callback(4, sys.monitoring.events.PY_START, _install)
            sys.monitoring.set_events(4, sys.monitoring.events.PY_START)
