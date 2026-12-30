"""文件系统故障不得堵塞模型服务的事件循环。"""

import json
import threading
from pathlib import Path

import pytest

from data_generator.application.settings import CurrentGeneratorSettings
from data_generator.domain.model import GeneratorError
from data_generator.infrastructure.adapters.outbound.recording import JsonlRecordWriter

pytestmark = [pytest.mark.module, pytest.mark.reliability, pytest.mark.asyncio]


async def test_recording_resolves_each_directory_off_loop(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = CurrentGeneratorSettings(
        {"recording": {"directory": "out"}}, {}, "rev", None, tmp_path / "config"
    )
    loop_thread = threading.get_ident()
    resolved: list[int] = []
    resolve = Path.resolve

    def observed(path: Path, strict: bool = False) -> Path:
        if path == tmp_path:
            resolved.append(threading.get_ident())
        return resolve(path, strict=strict)

    writer = JsonlRecordWriter()
    with monkeypatch.context() as patch:
        patch.setattr(Path, "resolve", observed)
        await writer.append(settings, "one", {"sequence": 1})
        settings.service["recording"]["directory"] = "../outside"
        with pytest.raises(GeneratorError, match="escapes"):
            await writer.append(settings, "one", {"sequence": 2})
    assert len(resolved) == 2
    assert loop_thread not in resolved
    assert json.loads((tmp_path / "out" / "one.jsonl").read_text(encoding="utf-8")) == {
        "sequence": 1
    }
