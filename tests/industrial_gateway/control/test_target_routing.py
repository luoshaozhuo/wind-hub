"""Independent Modbus G1 ingress and PLC Commander routing identity."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from types import SimpleNamespace
from typing import Any

import pytest

from industrial_gateway.application.forwarding import CommandQuery, ForwardRecord
from industrial_gateway.application.runtime import GatewayApplicationRuntime
from industrial_gateway.infrastructure.config.resolution import (
    ResolvedGateway,
    ResolvedServer,
    ResolvedVariable,
)
from industrial_gateway.infrastructure.config.schema import (
    ControlTarget,
    ServerConfig,
    ServerControl,
    TargetMapping,
)

pytestmark = [pytest.mark.module, pytest.mark.functional, pytest.mark.mock_service]


@pytest.mark.parametrize(
    "target_device_id",
    ("WTG_MODBUS_SIM", "WTG_ADS_SIM", "WTG_I104_SIM"),
)
async def test_modbus_ingress_routes_to_independent_plc_device(
    target_device_id: str,
) -> None:
    writes: list[tuple[str, str]] = []
    captured: list[str] = []
    observed: list[tuple[str, str, float]] = []
    callbacks: dict[str, Any] = {}

    class Forwarder:
        @property
        def pending(self) -> int:
            return 0

        @property
        def records(self) -> tuple[ForwardRecord, ...]:
            return ()

        def capture(self, **kwargs: Any) -> bool:
            captured.append(kwargs["event_id"])
            observed.append((kwargs["device_id"], kwargs["point_id"], kwargs["value"]))
            return True

        def pending_for(self, _gateway_id: str) -> int:
            return 0

        async def get_command_result(self, _command_id: str) -> CommandQuery:
            return CommandQuery(state="UNKNOWN")

        async def start(self) -> None:
            pass

        async def stop(self) -> None:
            pass

    class Observability:
        @property
        def ready(self) -> bool:
            return True

        def record(self, _gateway_id: str, _metric: str, value: int = 1) -> None:
            pass

        def pending(self, _gateway_id: str, _count: int) -> None:
            pass

        def latency(self, _gateway_id: str, _duration_ms: float) -> None:
            pass

        def metrics(self, _scope: str, _window_ms: int) -> Any:
            return ()

        def query_events(
            self,
            *,
            filter_text: str = "",
            page_size: int = 100,
            page_token: str = "",
            from_time: datetime | None = None,
            to_time: datetime | None = None,
        ) -> Any:
            return ()

        def event(
            self, _source: str, _message: str, *, severity: str = "INFO", error_code: str = ""
        ) -> None:
            writes.append((_source, _message))

        def start(self, _gateway_ids: Callable[[], tuple[str, ...]]) -> None:
            pass

        async def stop(self) -> None:
            pass

    ingress = ServerConfig(
        server_id="g1",
        device_id="G1_MODBUS_INTERFACE",
        listen_host="127.0.0.1",
        listen_port=15021,
        desired_state="START",
        control=ServerControl(
            enabled=True,
            target=ControlTarget(
                kind="commander",
                endpoint="127.0.0.1:50052",
                token_env="WIND_HUB_GATEWAY_COMMANDER_TOKEN",
            ),
            mappings=(
                TargetMapping(
                    variable_id="ctrlActPow",
                    target_point_id="active_power_setpoint",
                    target_device_id=target_device_id,
                    value_scale=1000,
                ),
            ),
        ),
    )
    resolved = ResolvedServer(
        settings=ingress,
        protocol="modbus",
        variables={
            "ctrlActPow": ResolvedVariable(
                variable_id="ctrlActPow",
                data_type="float32",
                address={},
            )
        },
        registers=(),
        unit_id=1,
    )

    def listener(_server_id: str, _resolved: Any, _store: Any, on_write: Any) -> None:
        callbacks["write"] = on_write
        return None

    runtime = GatewayApplicationRuntime(
        ResolvedGateway(
            service=SimpleNamespace(),
            servers={"g1": resolved},
            revision="config-revision",
        ),
        build_listener=listener,
        build_forwarder=lambda *_args: Forwarder(),
        observability=Observability(),
    )
    await callbacks["write"]("ctrlActPow", 450.0)
    assert captured == [runtime.write_events[-1].event_id]
    assert writes == [("g1", f'variable="ctrlActPow" protocol write event {captured[0]}')]
    assert runtime.instances["g1"].config.protocol == "modbus"
    assert observed == [(target_device_id, "active_power_setpoint", 450000.0)]


@pytest.mark.parametrize("invalid", ("", " "))
def test_blank_target_device_identity_is_rejected(invalid: str) -> None:
    with pytest.raises(ValueError):
        TargetMapping(
            variable_id="ctrlActPow",
            target_point_id="active_power_setpoint",
            target_device_id=invalid,
        )
