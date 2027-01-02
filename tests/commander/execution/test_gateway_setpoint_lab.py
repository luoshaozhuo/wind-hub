"""Isolation checks against the production executor and SQLite journal."""

import asyncio
import time
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest

from commander.application.admission import AdmissionUnavailableError
from commander.domain.command import CommandState
from industrial_gateway.application.runtime import GatewayApplicationRuntime
from tests.commander.component_helpers import FakeSession, build_executor, make_spec

OUTPUTS = frozenset({("WT01", "p"), ("WT01", "q")})


def spec(point="p", seconds=2):
    return replace(make_spec(point), expires_at=datetime.now(UTC) + timedelta(seconds=seconds))


def key():
    return f"gw-{time.time_ns()}-{uuid4().hex}"


async def test_capture_to_executor(control, buffer):
    gateway = Mock()
    forward = Mock()
    gateway.forwarders = {"station": forward}
    mapping = SimpleNamespace(
        variable_id="cmd", value_scale=1.0, target_point_id="p", target_device_id="WT01"
    )
    cfg = SimpleNamespace(enabled=True, simulation=None, mappings=[mapping])
    resolved = SimpleNamespace(
        settings=SimpleNamespace(control=cfg, desired_state="START"), variables={}
    )
    ex = build_executor(control, {"WT01": FakeSession()}, continuous_outputs=OUTPUTS)
    try:
        GatewayApplicationRuntime._make_instance(gateway, "station", resolved, "ref-abc")
        await gateway._build_listener.call_args.args[-1]("cmd", 12.5)
        event = forward.capture.call_args.kwargs
        request = event["event_id"]
        assert gateway.observability.event.call_args.args[1].endswith(request)
        (a,) = await ex.accept([spec(event["point_id"])], caller_id="gateway", request_id=request)
        assert buffer.is_cycle("gateway", request)
        assert (await ex.wait(a.command_id)).state == CommandState.SUCCEEDED
    finally:
        assert not await ex.close()


@pytest.mark.parametrize("kind", ["operation", "pulse", "bool", "no_expiry", "legacy", "operator"])
async def test_durable_before_wire(control, buffer, repository, sqlite_writer, kind):
    checked = []

    async def check(item, caller):
        checked.append(item.operation_id)

    s = FakeSession()
    ex = build_executor(control, {"WT01": s}, continuous_outputs=OUTPUTS, operation_check=check)
    item = spec()
    if kind == "operation":
        item = replace(item, operation_id="approved")
    if kind == "pulse":
        item = spec("reset")
    if kind == "bool":
        item = replace(item, value=True)
    if kind == "no_expiry":
        item = make_spec("p")
    k = uuid4().hex if kind == "legacy" else key()
    caller = "operator" if kind == "operator" else "gateway"
    try:
        (a,) = await ex.accept([item], caller_id=caller, request_id=k)
        assert not buffer.is_cycle(caller, k)
        assert sqlite_writer.submit(repository.reserved, a.request_id, a.caller_id).result()
        assert (await ex.wait(a.command_id)).state == CommandState.SUCCEEDED
        if kind == "operation":
            assert checked == ["approved", "approved"]
    finally:
        assert not await ex.close()


async def test_no_replay_or_collision(control):
    s = FakeSession()
    ex = build_executor(control, {"WT01": s}, continuous_outputs=OUTPUTS)
    k = key()
    item = spec()
    try:
        a = await ex.accept([item], caller_id="gateway", request_id=k)
        assert a == await ex.accept([item], caller_id="gateway", request_id=k)
        with pytest.raises(FileExistsError):
            await ex.accept([replace(item, value=22)], caller_id="gateway", request_id=k)
        assert (await ex.wait(a[0].command_id)).state == CommandState.SUCCEEDED
        assert s.one_calls == ["p"]
    finally:
        assert not await ex.close()
    other = build_executor(control, {"WT01": s}, continuous_outputs=OUTPUTS)
    try:
        with pytest.raises(AdmissionUnavailableError):
            await other.accept([item], caller_id="gateway", request_id=k)
    finally:
        assert not await other.close()


@pytest.mark.parametrize("action", ["revoke", "expire", "isolate", "operation"])
async def test_interlocks(control, action):
    s = FakeSession(connect_delay=0.04)
    ex = build_executor(
        control,
        {"WT01": s},
        continuous_outputs=OUTPUTS,
        initially_blocked=frozenset({"WT01"}) if action == "isolate" else frozenset(),
    )
    try:
        if action == "isolate":
            with pytest.raises(AdmissionUnavailableError):
                await ex.accept([spec()], caller_id="gateway", request_id=key())
        elif action == "operation":
            with pytest.raises(PermissionError):
                await ex.accept(
                    [replace(spec(), operation_id="unapproved")],
                    caller_id="gateway",
                    request_id=key(),
                )
        else:
            (a,) = await ex.accept(
                [spec(seconds=0.015 if action == "expire" else 2)],
                caller_id="gateway",
                request_id=key(),
            )
            if action == "revoke":
                ex._authorize = lambda _: False
                ex._writer._authorize = ex._authorize
            assert (await ex.wait(a.command_id)).state != CommandState.SUCCEEDED
        assert not s.one_calls
    finally:
        blocked = await ex.close()
        assert blocked == (frozenset({"WT01"}) if action == "isolate" else frozenset())


async def test_stop_releases_idle(control):
    s = FakeSession()
    ex = build_executor(control, {"WT01": s}, continuous_outputs=OUTPUTS, idle_timeout=0.02)
    try:
        (a,) = await ex.accept([spec()], caller_id="gateway", request_id=key())
        await ex.wait(a.command_id)
        await asyncio.sleep(0.06)
        assert s.is_open()
        await ex.drain_task("WT01")
        assert not s.is_open()
    finally:
        assert not await ex.close()


async def test_pulse_cannot_bypass_blocked_commit(control, repository, sqlite_writer, monkeypatch):
    import threading

    started = threading.Event()
    release = threading.Event()
    save = repository.save

    def blocked(items):
        started.set()
        assert release.wait(4)
        save(items)

    monkeypatch.setattr(repository, "save", blocked)
    session = FakeSession()
    ex = build_executor(control, {"WT01": session}, continuous_outputs=OUTPUTS)
    t = asyncio.create_task(ex.accept([spec("reset")], caller_id="gateway", request_id=key()))
    try:
        assert await asyncio.to_thread(started.wait, 2)
        await asyncio.sleep(0.12)
        assert not t.done() and not session.one_calls
        release.set()
        (a,) = await t
        assert sqlite_writer.submit(repository.reserved, a.request_id, a.caller_id).result()
        assert (await ex.wait(a.command_id)).state == CommandState.SUCCEEDED
        assert session.one_calls == ["reset"]
    finally:
        release.set()
        await t
        assert not await ex.close()


async def test_expired_follower_never_sent(control):
    session = FakeSession(write_delay=0.13)
    ex = build_executor(control, {"WT01": session}, continuous_outputs=OUTPUTS)
    try:
        (a,) = await ex.accept([spec("p")], caller_id="gateway", request_id=key())
        (b,) = await ex.accept([spec("q", 0.07)], caller_id="gateway", request_id=key())
        assert (await ex.wait(a.command_id)).state == CommandState.SUCCEEDED
        assert (await ex.wait(b.command_id)).state == CommandState.EXPIRED
        assert session.one_calls == ["p"]
    finally:
        assert not await ex.close()


async def test_lost_storage_capacity_stops_fast_path(control):
    session = FakeSession()
    ex = build_executor(control, {"WT01": session}, continuous_outputs=OUTPUTS)
    ex.set_storage_admission(False)
    try:
        with pytest.raises(OverflowError):
            await ex.accept([spec()], caller_id="gateway", request_id=key())
        assert not session.one_calls
    finally:
        assert not await ex.close()
