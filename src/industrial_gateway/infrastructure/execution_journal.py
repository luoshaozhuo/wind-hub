"""G2 下行写前持久化。原请求仅可查询原模型代次，不以超时推断未执行。"""

from __future__ import annotations

import sqlite3
from contextlib import closing
from pathlib import Path
from threading import Lock
from uuid import uuid4


class SQLiteExecutionJournal:
    def __init__(self, directory: Path, expected: str | None = None) -> None:
        self._path = directory / "execution.sqlite3"
        self._expected = expected
        self._writer = Lock()
        if expected is not None:
            if len(expected) != 32 or any(c not in "0123456789abcdef" for c in expected):
                raise ValueError("invalid gateway execution volume identity")
            with closing(self._open()) as db:
                db.execute(
                    "SELECT caller,gateway,request,digest,execution,generation "
                    "FROM execution LIMIT 0"
                )
            return
        with closing(sqlite3.connect(self._path, timeout=1)) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS execution (
                caller TEXT NOT NULL, gateway TEXT NOT NULL, request TEXT NOT NULL,
                digest TEXT NOT NULL, execution TEXT NOT NULL, generation TEXT NOT NULL,
                PRIMARY KEY (caller,gateway,request)) WITHOUT ROWID""")

    def _open(self) -> sqlite3.Connection:
        # 运行中卷丢失不能静默创建空库。
        db = sqlite3.connect(self._path.resolve().as_uri() + "?mode=rw", uri=True, timeout=1)
        if self._expected is not None:
            try:
                if db.execute("SELECT identity FROM volume_identity LIMIT 2").fetchall() != [
                    (self._expected,)
                ]:
                    raise ValueError("gateway execution volume mismatch")
            except Exception:
                db.close()
                raise
        return db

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
        # 仅串行化同卷短事务，避免多连接争抢 SQLite 写锁时反复退避。
        # 设备 RPC、协议 I/O 及模型提交均在锁外，数据库唯一键仍负责跨进程去重。
        with self._writer, closing(self._open()) as db, db:
            db.execute("PRAGMA synchronous=FULL")
            db.execute(
                "INSERT INTO execution VALUES(?,?,?,?,?,?)", (*key, digest, execution, generation)
            )


def provision(directory: Path) -> str:
    """只初始化独占新库。禁止对已存在的现场重签卷身份。"""
    path = directory / "execution.sqlite3"
    with path.open("xb"):
        pass
    SQLiteExecutionJournal(directory)
    identity = uuid4().hex
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("CREATE TABLE volume_identity(identity TEXT PRIMARY KEY NOT NULL)")
        db.execute("INSERT INTO volume_identity VALUES (?)", (identity,))
    return identity


if __name__ == "__main__":
    import os

    print(provision(Path(os.environ["WIND_HUB_GATEWAY_EXECUTION_DIR"])))
