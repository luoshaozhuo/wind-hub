"""Modbus outlet startup rollback, single binding and resource release."""

from __future__ import annotations

import socket

import pytest

from sink_service.infrastructure.adapters.outbound.realtime_adapters import ModbusOutput
from tests.industrial_gateway.protocol_helpers import free_port
from tests.sink_service.modbus.modbus_dto import COLLECTOR, DEVICE, FARM, UNIT

pytestmark = [pytest.mark.module, pytest.mark.reliability, pytest.mark.modbus]

POINTS = ((FARM, COLLECTOR, DEVICE, "p1"),)


def _output(port: int) -> ModbusOutput:
    return ModbusOutput(
        host="127.0.0.1",
        port=port,
        unit_id=UNIT,
        points=POINTS,
        value_start=0,
        quality_start=10,
    )


async def test_open_failure_rolls_back_and_leaves_no_half_started_server() -> None:
    port = free_port()
    holder = socket.socket()
    holder.bind(("127.0.0.1", port))
    holder.listen(1)
    output = _output(port)
    with pytest.raises(RuntimeError):
        await output.open()
    # A failed start must not leave a live session behind: close stays safe.
    await output.close()
    holder.close()
    # The port is fully free once the conflicting listener is gone.
    await output.open()
    await output.close()


async def test_normal_close_releases_the_listen_port() -> None:
    port = free_port()
    output = _output(port)
    await output.open()
    await output.close()
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", port))


async def test_repeated_open_binds_the_socket_exactly_once() -> None:
    port = free_port()
    output = _output(port)
    await output.open()
    # Idempotent open: the second call must not attempt a second bind.
    await output.open()
    await output.close()
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", port))
