"""Storage Reload: distinguish semantic repins from restart-only settings."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import cast

import pytest

from core.infrastructure.runtime_config import CurrentRuntimeConfig
from storage_service import main as storage_main
from storage_service.application.config import StorageConfig
from storage_service.application.runtime_config import CurrentStoragePlan


def _plan() -> CurrentStoragePlan:
    return CurrentStoragePlan(
        service_id="storage-main",
        revision=8,
        config_hash="old-hash",
        bind_address="0.0.0.0:50090",
        farms=("farm-test",),
        kafka_servers=("kafka:9092",),
        kafka_topic="measurements",
        kafka_group="storage",
        tdengine_endpoint="tdengine:6041",
        settings={"writer_count": 1},
    )


@pytest.mark.parametrize(
    ("change", "requires_restart"),
    [
        ("unchanged", False),
        ("revision", False),
        ("hash", False),
        ("revision_and_hash", False),
        ("farm", True),
        ("kafka", True),
        ("settings", True),
        ("config", True),
        ("data_root", True),
    ],
)
def test_storage_reload_restart_decision(
    monkeypatch: pytest.MonkeyPatch,
    change: str,
    requires_restart: bool,
) -> None:
    """Revision metadata cannot force restart; operational changes must."""
    plan = _plan()
    candidate_plan = plan
    config = cast(StorageConfig, object())
    candidate_config = config
    data_root = Path("/tmp/storage")
    candidate_root = data_root
    if change in {"revision", "revision_and_hash"}:
        candidate_plan = replace(candidate_plan, revision=plan.revision + 1)
    if change in {"hash", "revision_and_hash"}:
        candidate_plan = replace(candidate_plan, config_hash="new-hash")
    if change == "farm":
        candidate_plan = replace(candidate_plan, farms=("farm-other",))
    if change == "kafka":
        candidate_plan = replace(candidate_plan, kafka_topic="other-topic")
    if change == "settings":
        candidate_plan = replace(candidate_plan, settings={"writer_count": 2})
    if change == "config":
        candidate_config = cast(StorageConfig, object())
    if change == "data_root":
        candidate_root = Path("/tmp/other-storage")

    monkeypatch.setattr(
        storage_main,
        "current_storage_config",
        lambda _: (candidate_config, candidate_plan, candidate_root),
    )
    source = cast(CurrentRuntimeConfig, object())
    assert (
        storage_main._reload_requires_restart(source, config, plan, data_root) is requires_restart
    )
