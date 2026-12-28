"""场站控制动作交叠及退出回归。"""

from itertools import product

import pytest

from energy_manager.application.dto.control_input import (
    ControlInput,
    Mode,
    ModeAuthorization,
    SelectedInput,
    Source,
)
from energy_manager.application.services.control_cycle import CalculationConfig, ControlCalculator
from energy_manager.application.use_cases.control_input import ControlInputManager
from energy_manager.domain.services.control_law import ControllerParameters, Law
from energy_manager.domain.services.pfr_target_constraints import PfrRateLimits


def _target(mode: Mode, n: int, event: str = "a") -> ControlInput:
    kind = {Mode.AGC: "absolute", Mode.AVC: "reactive", Mode.PVR: "reactive"}.get(mode, "increment")
    return ControlInput(mode, Source.GRPC, kind, 10 if mode is Mode.PFR else 5, n, 30, event, True)


@pytest.mark.parametrize("flags", list(product((False, True), repeat=5)))
def test_arbitration(flags: tuple[bool, ...]) -> None:
    active = dict(zip(Mode, flags, strict=True))
    inputs = ControlInputManager(
        tuple(ModeAuthorization(m, True, Source.GRPC, 30, 30) for m in Mode),
        service_allowed=True,
        startup_service_enabled=True,
        startup_modes=active,
    )
    for mode in Mode:
        inputs.accept(_target(mode, 1), now=1)
    for ch, modes in [("p", (Mode.INR, Mode.PFR, Mode.AGC)), ("q", (Mode.PVR, Mode.AVC))]:
        selected = inputs.selected(ch, now=2)
        assert (selected.mode if selected else None) == next((m for m in modes if active[m]), None)
        assert inputs.selected(ch, now=30) is None


@pytest.mark.parametrize(
    ("exit_kind", "expected"),
    [
        ("same", 110),
        ("idle", 125),
        ("agc", 125),
        ("different", 125),
        ("limited", 103),
        ("other_channel", 110),
    ],
)
def test_pfr_reentry(exit_kind: str, expected: int) -> None:
    limits = PfrRateLimits(3, 3, 10, 10, 0.1) if exit_kind == "limited" else None
    calc = ControlCalculator(
        tuple(
            CalculationConfig(
                m,
                Law.DIRECT,
                ControllerParameters(1.0),
                pfr_rate_limits=limits if m is Mode.PFR else None,
            )
            for m in (Mode.AGC, Mode.PFR, Mode.INR)
        )
    )

    def step(m: Mode, n: int, p: float, event: str = "a") -> float:
        return calc.compute(
            SelectedInput("p", m, _target(m, n, event)),
            measured={"p_filt": p},
            sampled_at_s=n + 0.25,
        ).reference

    assert step(Mode.PFR, 1, 100) == (103 if limits else 110)
    assert step(Mode.INR, 2, 110) == 115
    if exit_kind == "idle":
        calc.deactivate("p")
    if exit_kind == "other_channel":
        calc.deactivate("q")
    if exit_kind == "agc":
        step(Mode.AGC, 3, 115)
    assert step(Mode.PFR, 4, 115, "b" if exit_kind == "different" else "a") == expected


def test_agc_change_during_inertia() -> None:
    calc = ControlCalculator(
        tuple(
            CalculationConfig(m, Law.DIRECT, ControllerParameters(1.0))
            for m in (Mode.PFR, Mode.INR)
        )
    )
    for n, (mode, p, agc, expected) in enumerate(
        ((Mode.PFR, 100, 80, 110), (Mode.INR, 110, 82, 115), (Mode.PFR, 115, 84, 114)), 1
    ):
        result = calc.compute(
            SelectedInput("p", mode, _target(mode, n)),
            measured={"p_filt": p},
            sampled_at_s=n,
            agc=ControlInput(Mode.AGC, Source.GRPC, "absolute", agc, n, 30),
        )
        assert result.reference == expected


@pytest.mark.parametrize(("withdraw", "expected"), [(False, 110), (True, 125)])
def test_engine_observes_withdrawal_between_inertia_slots(withdraw: bool, expected: int) -> None:
    from energy_manager.application.services.control_cycle import ActiveConfig
    from energy_manager.application.services.control_engine import ControlEngine, EngineSettings
    from energy_manager.application.services.runtime_slots import TaskSchedule
    from energy_manager.domain.entities.device import DeviceDefinition
    from energy_manager.domain.value_objects.device import (
        CapabilityKind,
        CapabilityPolicy,
        DeviceCapability,
        DispatchPolicy,
        Interval,
    )

    modes = (Mode.PFR, Mode.INR)
    inputs = ControlInputManager(
        tuple(ModeAuthorization(m, True, Source.GRPC, 30, 30) for m in modes),
        service_allowed=True,
        startup_service_enabled=True,
        startup_modes=dict.fromkeys(modes, True),
    )
    definition = DeviceDefinition(
        device_id="w",
        device_type="TURBINE",
        model_id="m",
        capability=DeviceCapability(
            kind=CapabilityKind.GUARANTEED_RECTANGLE,
            p_physical=Interval(0, 200),
            q_physical=Interval(-50, 50),
        ),
        capability_policy=CapabilityPolicy.GUARANTEED_RECTANGLE,
        dispatch_p=DispatchPolicy.PARTICIPATE,
        dispatch_q=DispatchPolicy.READ_ONLY,
        p_lo=0,
        p_hi=200,
        q_lo=-50,
        q_hi=50,
    )
    periods = {m.value: 1.0 for m in modes}
    engine = ControlEngine(
        settings=EngineSettings(
            ActiveConfig("a" * 64, 0),
            TaskSchedule(1, 1, 1, 1, 1, 1, 1, periods, periods),
            (definition,),
            {},
            {},
        ),
        inputs=inputs,
        calculator=ControlCalculator(
            tuple(CalculationConfig(m, Law.DIRECT, ControllerParameters(1.0)) for m in modes)
        ),
        monotonic_anchor=0,
    )
    engine.tick_state(now_monotonic=1, now_utc=1)
    for n, p, ref in [(1, 100, 110), (2, 110, 115), (3, 115, expected)]:
        if n < 3:
            inputs.accept(_target(modes[n - 1], n), now=n)
        else:
            inputs.set_mode_enabled(Mode.PFR, True)
            inputs.set_mode_enabled(Mode.INR, False)
        calc = engine.tick_target(
            "p", now_monotonic=n, now_utc=n, sampled_at_s=n, measured={"p_filt": p}
        )
        assert calc is not None and calc.controller.reference == ref
        if n == 2:
            inputs.set_mode_enabled(Mode.PFR, not withdraw)
            assert (
                engine.tick_target(
                    "p", now_monotonic=2.1, now_utc=2.1, sampled_at_s=2.1, measured={"p_filt": 115}
                )
                is None
            )


@pytest.mark.parametrize(
    "fault",
    ["batch", "device", "timestamp", "permission", "missing", "quality", "expired", "event"],
)
def test_industrial_revocation(fault: str) -> None:
    from dataclasses import replace

    from energy_manager.application.dto.control_input import InputError
    from energy_manager.application.use_cases.control_targets import (
        ControlTargetsUseCase,
        TargetRoute,
    )
    from energy_manager.domain.value_objects.device import Sample

    modes = (Mode.PFR, Mode.AVC)
    inputs = ControlInputManager(
        tuple(ModeAuthorization(m, True, Source.REDIS, 10, 10) for m in modes),
        service_allowed=True,
        startup_service_enabled=True,
        startup_modes=dict.fromkeys(modes, True),
    )
    routes = (
        TargetRoute(Mode.PFR, Source.REDIS, "absolute", "p_pfr", 10, True),
        TargetRoute(Mode.AVC, Source.REDIS, "reactive", "q_avc", 10, True),
    )
    targets = ControlTargetsUseCase(inputs, routes, frozenset())

    def group(t: int, event: int, active: bool) -> dict[tuple[str, str], Sample]:
        values = {
            "p_pfr": 100,
            "pfr_event_id": event,
            "pfr_active": active,
            "pfr_permit": True,
            "q_avc": 1,
            "avc_permit": True,
        }
        return {
            ("", k): Sample(v, t, "GOOD", 10, batch_id=str(t), source_device="grid")
            for k, v in values.items()
        }

    targets.accept_redis(group(1, 1, True), now=1)
    assert inputs.selected("p", now=1) is None
    targets.accept_redis(group(2, 1, False), now=2)
    for _ in range(2):
        targets.accept_redis(group(3, 2, True), now=3)
        assert inputs.selected("p", now=3) and inputs.selected("q", now=3)
    broken = group(4, 2, True)
    del broken["", "q_avc"]
    key = ("", "pfr_permit")
    item = broken[key]
    if fault == "missing":
        del broken[key]
    elif fault == "batch":
        broken[key] = replace(item, batch_id="other")
    elif fault == "device":
        broken[key] = replace(item, source_device="other")
    elif fault == "timestamp":
        broken[key] = replace(item, source_timestamp=3)
    elif fault == "permission":
        broken[key] = replace(item, value=False)
    elif fault == "quality":
        broken[key] = replace(item, quality="BAD")
    elif fault == "event":
        broken["", "pfr_event_id"] = replace(item, value=True)
    if fault == "event":
        with pytest.raises(InputError):
            targets.accept_redis(broken, now=4)
    else:
        targets.accept_redis(broken, now=15 if fault == "expired" else 4)
    assert inputs.selected("p", now=15 if fault == "expired" else 4) is None
    assert inputs.selected("q", now=15 if fault == "expired" else 4) is None
    targets.accept_redis(group(16, 2, True), now=16)
    assert inputs.selected("p", now=16) is None
    targets.accept_redis(group(17, 2, False), now=17)
    targets.accept_redis(group(18, 3, True), now=18)
    assert inputs.selected("p", now=18)


def test_explicit_exit_required_and_no_old_target_after_resume() -> None:
    modes = (Mode.AGC, Mode.PFR, Mode.AVC)
    inputs = ControlInputManager(
        tuple(ModeAuthorization(m, True, Source.GRPC, 10, 10) for m in modes),
        service_allowed=True,
        startup_service_enabled=True,
        startup_modes={m: True for m in modes},
    )
    for axis in ("p", "q"):
        inputs.set_device_enabled("wt", axis, True)

    def manual(mode: Mode) -> None:
        inputs.require_manual(mode, "wt", 100, 108, 101)

    with pytest.raises(PermissionError):
        manual(Mode.AGC)
    inputs.set_mode_enabled(Mode.AGC, False)
    with pytest.raises(PermissionError):
        manual(Mode.AGC)
    inputs.set_mode_enabled(Mode.PFR, False)
    manual(Mode.AGC)
    with pytest.raises(PermissionError):
        manual(Mode.AVC)
    inputs.accept(ControlInput(Mode.AGC, Source.GRPC, "absolute", 100.0, 100, 108), now=101)
    inputs.set_mode_enabled(Mode.AGC, True)
    assert inputs.selected("p", now=102) is None
    with pytest.raises(PermissionError):
        manual(Mode.AGC)
    inputs.set_mode_enabled(Mode.AGC, False)
    inputs.replace_authorizations(
        tuple(ModeAuthorization(m, True, Source.GRPC, 10, 10) for m in modes), service_allowed=True
    )
    with pytest.raises(PermissionError):
        manual(Mode.AGC)
