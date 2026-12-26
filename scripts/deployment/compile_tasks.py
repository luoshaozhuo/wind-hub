"""将 2.3 或 2.4 配置副本编译成独立的 2.5 任务库，不修改输入文件或覆盖已有输出。"""

from __future__ import annotations

import argparse
import os
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

from configuration_service.infrastructure.persistence.task_compiler import (
    compile_tasks as compile_tasks,
)


def compile_copy(source: Path, target: Path) -> None:
    """只读打开原库，在独立目录生成并校验目标库。"""
    if target.exists() or target.is_symlink():
        raise FileExistsError(target)
    with tempfile.TemporaryDirectory(dir=target.parent) as temp:
        output = Path(temp) / "config.db"
        with (
            closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as src,
            closing(sqlite3.connect(output)) as dst,
        ):
            src.backup(dst)
            compile_tasks(dst)
            if dst.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("配置库完整性检查失败")
        os.link(output, target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    args = parser.parse_args()
    compile_copy(args.source, args.target)
