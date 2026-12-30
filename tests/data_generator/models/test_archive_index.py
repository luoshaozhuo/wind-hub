"""同代归档索引只能排除明确不存在的身份。"""

from pathlib import Path
from unittest.mock import Mock

import pytest

from data_generator.application import input_archive

pytestmark = [pytest.mark.module, pytest.mark.reliability, pytest.mark.asyncio]


async def test_archive_collision_still_checks_full_key(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(input_archive, "_bucket", lambda key: (0, 1))
    archive = input_archive.InputArchive()
    await archive.store(
        [("g1", "a", b"one", 1, "APPLIED", ""), ("g2", "a", b"two", 2, "EXPIRED", "")], tmp_path
    )
    assert await archive.lookup(("g1", "a")) == (b"one", 1, "APPLIED")
    assert await archive.lookup(("g2", "a")) == (b"two", 2, "EXPIRED")
    assert await archive.lookup(("g1", "b")) is None


async def test_new_identity_skips_disk_but_retry_reads_exact_result(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    archive = input_archive.InputArchive()
    monkeypatch.setattr(input_archive, "_bucket", lambda key: (0, 1 if key[1] == "old" else 2))
    await archive.store([("g1", "old", b"v", 11, "APPLIED", "")], tmp_path)
    read = Mock(wraps=archive._lookup)
    monkeypatch.setattr(archive, "_lookup", read)
    assert await archive.lookup(("g1", "new")) is None
    read.assert_not_called()
    assert await archive.lookup(("g1", "old")) == (b"v", 11, "APPLIED")
    read.assert_called_once_with(("g1", "old"))
