"""按构建来源在新目录组装 DCEMS 发行件，原件与随附清单保持不变。"""

from __future__ import annotations

import argparse
import hashlib
import re
import shutil
import tempfile
from pathlib import Path

_IMAGES = {"images/dc-ems-server.tar", "images/timescaledb.tar"}


def _manifest(path: Path) -> dict[str, str]:
    """只接受普通相对文件名，拒绝重复项、路径穿越和模糊摘要。"""
    result: dict[str, str] = {}
    if path.is_symlink():
        raise ValueError("清单不能是符号链接")
    for line in path.read_text(encoding="utf-8").splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  (?:\./)?(.+)", line)
        if not match:
            raise ValueError("无效的 SHA256 清单行")
        digest, name = match.groups()
        part = Path(name)
        if (
            not part.parts
            or part.is_absolute()
            or ".." in part.parts
            or str(part) != name
            or name in result
            or "\\" in name
            or name == "MANIFEST.sha256"
        ):
            raise ValueError(f"清单路径无效或重复 {name}")
        result[name] = digest
    return result


def stage(source: Path, target: Path, *, local: bool) -> None:
    """复制并校验全部文件，再原子发布到不存在的同盘目录。"""
    if target.exists() or target.is_symlink():
        raise FileExistsError(target)
    source = source.resolve(strict=True)
    entries = _manifest(source / "MANIFEST.sha256")
    if (
        not (_IMAGES | {"deploy.sh", "lib.sh", "VERSION", "app/server/dc-ems.jar"})
        <= entries.keys()
    ):
        raise ValueError("发行清单缺少必需文件")
    if local:
        if (source / "images").is_symlink():
            raise ValueError("本地镜像目录必须为普通目录")
        images = {"images/" + k: v for k, v in _manifest(source / "images/LOCAL.sha256").items()}
        if images.keys() != _IMAGES:
            raise ValueError("本地清单必须且只能包含两个构建镜像")
        entries.update(images)
    with tempfile.TemporaryDirectory(dir=target.parent) as folder:
        work = Path(folder) / "release"
        work.mkdir()
        for name, digest in entries.items():
            original = source / name
            if original.resolve(strict=True) != original or not original.is_file():
                raise ValueError(f"非法文件 {name}")
            copy = work / name
            copy.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(original, copy)
            with copy.open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
                    raise ValueError(f"摘要不匹配 {name}")
        (work / "MANIFEST.sha256").write_text(
            "".join(f"{v}  ./{k}\n" for k, v in entries.items()), encoding="utf-8"
        )
        (work / "BUILD_SOURCE").write_text("local\n" if local else "vendor\n", encoding="ascii")
        if target.exists() or target.is_symlink():
            raise FileExistsError(target)
        work.rename(target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", type=Path)
    parser.add_argument("--local", action="store_true", help="显式选择 build.sh 产物")
    args = parser.parse_args()
    stage(Path(__file__).resolve().parents[2] / "third_party/dc-ems", args.target, local=args.local)
