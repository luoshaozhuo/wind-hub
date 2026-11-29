"""PFR safe-init rejects missing authorization before issuing any RPC."""

from __future__ import annotations

import pytest

from tests.third_party.dc_ems.t05_pfr_safe_init import disable_pfr_mode

pytestmark = pytest.mark.unit


def test_safe_init_without_mode_opt_in_rejects(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DCEMS_T05_MODE", raising=False)
    monkeypatch.delenv("DCEMS_T05_PFR_PROFACE_PILOT", raising=False)
    with pytest.raises(ValueError, match="opt-in"):
        disable_pfr_mode()


def test_safe_init_rejects_nonisolated_compose(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DCEMS_T05_MODE", "pfr")
    monkeypatch.setenv("DCEMS_T05_PFR_PROFACE_PILOT", "1")
    monkeypatch.setenv("DCEMS_ALLOW_LOCAL_SMOKE", "1")
    monkeypatch.setenv("DCEMS_T05_COMPOSE_PROJECT", "production")
    with pytest.raises(ValueError, match="unsafe"):
        disable_pfr_mode()
