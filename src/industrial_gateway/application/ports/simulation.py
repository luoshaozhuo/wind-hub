"""Business port for applying an authorized simulation input."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from industrial_gateway.application.variable_store import Scalar


class SubmissionUnknownError(RuntimeError):
    """写请求可能已发出，保留已校验的代次供原标识只读复核。"""

    def __init__(self, generation_id: str) -> None:
        super().__init__("Generator submission result unknown")
        self.generation_id = generation_id


@dataclass(frozen=True, slots=True)
class SimulationInputReceipt:
    accepted: bool
    effective_step: int
    generation_id: str
    message: str
    error_code: str


class SimulationInputPort(Protocol):
    def start(self) -> None: ...

    async def submit(
        self,
        *,
        device_id: str,
        point_id: str,
        value: Scalar,
        request_id: str,
        timeout: float,
        expires_ns: int,
    ) -> SimulationInputReceipt: ...

    async def get_execution(
        self, *, generation_id: str, request_id: str, timeout: float
    ) -> str: ...

    async def close(self) -> None: ...
