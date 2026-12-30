"""Bounded JSONL truth recording with directory traversal protection."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

from data_generator.application.settings import CurrentGeneratorSettings
from data_generator.domain.model import GeneratorError


class JsonlRecordWriter:
    @staticmethod
    def _append(root: Path, folder: str, generation_id: str, payload: dict[str, object]) -> None:
        # resolve 会访问文件系统，与本批写入一起在线程内执行，逐批校验目录。
        base = root.parent.resolve()
        directory = (base / folder).resolve()
        if not directory.is_relative_to(base):
            raise GeneratorError("recording directory escapes project root")
        destination = directory / f"{generation_id}.jsonl"
        directory.mkdir(parents=True, exist_ok=True)
        with destination.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(payload, ensure_ascii=False, allow_nan=False) + "\n")

    async def append(
        self, settings: CurrentGeneratorSettings, generation_id: str, payload: dict[str, object]
    ) -> None:
        options = settings.service.get("recording", {})
        await asyncio.to_thread(
            self._append, settings.root, options["directory"], generation_id, payload
        )
