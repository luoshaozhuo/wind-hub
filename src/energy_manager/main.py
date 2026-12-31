"""EnergyManager process entry point."""

from __future__ import annotations

import asyncio
import logging

import grpc

from core.infrastructure.process_gc import freeze_startup_objects
from core.infrastructure.record_runtime import producing
from energy_manager.bootstrap import serve

_LOG = logging.getLogger(__name__)


def main() -> int:
    """在运行记录启动后台线程前冻结进程启动基线。"""
    freeze_startup_objects()
    with producing("energy-manager"):
        return _run_service()


def _run_service() -> int:
    logging.basicConfig(level=logging.INFO)
    try:
        asyncio.run(serve())
    except (ValueError, OSError, RuntimeError, grpc.RpcError) as exc:
        _LOG.error("EnergyManager startup/operation failed: %s", exc)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
