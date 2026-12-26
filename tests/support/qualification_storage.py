"""正式门禁的独占宽表实例与归档隔离。显式提供的实例绝不由本工具重启或清理。"""

from __future__ import annotations

import os
import shutil
import socket
import subprocess
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

import pytest

from tests.support import qualification_preflight

PREFIX = "WIND_HUB_TEST_TDENGINE_"


PRIVATE_PREFIX = (
    "unshare",
    "--user",
    "--map-root-user",
    "--mount",
    "--pid",
    "--fork",
    "--mount-proc",
    "sh",
    "-c",
    'unshare --mount --propagation private -- "$@"; exit $?',
    "sh",
)


def private_command() -> list[str]:
    """先验证内核是否允许创建独立挂载空间。拒绝时仅限挂载夹具报告缺项。"""
    if not qualification_preflight.mount_issues() or not shutil.which("unshare"):
        return []
    # 普通用户可能无权读取宿主 PID 1 的命名空间。先建立自己的 proc，
    # 再让测试进程进入与本轮 PID 1 不同的私有挂载空间。
    flags = list(PRIVATE_PREFIX)
    try:
        if subprocess.run([*flags, "true"], capture_output=True, timeout=10).returncode == 0:
            return flags
    except (OSError, subprocess.TimeoutExpired):
        pass
    return []


def meta_directory(archive: Path) -> Path:
    explicit = os.environ.get("WIND_TEST_META_ROOT")
    if explicit:
        return Path(explicit).resolve(strict=True)
    for base in (Path("/tmp"), Path("/dev/shm")):
        if (
            base.is_dir()
            and os.access(base, os.W_OK)
            and base.stat().st_dev != archive.stat().st_dev
        ):
            return base
    return Path("/tmp")


@contextmanager
def wide_instance() -> Iterator[None]:
    """强杀测试必须重启原容器，禁止 --rm、共享标签或未经验证的远程端点。"""
    if any(os.environ.get(PREFIX + k) for k in ("ENDPOINT", "PASSWORD", "CONTAINER")):
        yield
        return
    from tests.support.qualification_stack import IMAGES, docker, ensure_engine

    ensure_engine()

    name = "windhub-wide-" + uuid4().hex
    # Docker 会在重启时重分配匿名端口，必须显式绑定本轮端口，保持强杀前后的连接身份。
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    cid = docker(
        "create",
        "--name",
        name,
        "--label",
        "windhub.d2.disposable=true",
        "--publish",
        f"127.0.0.1:{port}:6041",
        IMAGES["TDENGINE_IMAGE"],
    )
    try:
        docker("start", cid)
        endpoint = docker("port", cid, "6041/tcp")
        if endpoint != f"127.0.0.1:{port}":
            raise RuntimeError("unexpected wide port")
        driver = pytest.importorskip("taosws")
        deadline = time.monotonic() + 100
        while True:
            try:
                db = driver.connect(
                    host="127.0.0.1",
                    port=int(endpoint.split(":")[1]),
                    user="root",
                    password="taosdata",
                    read_timeout="3",
                )
                try:
                    version = list(db.query("SELECT SERVER_VERSION()"))[0][0]
                finally:
                    db.close()
                break
            except Exception:
                if time.monotonic() >= deadline:
                    raise
                time.sleep(1)
        if version != "3.3.6.13":
            raise ValueError("unexpected TDengine version")
        with pytest.MonkeyPatch.context() as env:
            for k, v in {
                "ENDPOINT": endpoint,
                "CONTAINER": cid,
                "PASSWORD": "taosdata",
                "WIDE_PROBE": "1",
                "WIDE_RESTART": "1",
                "WIDE_CAPACITY": "1",
            }.items():
                env.setenv(PREFIX + k, v)
            env.setenv("WIND_HUB_TDENGINE_USER", "root")
            yield
    finally:
        docker("rm", "-fv", cid)
