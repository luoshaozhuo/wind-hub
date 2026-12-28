"""统一 VS Code Coding Agent 的本地开发工具入口。

本脚本只依赖 Python 标准库，检查并使用 Agent 启动时激活的环境。
"""

from __future__ import annotations

import argparse
import importlib.util
import os
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def resolve_executable(kind: str) -> str:
    """返回当前 Python 解释器。"""
    if kind == "python":
        return sys.executable

    raise ValueError(f"unsupported executable kind: {kind}")


def check_environment() -> int:
    """检查 wind-hub 后端开发环境。"""
    python = resolve_executable("python")
    print(f"Repository: {REPO_ROOT}")
    print(f"Python executable: {python}")
    conda_prefix = os.environ.get("CONDA_PREFIX")
    if (
        os.environ.get("CONDA_DEFAULT_ENV") != "wind-hub"
        or not conda_prefix
        or Path(sys.prefix).resolve() != Path(conda_prefix).resolve()
        or Path(python).resolve().parent != Path(conda_prefix).resolve() / "bin"
    ):
        print("[FAIL] 当前 Python 未运行在已激活的 wind-hub Conda 环境中")
        print("RESULT: FAIL")
        return 2

    if sys.version_info[:2] != (3, 12):
        print(f"[FAIL] Python 3.12.x required: {sys.version}")
        return 2
    print(f"[PASS] Python 3.12.x: {sys.version.split()[0]}")

    passed = True
    # 轻量检查仅确认包存在，不重复启动 pytest/mypy/ruff 等工具进程。
    for module in ("pytest", "ruff", "mypy", "importlinter"):
        available = importlib.util.find_spec(module) is not None
        print(f"[{'PASS' if available else 'FAIL'}] {module}")
        passed = available and passed

    print(f"RESULT: {'PASS' if passed else 'FAIL'}")
    return 0 if passed else 2


def run_configured(kind: str, arguments: Sequence[str]) -> int:
    """使用当前环境中的可执行文件运行透传参数。"""
    executable = resolve_executable(kind)
    forwarded = list(arguments)
    if forwarded[:1] == ["--"]:
        forwarded = forwarded[1:]

    try:
        completed = subprocess.run(
            [executable, *forwarded],
            cwd=REPO_ROOT,
            check=False,
        )
    except OSError as exc:
        print(f"failed to execute {executable}: {exc}", file=sys.stderr)
        return 2
    return completed.returncode


def build_parser() -> argparse.ArgumentParser:
    """构建命令行参数解析器。"""
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("env", help="检查本地开发环境")
    subparsers.add_parser("test", help="定向快速回归，test --help 查看分组")

    resolve_parser = subparsers.add_parser("resolve", help="输出实际可执行文件路径")
    resolve_parser.add_argument("kind", choices=("python",))

    for kind in ("python",):
        run_parser = subparsers.add_parser(kind, help=f"使用当前环境的 {kind} 执行命令")
        run_parser.add_argument("arguments", nargs=argparse.REMAINDER)

    return parser


def main() -> int:
    """执行开发环境工具入口。"""
    if sys.argv[1:2] == ["test"]:
        return subprocess.call(
            [sys.executable, str(REPO_ROOT / "scripts/quick_tests.py"), *sys.argv[2:]],
            cwd=REPO_ROOT,
        )
    args = build_parser().parse_args()

    if args.command == "env":
        return check_environment()
    if sys.version_info[:2] != (3, 12):
        print("Python 3.12.x required", file=sys.stderr)
        return 2
    if args.command == "resolve":
        print(resolve_executable(args.kind))
        return 0
    if args.command == "python":
        return run_configured(args.command, args.arguments)

    raise AssertionError(f"unhandled command: {args.command}")


if __name__ == "__main__":
    raise SystemExit(main())
