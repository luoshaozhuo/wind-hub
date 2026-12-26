"""校验原生配置并按需创建独立副本，禁止覆盖现有文件。"""

import argparse
import hashlib
import json
import sqlite3
from contextlib import closing
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_SEED = _ROOT / "deploy/windhub_configuration.sqlite3"


def rehearse(source: Path, output: Path | None) -> dict[str, object]:
    if source.is_symlink() or not source.is_file():
        raise ValueError("需要常规配置文件")
    with (
        closing(sqlite3.connect(f"{source.resolve().as_uri()}?mode=ro", uri=True)) as db,
        closing(sqlite3.connect(":memory:")) as reference,
    ):
        reference.executescript(
            (_ROOT / "src/web_admin/src/native-config/configuration.sql").read_text()
        )
        sql = "SELECT name,sql FROM sqlite_schema WHERE name NOT GLOB 'sqlite_*' ORDER BY name"
        db.execute("BEGIN")
        if db.execute(sql).fetchall() != reference.execute(sql).fetchall() or db.execute(
            "SELECT version FROM meta_db_version"
        ).fetchall() != [("wind-hub",)]:
            raise ValueError("配置结构不匹配")
        if (
            db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]
            or db.execute("PRAGMA foreign_key_check").fetchone()
        ):
            raise ValueError("配置完整性检查失败")
        data = db.serialize()
    if output is not None:
        with output.open("xb") as f:
            f.write(data)
    return {"sha256": hashlib.sha256(data).hexdigest(), "size": len(data)}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=_SEED)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = rehearse(args.source, args.output)
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
