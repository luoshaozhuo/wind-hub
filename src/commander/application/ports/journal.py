"""Application-owned runtime repository contract."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from commander.domain.command import CommandResult


@dataclass(frozen=True, slots=True)
class JournalMetrics:
    used_bytes: int


class JournalPort(Protocol):
    def task_intents(self, service: str) -> dict[str, tuple[str, str, bool]]: ...

    def set_task_intent(
        self,
        service: str,
        task: str,
        device: str,
        binding: str,
        running: bool,
        caller: str,
        request_id: str,
        revision: str,
    ) -> bool: ...

    @property
    def operational(self) -> bool: ...

    def get(self, command_id: str) -> CommandResult | None: ...

    def get_request(self, request_id: str, caller_id: str) -> tuple[CommandResult, ...]: ...

    def recover(self) -> tuple[str, ...]: ...

    def commit_settlement(self, device_id: str, command_ids: tuple[str, ...]) -> None: ...

    def has_settlement(self, command_id: str) -> bool: ...

    def latest_receive_seq(self) -> int: ...

    def recovery_blocked_devices(self) -> frozenset[str]: ...

    def save(self, results: Sequence[CommandResult]) -> None: ...

    def unknown_commands_for_device(self, device_id: str) -> tuple[str, ...]: ...

    def metrics(self) -> JournalMetrics: ...

    def close(self) -> None: ...
