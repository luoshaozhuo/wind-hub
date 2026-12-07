"""Atomic configuration reload behavior independent of protobuf and network."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from core.application.runtime_config_model import ConfigSource
from core.application.runtime_reload import (
    EffectiveConfiguration,
    RestartRequiredError,
    RuntimeReloadManager,
)

pytestmark = [pytest.mark.module, pytest.mark.functional]


def _source(config_hash: str) -> ConfigSource[object]:
    return ConfigSource(config_hash=config_hash, config=object())


@pytest.mark.asyncio
async def test_same_config_hash_is_unchanged_without_rebuilding() -> None:
    initial = _source("same")
    fetched = _source("same")

    async def fetch() -> ConfigSource[object]:
        return fetched

    async def forbidden(*_args: object) -> None:
        raise AssertionError("unchanged reload must not rebuild")

    manager: RuntimeReloadManager[str] = RuntimeReloadManager(
        EffectiveConfiguration(initial, "old", datetime.now(UTC)),
        fetch=fetch,
        prepare=forbidden,  # type: ignore[arg-type]
        activate=forbidden,
        discard=forbidden,
        close_old=forbidden,
    )
    result = await manager.reload()
    assert result.result == "UNCHANGED"
    assert result.config_hash == "same"
    assert manager.current.resource == "old"


@pytest.mark.asyncio
async def test_restart_required_preserves_old_resource() -> None:
    initial = _source("old")

    async def fetch() -> ConfigSource[object]:
        return _source("new")

    async def prepare(_source: ConfigSource[object]) -> str:
        raise RestartRequiredError("controlled restart")

    async def noop(_resource: str) -> None:
        return None

    manager = RuntimeReloadManager(
        EffectiveConfiguration(initial, "old", datetime.now(UTC)),
        fetch=fetch,
        prepare=prepare,
        activate=noop,
        discard=noop,
        close_old=noop,
    )
    result = await manager.reload()
    assert result.result == "RESTART_REQUIRED"
    assert result.config_hash == "old"
    assert manager.current.source is initial
    assert manager.current.resource == "old"


@pytest.mark.asyncio
async def test_valid_changed_config_is_applied_and_closes_old_resource() -> None:
    old = _source("old")
    new = _source("new")
    actions: list[str] = []

    async def fetch() -> ConfigSource[object]:
        return new

    async def prepare(_candidate: ConfigSource[object]) -> str:
        actions.append("prepare")
        return "new"

    async def activate(value: str) -> None:
        actions.append(f"activate:{value}")

    async def discard(value: str) -> None:
        actions.append(f"discard:{value}")

    async def close_old(value: str) -> None:
        actions.append(f"close:{value}")

    manager = RuntimeReloadManager(
        EffectiveConfiguration(old, "old", datetime.now(UTC)),
        fetch=fetch,
        prepare=prepare,
        activate=activate,
        discard=discard,
        close_old=close_old,
    )
    result = await manager.reload()
    assert result.result == "APPLIED"
    assert result.config_hash == "new"
    assert manager.current.source is new
    assert manager.current.resource == "new"
    assert actions == ["prepare", "activate:new", "close:old"]


@pytest.mark.asyncio
async def test_activation_failure_discards_candidate_without_switching() -> None:
    old = _source("old")
    discarded: list[str] = []

    async def fetch() -> ConfigSource[object]:
        return _source("new")

    async def prepare(_candidate: ConfigSource[object]) -> str:
        return "new"

    async def activate(_candidate: str) -> None:
        raise RuntimeError("activation failed")

    async def discard(candidate: str) -> None:
        discarded.append(candidate)

    async def close_old(_previous: str) -> None:
        raise AssertionError("old resource must remain active")

    manager = RuntimeReloadManager(
        EffectiveConfiguration(old, "old", datetime.now(UTC)),
        fetch=fetch,
        prepare=prepare,
        activate=activate,
        discard=discard,
        close_old=close_old,
    )
    result = await manager.reload()
    assert result.result == "FAILED"
    assert result.config_hash == "old"
    assert manager.current.source is old
    assert manager.current.resource == "old"
    assert discarded == ["new"]
