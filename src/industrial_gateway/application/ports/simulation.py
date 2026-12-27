"""Business port for applying an authorized simulation input."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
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
        before_submit: Callable[[str], Awaitable[None]] | None = None,
    ) -> SimulationInputReceipt: ...

    async def get_execution(
        self, *, generation_id: str, request_id: str, timeout: float
    ) -> str: ...

    async def close(self) -> None: ...


class ExecutionJournal(Protocol):
    """仅记录下行执行身份，不提供重发能力。"""

    def lookup(self, key: tuple[str, str, str]) -> tuple[str, str, str] | None: ...

    def reserve(
        self, key: tuple[str, str, str], digest: str, execution: str, generation: str
    ) -> None: ...
