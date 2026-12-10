"""Internal INR/PVR action lifecycle, independent of protobuf and network I/O."""

from __future__ import annotations

import math
import uuid
from collections.abc import Mapping
from dataclasses import dataclass

from energy_manager.application.dto.control_input import ControlInput, Mode, Source
from energy_manager.application.services.mode_signals import ModeSignalBank
from energy_manager.application.use_cases.control_input import ControlInputManager
from energy_manager.domain.value_objects.device import Sample


@dataclass(frozen=True, slots=True)
class InternalModeOptions:
    mode: Mode
    input_validity_s: float
    target_max_age_s: float
    activation_threshold: float
    release_threshold: float
    internal_reference_voltage_v: float | None = None

    def __post_init__(self) -> None:
        if self.mode not in (Mode.INR, Mode.PVR):
            raise ValueError("unsupported internal control mode")
        if (
            not all(
                math.isfinite(value) and value > 0
                for value in (
                    self.input_validity_s,
                    self.target_max_age_s,
                    self.activation_threshold,
                )
            )
            or not math.isfinite(self.release_threshold)
            or not 0 <= self.release_threshold < self.activation_threshold
        ):
            raise ValueError("invalid internal control mode timing or hysteresis")
        if self.mode is Mode.PVR and (
            self.internal_reference_voltage_v is None
            or not math.isfinite(self.internal_reference_voltage_v)
            or self.internal_reference_voltage_v <= 0
        ):
            raise ValueError("PVR requires verified internal voltage reference")


class InternalTargetUseCase:
    """Issue exactly one event identity per active INR/PVR excursion."""

    def __init__(
        self,
        modes: tuple[InternalModeOptions, ...],
        inputs: ControlInputManager,
        signals: ModeSignalBank,
    ) -> None:
        self._modes = {item.mode: item for item in modes}
        if len(self._modes) != len(modes):
            raise ValueError("duplicate internal mode configuration")
        self._inputs = inputs
        self._signals = signals
        self._internal_events: dict[Mode, str] = {}
        self._timestamps: dict[Mode, float] = {}
        self._internal_q_baseline: float | None = None

    @property
    def q_baseline(self) -> float | None:
        return self._internal_q_baseline

    def update(self, measurements: Mapping[str, Sample], *, now: float) -> None:
        """Generate fast-action inputs only from fresh, mode-filtered farm samples."""
        for mode, options in self._modes.items():
            role = "f_meas" if mode is Mode.INR else "u_meas"
            source = measurements.get(role)
            if source is None or not source.valid_at(now):
                continue
            if source.source_timestamp <= self._timestamps.get(mode, -float("inf")):
                continue
            signals = self._signals.prepare(mode, measurements, now=now)
            values = signals.values_at(now)
            measured = values.get("df_dt_filt" if mode is Mode.INR else "u_filt")
            if measured is None:
                continue
            voltage_reference = options.internal_reference_voltage_v
            if mode is Mode.PVR and voltage_reference is None:
                raise ValueError("PVR voltage reference is not verified")
            voltage_target = float(voltage_reference) if voltage_reference is not None else 0.0
            delta = measured if mode is Mode.INR else voltage_target - measured
            magnitude = abs(delta)
            active_id = self._internal_events.get(mode)
            active = bool(active_id)
            if not active and magnitude >= options.activation_threshold:
                if mode is Mode.PVR:
                    q_sample = measurements.get("q_meas")
                    if (
                        q_sample is None
                        or not q_sample.valid_at(now)
                        or type(q_sample.value) not in (int, float)
                    ):
                        continue
                    self._internal_q_baseline = float(q_sample.value)
                active_id = uuid.uuid4().hex
                active = True
            elif active and magnitude <= options.release_threshold:
                active = False
            else:
                active = bool(active_id)
            expires = source.source_timestamp + min(
                options.input_validity_s, options.target_max_age_s
            )
            if expires <= now:
                continue
            self._inputs.accept(
                ControlInput(
                    mode=mode,
                    source=Source.INTERNAL,
                    target_kind="rocof" if mode is Mode.INR else "voltage",
                    value=measured if mode is Mode.INR else voltage_target,
                    timestamp=source.source_timestamp,
                    expires_at=expires,
                    event_id=active_id or "",
                    action_active=active,
                ),
                now=now,
            )
            self._timestamps[mode] = source.source_timestamp
            if active and active_id is not None:
                self._internal_events[mode] = active_id
            else:
                self._internal_events.pop(mode, None)
                if mode is Mode.PVR:
                    self._internal_q_baseline = None
