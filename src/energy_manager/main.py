"""EnergyManager process entry point."""

from __future__ import annotations

import asyncio
import logging

import grpc

from core.infrastructure.process_gc import freeze_startup_objects
from core.infrastructure.record_runtime import producing
from energy_manager.bootstrap import serve

_LOG = logging.getLogger(__name__)


@producing("energy-manager")
def main() -> int:
    freeze_startup_objects()
    logging.basicConfig(level=logging.INFO)
    try:
        asyncio.run(serve())
    except (ValueError, OSError, RuntimeError, grpc.RpcError) as exc:
        _LOG.error("EnergyManager startup/operation failed: %s", exc)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
