"""Operator-only Sink active-fence recovery; never runs during automatic startup."""

from __future__ import annotations

import argparse
from pathlib import Path

from sink_service.infrastructure.fence_recovery import recover_operator_active_fences


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Recover a Sink active owner only after external targets are fenced "
            "and native I/O settlement has been independently verified."
        )
    )
    parser.add_argument("--fence-dir", required=True, type=Path)
    parser.add_argument("--service-id", required=True)
    parser.add_argument("--role", choices=("realtime", "reliable"), required=True)
    parser.add_argument("--token", required=True)
    parser.add_argument("--config-hash", required=True)
    parser.add_argument("--ticket", required=True)
    parser.add_argument("--confirm-target-fenced", action="store_true")
    parser.add_argument("--confirm-no-inflight-io", action="store_true")
    args = parser.parse_args()
    archived = recover_operator_active_fences(
        args.fence_dir,
        service_id=args.service_id,
        role=args.role,
        expected_token=args.token,
        expected_config_hash=args.config_hash,
        ticket=args.ticket,
        confirm_target_fenced=args.confirm_target_fenced,
        confirm_no_inflight_io=args.confirm_no_inflight_io,
    )
    for path in archived:
        print(f"RECOVERED_ARCHIVE={path}")


if __name__ == "__main__":
    main()
