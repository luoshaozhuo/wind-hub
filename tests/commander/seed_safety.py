"""Test-only durable event seeding via the write-behind production contract."""

from __future__ import annotations

from collections.abc import Sequence
from typing import NamedTuple
from uuid import uuid4
from weakref import WeakKeyDictionary

from commander.application.persistence import BufferedJournal
from commander.domain.command import (
    AcceptedCommand,
    CommandOutcome,
    CommandSpec,
    CommandState,
)
from commander.infrastructure.persistence.safety_store import SafetyStore

_BUFFERS: WeakKeyDictionary[SafetyStore, BufferedJournal] = WeakKeyDictionary()


def _buffer(repository: SafetyStore) -> BufferedJournal:
    buffer = _BUFFERS.get(repository)
    if buffer is None:
        buffer = BufferedJournal(initial_sequence=repository.latest_receive_seq())
        _BUFFERS[repository] = buffer
    return buffer


def _flush(repository: SafetyStore, buffer: BufferedJournal) -> None:
    while buffer.pending_count:
        events = buffer.pending_batch(500)
        repository.save(events)
        buffer.confirm(len(events))


def seed_accept(
    repository: SafetyStore,
    specs: Sequence[CommandSpec],
    *,
    caller_id: str,
    request_id: str | None = None,
) -> tuple[AcceptedCommand, ...]:
    buffer = _buffer(repository)
    request_id = request_id or f"seed-{uuid4().hex}"
    commands = buffer.accept(
        specs,
        caller_id=caller_id,
        request_id=request_id,
    )
    _flush(repository, buffer)
    return commands


def seed_transition(
    repository: SafetyStore,
    command_id: str,
    state: CommandState,
    *,
    outcome: CommandOutcome | None = None,
    error_code: str | None = None,
    error_message: str | None = None,
) -> None:
    buffer = _buffer(repository)
    buffer.transition(
        command_id,
        state,
        outcome=outcome,
        error_code=error_code,
        error_message=error_message,
    )
    _flush(repository, buffer)


class Counts(NamedTuple):
    accepted_total: int
    terminal_counts: dict[str, int]


def safety_counts(repo: SafetyStore) -> Counts:
    """仅测试侧独立核验安全状态，生产巡检不做历史统计。"""
    counts = dict(repo._db.execute("SELECT state,count(*) FROM safety GROUP BY state"))
    return Counts(sum(counts.values()), {k: v for k, v in counts.items() if k != "ACCEPTED"})
