"""验证 Commander 观测线程的顺序、排空及缺证拒绝。"""

import gzip
import json
from pathlib import Path
from threading import Event, get_ident
from typing import Any

import pytest

from tests.support import observe_runtime as probe
from tests.support.qualification_stack import preserve


@pytest.mark.parametrize("overflow", [False, True])
def test_blocked_recording(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, overflow: bool) -> None:
    entered, release = Event(), Event()
    caller = get_ident()
    append = probe.append

    def stalled(name: str, event: dict[str, Any]) -> None:
        assert get_ident() != caller
        entered.set()
        assert release.wait(3)
        append(name, event)

    monkeypatch.setattr(probe, "ROOT", tmp_path)
    monkeypatch.setattr(probe, "append", stalled)
    recorder = probe.CommandRecorder(capacity=1)
    archive = tmp_path / "archive"
    try:
        recorder.submit({"seq": 1})
        assert entered.wait(3)
        recorder.submit({"seq": 2})
        if overflow:
            recorder.submit({"seq": 3})
    finally:
        release.set()
    if overflow:
        with pytest.raises(RuntimeError, match="incomplete"):
            recorder.close()
        with pytest.raises(RuntimeError, match="incomplete"):
            preserve(tmp_path, archive)
        assert not (archive / "digests.json").exists()
    else:
        recorder.close()
        preserve(tmp_path, archive)
        assert (archive / "digests.json").is_file()
    with gzip.open(archive / "commands.jsonl.gz", "rt") as stream:
        assert [json.loads(line)["seq"] for line in stream] == [1, 2]


def test_recorder_failure_survives_restart(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(name: str, event: dict[str, Any]) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(probe, "ROOT", tmp_path)
    with monkeypatch.context() as faults:
        faults.setattr(probe, "append", fail)
        recorder = probe.CommandRecorder()
        recorder.submit({"seq": 1})
        with pytest.raises(RuntimeError, match="incomplete") as error:
            recorder.close()
        assert isinstance(error.value.__cause__, OSError)
    other = probe.CommandRecorder()
    other.submit({"seq": 2})
    other.close()
    with pytest.raises(RuntimeError, match="incomplete"):
        preserve(tmp_path, tmp_path / "archive")
    assert not (tmp_path / "archive" / "digests.json").exists()


def test_interrupted_generator_is_preserved(tmp_path: Path) -> None:
    archived = tmp_path / "archive"
    marker = tmp_path / "generator-old.pending"
    marker.touch()
    (tmp_path / "old-model.jsonl").write_bytes(b'{"sequence":4}\n{"seq')
    with pytest.raises(RuntimeError, match="generator-old"):
        preserve(tmp_path, archived)
    assert (archived / marker.name).is_file() and marker.exists()
    assert not (archived / "digests.json").exists()
    assert "old-model.jsonl.gz" in json.loads((archived / "partial-digests.json").read_text())
