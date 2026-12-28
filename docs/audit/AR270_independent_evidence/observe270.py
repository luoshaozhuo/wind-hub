"""旁路查询 G1 事件和同请求 Commander 记录，不发起或重投控制。"""

import pytest, time, threading, os, json, re
from pathlib import Path
import grpc


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_call(item):
    from tests.e2e.test_dcems_control import (
        _events,
        _metadata,
        commander_rpc,
        commander,
        _command_evidence,
    )

    args = item.funcargs.get("int_segment") or item.funcargs.get("live_e2e")
    if not args or "gateway_g1" not in args:
        yield
        return
    ing = args["gateway_g1"]
    cfg = args["commander"]
    done = threading.Event()
    seen = set()
    req = set()

    def worker():
        with (Path(os.environ["D"]) / "events.jsonl").open("a") as f:

            def emit(**kw):
                print(
                    json.dumps(dict(node=item.nodeid, ns=time.time_ns(), **kw)), file=f, flush=True
                )

            while True:
                try:
                    for filter_ in ["protocol write event", "forward "]:
                        for e in _events(ing, filter_):
                            if e.event_id in seen:
                                continue
                            seen.add(e.event_id)
                            m = re.search(
                                r"(?:protocol write event |forward [A-Z_]+: )([0-9a-f]{32})",
                                e.message,
                            )
                            if not m:
                                continue
                            k = m[1]
                            if e.source == ing["gateway_id"]:
                                req.add(k)
                            emit(
                                event=e.event_id,
                                at=e.timestamp.ToJsonString(),
                                gateway=e.source,
                                request=k,
                                code=e.error_code,
                                description=e.message.split(" reason=")[0],
                                rpc=re.findall("StatusCode[.]([A-Z_]+)", e.message),
                            )
                except Exception as exc:
                    emit(error=type(exc).__name__)
                if done.wait(0.4):
                    break
            with grpc.insecure_channel(cfg["endpoint"]) as ch:
                api = commander_rpc.CommanderServiceStub(ch)
                for rid in sorted(req):
                    try:
                        result = api.GetRequestResult(
                            commander.GetRequestResultRequest(request_id=rid),
                            metadata=_metadata(cfg["gateway_query_token_env"]),
                            timeout=1,
                        )
                        emit(request=rid, receipt=_command_evidence(result))
                    except grpc.RpcError as exc:
                        emit(request=rid, error=exc.code().name)

    thread = threading.Thread(target=worker, daemon=True)
    thread.start()
    try:
        yield
    finally:
        done.set()
        thread.join(15)
