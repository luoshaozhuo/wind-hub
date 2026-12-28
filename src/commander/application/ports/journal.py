"""Application-owned runtime repository contract."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Protocol

from commander.domain.command import CommandResult, Feedback


@dataclass(frozen=True, slots=True)
class JournalMetrics:
    used_bytes: int
    accepted_total: int
    pending_events: int
    oldest_pending_age_ms: float
    terminal_counts: tuple[tuple[str, int], ...]


class JournalPort(Protocol):
    def task_intents(self, service: str) -> dict[str, tuple[str, str, bool]]: ...

    def set_task_intent(
        self,
        service: str,
        task: str,
        device: str,
        gateway: str,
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

    def feedback_pending(self, after: str, limit: int) -> tuple[CommandResult, ...]: ...

    def feedback(self, command_id: str) -> Feedback | None: ...

    def close_observation(self, device: str, point: str, successor: str) -> None: ...

    def append_feedback_many(self, updates: tuple[tuple[str, Feedback], ...]) -> None: ...

    def append_feedback(self, command_id: str, evidence: Feedback) -> None: ...

    def has_settlement(self, command_id: str) -> bool: ...

    def latest_receive_seq(self) -> int: ...

    def recovery_blocked_devices(self) -> frozenset[str]: ...

    def append_events(self, events: Sequence[dict[str, Any]]) -> None: ...

    def pending_events(self, limit: int = 100) -> tuple[dict[str, Any], ...]: ...

    def mark_published(self, event_id: str) -> None: ...

    def record_publish_failure(self, event_id: str) -> None: ...

    def cleanup(self, limit: int = 100) -> int: ...

    def unknown_commands_for_device(self, device_id: str) -> tuple[str, ...]: ...

    def metrics(self) -> JournalMetrics: ...

    def close(self) -> None: ...
