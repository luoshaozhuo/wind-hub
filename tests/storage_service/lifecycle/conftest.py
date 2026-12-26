"""lifecycle 测试共享夹具：独立身份归档卷与受限复制工具。"""

from __future__ import annotations

import os
import shutil
import subprocess
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest


def copy_restricted(source: Path, destination: Path) -> None:
    """跨设备安全复制受限工件（0o600 排他创建 + fsync）。"""
    fd = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as output, source.open("rb") as stream:
        shutil.copyfileobj(stream, output)
        output.flush()
        os.fsync(output.fileno())


@pytest.fixture
def volume() -> Iterator[dict[str, Any]]:
    """独立身份归档卷：ext4 卷 bind-mount 到 tmpfs 元数据目录（st_dev 严格不同）。

    需要可挂载命名空间（`unshare -rm` 下执行）；无法挂载时按 NOT_RUN 跳过，
    不以同一文件系统冒充独立卷。
    """
    from tests.support.qualification_preflight import mount_issues
    from tests.support.qualification_storage import meta_directory

    if issues := mount_issues():
        pytest.skip("NOT_RUN: " + ", ".join(issues))
    archive_base = Path(os.getenv("WIND_TEST_ARCHIVE_ROOT", str(Path.home() / "wind-hub-testdata")))
    archive_base.mkdir(parents=True, exist_ok=True, mode=0o700)
    meta_base = meta_directory(archive_base)
    if meta_base.stat().st_dev == archive_base.stat().st_dev:
        pytest.skip("NOT_RUN: archive volume is not a separate filesystem")
    meta_root = meta_base / f"sb-final-meta-{uuid4().hex}"
    meta_root.mkdir(mode=0o700)
    volume_root = archive_base / f"archive-{uuid4().hex}" / "primary"
    volume_root.mkdir(parents=True, mode=0o700)
    mountpoint = meta_root / "identity_archive"
    mountpoint.mkdir(mode=0o700)
    mount = subprocess.run(
        ["mount", "--bind", str(volume_root), str(mountpoint)],
        capture_output=True,
        text=True,
        timeout=30,
    )
    if mount.returncode != 0:
        shutil.rmtree(meta_root, ignore_errors=True)
        shutil.rmtree(volume_root.parent)
        pytest.skip(
            "NOT_RUN: cannot mount a separate archive filesystem "
            f"(mount --bind failed: {mount.stderr.strip()})"
        )
    if os.stat(mountpoint).st_dev == os.stat(meta_root).st_dev:
        subprocess.run(["umount", str(mountpoint)], capture_output=True, timeout=30, check=True)
        shutil.rmtree(meta_root)
        shutil.rmtree(volume_root.parent)
        pytest.skip("NOT_RUN: archive volume is not a separate filesystem")
    mounts: list[Path] = [mountpoint]

    def provision(meta_dir: Path) -> None:
        """给另一个元数据目录供给独立归档卷（同扩展设备挂载点）。"""
        if meta_dir.stat().st_dev == volume_root.stat().st_dev:
            pytest.fail(
                "metadata and archive share a device; use --basetemp on the metadata device"
            )
        source = volume_root.parent / f"vol-{uuid4().hex[:8]}"
        source.mkdir(parents=True, mode=0o700)
        target = meta_dir / "identity_archive"
        target.mkdir(mode=0o700)
        result = subprocess.run(
            ["mount", "--bind", str(source), str(target)],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if result.returncode != 0:
            raise RuntimeError(f"cannot provision archive volume: {result.stderr}")
        mounts.append(target)
        if target.stat().st_dev != source.stat().st_dev:
            pytest.fail("archive mount does not match its provisioned device")

    try:
        yield {
            "meta_root": meta_root,
            "volume_root": volume_root,
            "mountpoint": mountpoint,
            "provision": provision,
        }
    finally:
        for target in reversed(mounts):
            subprocess.run(["umount", str(target)], capture_output=True, timeout=30, check=True)
        shutil.rmtree(meta_root, ignore_errors=True)
        shutil.rmtree(volume_root.parent)
