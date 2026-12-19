"""Capture the native handoff boundary per call, including worker threads."""

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import UTC, datetime


@dataclass(slots=True)
class Dispatch:
    started: datetime | None = None


_current: ContextVar[Dispatch | None] = ContextVar("dispatch", default=None)


@contextmanager
def observe_dispatch() -> Iterator[Dispatch]:
    evidence = Dispatch()
    token = _current.set(evidence)
    try:
        yield evidence
    finally:
        _current.reset(token)


def mark_handoff() -> None:
    """Candidate only. The caller must verify a native response before publication."""
    evidence = _current.get()
    if evidence is not None and evidence.started is None:
        evidence.started = datetime.now(UTC)
