"""Kafka owner fencing must install broker-side deny rules fail closed."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

from deployment.infrastructure import kafka_owner_fence as fences

pytestmark = [pytest.mark.module, pytest.mark.functional, pytest.mark.safety]


def _files(tmp_path: Path) -> tuple[Path, Path]:
    binary = tmp_path / "kafka-acls.sh"
    binary.write_text("#!/bin/sh\\nexit 0\\n", encoding="utf-8")
    binary.chmod(0o700)
    admin = tmp_path / "admin.properties"
    admin.write_text("security.protocol=SASL_SSL\\n", encoding="utf-8")
    admin.chmod(0o600)
    return binary, admin


def test_old_kafka_principal_denied_on_each_topic(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    binary, admin = _files(tmp_path)
    commands: list[list[str]] = []

    def run(command: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        commands.append(command)
        if "--list" in command:
            return subprocess.CompletedProcess(
                command, 0,
                "principal=User:oldwriter, host=*, operation=WRITE, permissionType=DENY",
                "",
            )
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(fences.subprocess, "run", run)
    result = fences.deny_old_kafka_writer(
        kafka_acls=binary,
        admin_properties=admin,
        bootstrap="broker:9092",
        old_principal="oldwriter",
        topics=("windhub-history", "windhub-archive"),
    )
    assert len(commands) == 4
    assert result.acl_denials_observed == 2
    assert result.activation_authorized is False
    assert all("--deny-principal" in command for command in commands[::2])


@pytest.mark.parametrize(
    ("principal", "topics"),
    [
        ("ANONYMOUS", ("windhub-history",)),
        ("old;user", ("windhub-history",)),
        ("oldwriter", ()),
        ("oldwriter", ("windhub-history", "windhub-history")),
        ("oldwriter", ("invalid topic",)),
    ],
)
def test_unsafe_kafka_ownership_inputs_refused(
    tmp_path: Path, principal: str, topics: tuple[str, ...],
) -> None:
    binary, admin = _files(tmp_path)
    with pytest.raises(fences.KafkaFenceError):
        fences.deny_old_kafka_writer(
            kafka_acls=binary,
            admin_properties=admin,
            bootstrap="broker:9092",
            old_principal=principal,
            topics=topics,
        )


def test_kafka_admin_credentials_must_not_be_world_readable(tmp_path: Path) -> None:
    binary, admin = _files(tmp_path)
    admin.chmod(0o644)
    with pytest.raises(fences.KafkaFenceError, match="private"):
        fences.deny_old_kafka_writer(
            kafka_acls=binary,
            admin_properties=admin,
            bootstrap="broker:9092",
            old_principal="oldwriter",
            topics=("windhub-history",),
        )


def test_missing_broker_denial_is_not_a_successful_fence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    binary, admin = _files(tmp_path)

    def run(command: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(fences.subprocess, "run", run)
    with pytest.raises(fences.KafkaFenceError, match="did not report"):
        fences.deny_old_kafka_writer(
            kafka_acls=binary,
            admin_properties=admin,
            bootstrap="broker:9092",
            old_principal="oldwriter",
            topics=("windhub-history",),
        )
