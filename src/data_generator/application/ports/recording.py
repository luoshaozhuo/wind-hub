"""Append-only truth recording output port."""

from __future__ import annotations

from typing import Protocol

from data_generator.application.current_settings import CurrentGeneratorSettings


class RecordingPort(Protocol):
    async def append(
        self, settings: CurrentGeneratorSettings, generation_id: str, payload: dict[str, object]
    ) -> None: ...
