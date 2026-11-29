"""Read-only, fail-closed checks for the DCEMS-only main integration candidate.

The exact shared-file allowlist is deliberately narrower than src/**. Any
unapproved source/config/vendor change blocks scoped merge eligibility.
"""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path
from typing import Any

SCOPED_PREFIXES = (
    "tests/third_party/dc_ems/",
    "tests/third_party/dc-ems/",
    "docs/audit/dcems_",
    "docs/design/DCEMS_",
)

REVIEWED_SHARED_FILES = frozenset(
    {
        "src/cli/runtime.py",
        "src/core/infrastructure/protocol/modbus/driver.py",
        "src/core/infrastructure/protocol/modbus/session.py",
        "src/data_generator/application/model/turbine.py",
        "src/industrial_gateway/application/runtime.py",
        "src/industrial_gateway/infrastructure/adapters/inbound/grpc/data_server.py",
        "src/industrial_gateway/infrastructure/config/resolution.py",
        "src/industrial_gateway/infrastructure/config/schema.py",
        "src/sink_service/application/config.py",
        "src/sink_service/application/output_pool.py",
        "src/sink_service/application/realtime_delivery.py",
        "src/sink_service/infrastructure/realtime_runtime.py",
        "src/sink_service/infrastructure/adapters/outbound/gateway.py",
    }
)

# The Sink additions are limited to conversion handling, not a general Sink release.
REVIEWED_TEST_FILES = frozenset(
    {
        "tests/cli/test_service_start_result_state.py",
        "tests/core/protocol/modbus/test_functional.py",
        "tests/core/protocol/modbus/test_strict_server_fallback.py",
        "tests/industrial_gateway/component/test_grpc_gateways.py",
        "tests/industrial_gateway/unit/test_token_security_schema.py",
        "tests/src/unit/test_physical_models/conftest.py",
        "tests/src/unit/test_physical_models/test_point_table_contract.py",
        "tests/src/unit/test_physical_models/test_turbine.py",
        "tests/sink_service/unit/test_gateway_value_conversion.py",
        "tests/sink_service/unit/test_output_pool_cancel_races.py",
        "tests/sink_service/unit/test_realtime_delivery_stop_start.py",
    }
)


def evaluate_paths(paths: list[str]) -> dict[str, Any]:
    """Report each path; allowlists do not certify runtime compatibility."""
    unique = sorted(set(paths))
    scoped = [p for p in unique if p.startswith(SCOPED_PREFIXES)]
    shared = [p for p in unique if p in REVIEWED_SHARED_FILES]
    related_tests = [p for p in unique if p in REVIEWED_TEST_FILES]
    rejected = [p for p in unique if p not in scoped and p not in shared and p not in related_tests]
    return {
        "status": "FAIL" if rejected else "SCOPE_INTACT",
        "scoped_count": len(scoped),
        "shared_files": shared,
        "related_test_files": related_tests,
        "rejected_files": rejected,
        "total_count": len(unique),
        "runtime_validated": False,
        "main_merge_executed": False,
    }


def git_changed_paths(base: str, candidate: str) -> list[str]:
    result = subprocess.run(
        ["git", "diff", "--name-only", "-z", base, candidate],
        check=True,
        capture_output=True,
        timeout=30,
    )
    return [value.decode("utf-8") for value in result.stdout.split(b"\0") if value]


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify isolated DCEMS merge scope")
    parser.add_argument("--main", default="origin/main")
    parser.add_argument("--candidate", default="HEAD")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    assessment = evaluate_paths(git_changed_paths(args.main, args.candidate))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(assessment, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(assessment["status"], assessment["total_count"])
    if assessment["status"] != "SCOPE_INTACT":
        raise SystemExit(2)


if __name__ == "__main__":
    main()
