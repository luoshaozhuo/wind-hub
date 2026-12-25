"""本地构建及厂商发行件分离验证。"""

import hashlib
from pathlib import Path

import pytest

from scripts.deployment.stage_dcems import stage

pytestmark = [pytest.mark.unit, pytest.mark.functional]


def test_local_release_keeps_original_and_rejects_corruption(tmp_path: Path) -> None:
    root = tmp_path / "source"
    files = [
        "deploy.sh",
        "lib.sh",
        "VERSION",
        "app/server/dc-ems.jar",
        "images/dc-ems-server.tar",
        "images/timescaledb.tar",
    ]
    for name in files:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(name.encode())
    original = "".join(f"{hashlib.sha256(n.encode()).hexdigest()}  ./{n}\n" for n in files)
    (root / "MANIFEST.sha256").write_text(original)
    stage(root, tmp_path / "vendor", local=False)
    (root / files[-1]).write_bytes(b"new image")
    with pytest.raises(ValueError, match="摘要"):
        stage(root, tmp_path / "bad", local=False)
    manifest = root / "images/LOCAL.sha256"
    manifest.write_text(
        "".join(
            f"{hashlib.sha256((root/n).read_bytes()).hexdigest()}  {Path(n).name}\n"
            for n in files[-2:]
        )
    )
    stage(root, tmp_path / "local", local=True)
    assert (root / "MANIFEST.sha256").read_text() == original
    assert (tmp_path / "local" / files[-1]).read_bytes() == b"new image"
    (root / "deploy.sh").write_bytes(b"tampered")
    with pytest.raises(ValueError, match="摘要"):
        stage(root, tmp_path / "bad", local=True)
    assert not (tmp_path / "bad").exists()
