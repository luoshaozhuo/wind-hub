"""Atomic, explicit reload of an already-effective business configuration."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Generic, TypeVar

from core.application.runtime_config_model import ConfigSource

ResourceT = TypeVar("ResourceT")


@dataclass(frozen=True, slots=True)
class EffectiveConfiguration(Generic[ResourceT]):
    source: ConfigSource[Any]
    resource: ResourceT
    loaded_at: datetime


@dataclass(frozen=True, slots=True)
class ReloadOutcome:
    result: str
    revision: int
    config_hash: str
    message: str = ""


class RestartRequiredError(Exception):
    """A configuration change cannot safely be applied to a live process."""


class RuntimeReloadManager(Generic[ResourceT]):
    """Own one effective config and serialize explicit, failure-safe reloads.

    prepare must not mutate live resources. activate must switch ownership
    atomically; it must either complete or leave the previous resource active.
    close_old is called only after the new resource is effective.
    """

    def __init__(
        self,
        current: EffectiveConfiguration[ResourceT],
        *,
        fetch: Callable[[], Awaitable[ConfigSource[Any]]],
        prepare: Callable[[ConfigSource[Any]], Awaitable[ResourceT]],
        activate: Callable[[ResourceT], Awaitable[None]],
        discard: Callable[[ResourceT], Awaitable[None]],
        close_old: Callable[[ResourceT], Awaitable[None]],
    ) -> None:
        self._current = current
        self._fetch = fetch
        self._prepare = prepare
        self._activate = activate
        self._discard = discard
        self._close_old = close_old
        self._lock = asyncio.Lock()
        self._last_outcome: ReloadOutcome | None = None

    @property
    def current(self) -> EffectiveConfiguration[ResourceT]:
        return self._current

    @property
    def last_outcome(self) -> ReloadOutcome | None:
        return self._last_outcome

    def _record(self, outcome: ReloadOutcome) -> ReloadOutcome:
        self._last_outcome = outcome
        return outcome

    async def reload(self) -> ReloadOutcome:
        async with self._lock:
            old = self._current
            candidate: ResourceT | None = None
            try:
                source = await self._fetch()
                if source.config_hash == old.source.config_hash:
                    return self._record(
                        ReloadOutcome("UNCHANGED", old.source.revision, old.source.config_hash)
                    )
                candidate = await self._prepare(source)
                await self._activate(candidate)
            except Exception as exc:
                cleanup_error = ""
                if candidate is not None:
                    try:
                        await self._discard(candidate)
                    except Exception as discard_exc:
                        cleanup_error = f"; cleanup failed: {discard_exc}"
                result = "RESTART_REQUIRED" if isinstance(exc, RestartRequiredError) else "FAILED"
                return self._record(
                    ReloadOutcome(
                        result,
                        old.source.revision,
                        old.source.config_hash,
                        str(exc) + cleanup_error,
                    )
                )

            self._current = EffectiveConfiguration(
                source=source,
                resource=candidate,
                loaded_at=datetime.now(UTC),
            )
            try:
                await self._close_old(old.resource)
            except Exception as exc:
                return self._record(
                    ReloadOutcome(
                        "APPLIED",
                        source.revision,
                        source.config_hash,
                        f"applied; cleanup of old resource failed: {exc}",
                    )
                )
            return self._record(ReloadOutcome("APPLIED", source.revision, source.config_hash))
