import time, json, functools, os
from energy_manager.application.use_cases.control_cycle import ControlCycleUseCase
from energy_manager.application.services.control_engine import ControlEngine
from energy_manager.application.use_cases.control_input import ControlInputManager


def log(*args):
    with open(os.environ["TRACE290"], "a") as f:
        print(json.dumps([time.time(), time.monotonic_ns(), *args]), file=f)


def sync(cls, name):
    orig = getattr(cls, name)

    @functools.wraps(orig)
    def capture(self, *a, **kw):
        try:
            v = orig(self, *a, **kw)
        except Exception as e:
            log(name, "exc", type(e).__name__, str(e)[:80])
            raise
        if v is not None or name in ["isolate_devices", "require_new_cycle", "accept"]:
            log(
                name,
                str(a[0])[:12] if a else "-",
                str(getattr(v, "target", None)),
                bool(getattr(v, "joint", None)),
                str(getattr(v, "reason", None)),
            )
        return v

    setattr(cls, name, capture)


def pytest_configure(config):
    for name in [
        "tick_target",
        "tick_send",
        "tick_allocation",
        "require_new_cycle",
        "isolate_devices",
    ]:
        sync(ControlEngine, name)
    sync(ControlInputManager, "accept")
    old = ControlCycleUseCase.execute

    async def record(self, *a, **kw):
        v = await old(self, *a, **kw)
        if v.errors or v.decision or v.queried or v.dispatched:
            log(
                "cycle",
                v.decision,
                [str(e)[:90] for _, e in v.errors],
                len(v.queried),
                bool(v.dispatched),
            )
        return v

    ControlCycleUseCase.execute = record
