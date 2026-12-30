"""仅记录 G1 的转发状态、队列深度和 RPC 起点。"""

import os
import sys
import time

if os.getpid() == 1:
    fd = os.open("/tmp/g1.audit", os.O_APPEND | os.O_CREAT | os.O_WRONLY, 0o600)

    def event(c, o):
        if c.co_name == "_record" and c.co_filename.endswith("/application/forwarding.py"):
            locals_map = sys._getframe(1).f_locals
            e = locals_map["record"]
            os.write(
                fd,
                (
                    f"{time.time_ns()} {e.event_id} {e.device_id} {e.point_id} {e.state.value} "
                    f"{locals_map['self']._queue.qsize()} {e.captured_at.isoformat()}\n"
                ).encode(),
            )
        elif c.co_name == "submit" and c.co_filename.endswith("/grpc/commander_client.py"):
            locals_map = sys._getframe(1).f_locals
            os.write(
                fd,
                (
                    f"{time.time_ns()} {locals_map['request_id']} {locals_map['device_id']} "
                    f"{locals_map['point_id']} rpc 0 -\n"
                ).encode(),
            )
        else:
            return sys.monitoring.DISABLE

    sys.monitoring.use_tool_id(3, "forward")
    sys.monitoring.register_callback(3, sys.monitoring.events.PY_START, event)
    sys.monitoring.set_events(3, sys.monitoring.events.PY_START)
