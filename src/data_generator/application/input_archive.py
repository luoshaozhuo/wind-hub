"""同代已完成输入的临时索引，生命周期与 Generation 一致。"""

from __future__ import annotations

import asyncio
import sqlite3
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock

from data_generator.domain.model import GeneratorError

type Identity = tuple[str, str]
type Record = tuple[bytes, int, str]
type Entry = tuple[str, str, bytes, int, str, str]


class InputArchive:
    """只保存不可变终态。临时库无共享路径，不参与跨进程恢复。"""

    def __init__(self) -> None:
        self._db: sqlite3.Connection | None = None
        # 取消等待不会终止工作线程，后续访问仍须串行。
        self._guard = Lock()

    def _store(self, rows: list[Entry], directory: Path) -> None:
        with self._guard:
            if self._db is None:
                # 使用 DG 自身的数据目录，避免系统临时目录位于内存文件系统。
                directory.mkdir(parents=True, exist_ok=True)
                with NamedTemporaryFile(dir=directory, prefix=".dg-input-") as tmp:
                    db = sqlite3.connect(tmp.name, check_same_thread=False)
                    # Linux 关闭临时文件时解除目录项，仅当前连接持有文件。
                    # 回滚日志只覆盖一次有界批次，无需进程重启恢复。
                    db.execute("PRAGMA journal_mode=MEMORY")
                try:
                    db.execute("PRAGMA cache_size=-1024")
                    db.execute(
                        "CREATE TABLE inputs (caller TEXT, id TEXT, fingerprint BLOB, "
                        "step INTEGER, status TEXT, replaced TEXT, PRIMARY KEY(caller,id)) "
                        "WITHOUT ROWID"
                    )
                except sqlite3.Error:
                    db.close()
                    raise
                self._db = db
            with self._db:
                # 提交后若等待方被取消，热记录仍在，下次可安全重试同一批。
                self._db.executemany(
                    "INSERT INTO inputs VALUES (?,?,?,?,?,?) ON CONFLICT(caller,id) DO NOTHING",
                    rows,
                )

    async def store(self, rows: list[Entry], directory: Path) -> None:
        """整批提交成功后调用方才可释放内存记录。"""
        try:
            await asyncio.to_thread(self._store, rows, directory)
        except (OSError, sqlite3.Error) as exc:
            raise GeneratorError("input archive write failed") from exc

    def _lookup(self, key: Identity) -> Record | None:
        with self._guard:
            if self._db is None:
                return None
            row = self._db.execute(
                "SELECT fingerprint,step,status FROM inputs WHERE caller=? AND id=?", key
            ).fetchone()
            return None if row is None else (row[0], row[1], row[2])

    async def lookup(self, key: Identity) -> Record | None:
        """查询失败不得当作从未受理。"""
        if self._db is None:
            return None
        try:
            return await asyncio.to_thread(self._lookup, key)
        except (OSError, sqlite3.Error) as exc:
            raise GeneratorError("input archive lookup failed") from exc

    def __del__(self) -> None:
        if self._db is not None:
            self._db.close()
