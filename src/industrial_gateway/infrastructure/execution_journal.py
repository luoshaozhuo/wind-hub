"""G2 下行写前持久化。原请求仅可查询原模型代次，不以超时推断未执行。"""

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path


class SQLiteExecutionJournal:
    def __init__(self, directory: Path) -> None:
        self._path = directory / "execution.sqlite3"
        with closing(sqlite3.connect(self._path, timeout=1)) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS execution (
                caller TEXT NOT NULL, gateway TEXT NOT NULL, request TEXT NOT NULL,
                digest TEXT NOT NULL, execution TEXT NOT NULL, generation TEXT NOT NULL,
                PRIMARY KEY (caller,gateway,request)) WITHOUT ROWID""")

    def _open(self) -> sqlite3.Connection:
        # 运行中卷丢失不能静默创建空库。
        return sqlite3.connect(self._path.resolve().as_uri() + "?mode=rw", uri=True, timeout=1)

    def lookup(self, key: tuple[str, str, str]) -> tuple[str, str, str] | None:
        with closing(self._open()) as db:
            row = db.execute(
                "SELECT digest,execution,generation FROM execution "
                "WHERE caller=? AND gateway=? AND request=?",
                key,
            ).fetchone()
            return (row[0], row[1], row[2]) if row else None

    def reserve(
        self, key: tuple[str, str, str], digest: str, execution: str, generation: str
    ) -> None:
        if not generation or not execution:
            raise ValueError("missing execution identity")
        with closing(self._open()) as db, db:
            db.execute("PRAGMA synchronous=FULL")
            db.execute(
                "INSERT INTO execution VALUES(?,?,?,?,?,?)", (*key, digest, execution, generation)
            )
