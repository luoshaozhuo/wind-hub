"""按受影响模块快速复现，保留每轮结果。仅用于开发回归。"""

import argparse
import json
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import monotonic
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / ".pytest_cache" / "wind-hub"
BASE = "19f1a25a5aa06db642bd6bcf7b038b959ca998b7"
CONTROL = "commander/execution/"
EM = "energy_manager/test_runtime_service.py::"
KAFKA = "sink_service/kafka/test_kafka_encoded_batch.py::"
REALTIME = (
    "sink_service/delivery/test_realtime_fault_matrix.py::"
    "test_ten_devices_refresh_during_each_real_batch"
)
STATION = "cross_module/test_station_industrial.py::"
FAST = {
    "commander": [
        CONTROL + "test_unknown_settlement.py",
        CONTROL + "test_queued_executor.py::test_fifo_order_within_one_device_and_parallel_devices",
        "contracts/test_rpc_extensions.py",
    ],
    "energy_manager": [
        "energy_manager/test_p0_regressions.py::test_io_isolation_and_missing_permission_reasons",
        EM + "test_only_proven_unsettled_devices_are_isolated",
    ],
    "data_generator": [
        "scripts/ci/test_joint_evidence.py::test_fifo_correlates_admission_execution_and_physical_order",
        STATION + "test_generation_deadline_before_install",
    ],
    "sink_service": ["sink_service/test_shutdown_reconciliation.py", REALTIME],
    "energy_evaluator": ["energy_evaluator/test_storage_scan.py"],
    "storage_service": [
        "storage_service/queries/test_wide_rpc_handler.py::test_exact_grouped_rpc_binds_auth_schema_quality_and_unsigned_value"
    ],
    "web_server": [
        "cross_module/test_web_command_state.py",
        "core/architecture/test_rpc_boundary.py::test_service_import_cycles",
    ],
}
SCENARIOS = {
    "protocol": [
        CONTROL + "test_protocol_process.py::test_late_wire_reply_after_timeout",
        CONTROL + "test_protocol_process.py::test_native_write_order_and_request_replay",
    ],
    "ten-device": [CONTROL + "test_dual_warmup.py", REALTIME],
    "sink-offline-exit": [
        KAFKA + "test_freeze_interrupts_read_only_final_probe",
        KAFKA + "test_freeze_during_final_probe_preserves_confirmed_prefix",
        KAFKA + "test_freeze_during_stripe_wait_keeps_original_lock",
    ],
    "station": [
        STATION + "test_station_direct_protocol_frame",
        STATION + "test_station_commander_protocol",
    ],
    "manual": [EM + "test_device_override_and_release_wait_for_feedback_across_restart"],
}
GROUPS = FAST | SCENARIOS
RELATED = {
    "commander": {
        "protocol",
        "station",
        "ten-device",
        "manual",
        "energy_manager",
        "web_server",
        "data_generator",
    },
    "energy_manager": {"manual", "ten-device", "commander"},
    "data_generator": {"station", "protocol"},
    "storage_service": {"energy_evaluator"},
    "sink_service": {"ten-device", "sink-offline-exit", "storage_service"},
    "energy_evaluator": {"storage_service"},
    "web_server": {"manual"},
}


def git(*args: str) -> str:
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def affected(paths: list[str]) -> set[str]:
    selected: set[str] = set()
    for path in paths:
        parts = path.split("/")
        if path.startswith("docs/audit/"):
            continue
        if len(parts) < 3 or parts[0] not in {"src", "tests"} or parts[1] not in FAST:
            return set(GROUPS)
        selected.add(parts[1])
        selected.update(RELATED[parts[1]])
    return selected


def run(group: str, folder: Path) -> bool:
    here = folder / group
    here.mkdir()
    start = monotonic()
    report = here / "result.xml"
    args = [
        sys.executable,
        "-m",
        "pytest",
        "-q",
        "--tb=short",
        "-rs",
        "--basetemp",
        str(here / "tmp"),
        "-o",
        f"cache_dir={here/'cache'}",
        f"--junitxml={report}",
        *["tests/" + item for item in GROUPS[group]],
    ]
    env = dict(os.environ, WIND_HUB_SINK_SEMANTICS_DIR=str(here / "semantics"))
    (here / "semantics").mkdir()
    with (here / "output.log").open("w") as log:
        try:
            rc = subprocess.run(
                args, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, env=env, check=False
            ).returncode
            cases = ElementTree.parse(report).findall(".//testcase") if report.exists() else []
            ok = rc == 0 and bool(cases) and all(case.find("skipped") is None for case in cases)
        except (OSError, ElementTree.ParseError) as exc:
            print(exc, file=log)
            ok = False
    print(group, "PASS" if ok else "FAIL/BLOCKED", f"{monotonic()-start:.2f}s", flush=True)
    return ok


def main() -> int:
    parser = argparse.ArgumentParser(
        description="定向回归。ten-device 和 sink-offline-exit 是局部反例，实机场景须独立验证。"
    )
    parser.add_argument("mode", choices=["impact", "fast", "scenario", "integration", "failed"])
    parser.add_argument("name", nargs="?", choices=list(GROUPS))
    parser.add_argument("--base")
    parser.add_argument("--affected", action="store_true")
    parser.add_argument("--list", action="store_true")
    parser.add_argument("--jobs", type=int, choices=range(1, 5), default=3)
    args = parser.parse_args()
    selected = set(GROUPS)
    if args.mode == "impact" or args.affected:
        base = args.base or BASE
        git("rev-parse", "--verify", base + "^{commit}")
        paths = (
            git("diff", "--name-only", base, "--").splitlines()
            + git("ls-files", "--others", "--exclude-standard").splitlines()
        )
        selected = affected(paths)
    if args.mode == "fast":
        selected.intersection_update(FAST)
    if args.mode in {"integration", "scenario"}:
        selected.intersection_update(SCENARIOS)
    if args.mode == "scenario" and not args.name:
        parser.error("指定场景名")
    if args.mode == "failed":
        last = CACHE / "last"
        if not last.exists():
            parser.error("没有可用的回归记录")
        selected.intersection_update(json.loads(last.read_text())["failed"])
    if args.name:
        selected.intersection_update([args.name])
    plan = {k: GROUPS[k] for k in sorted(selected)}
    if args.list or args.mode == "impact":
        print(json.dumps(plan, indent=2))
        return 0
    if not plan:
        parser.error("无匹配测试，未执行")
    CACHE.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(dir=CACHE))
    print(folder, flush=True)
    begin = monotonic()
    metadata = {"head": git("rev-parse", "HEAD"), "plan": plan, "folder": str(folder)}
    (folder / "plan.json").write_text(json.dumps(metadata, indent=2))
    # 共用协议端口的用例严格串行。
    parallel = sorted(selected - {"protocol", "station", "ten-device"})
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        results = dict(zip(parallel, pool.map(lambda key: run(key, folder), parallel), strict=True))
    for group in sorted(selected - set(parallel)):
        results[group] = run(group, folder)
    failed = [key for key, ok in results.items() if not ok]
    output = json.dumps(dict(metadata, failed=failed, elapsed=monotonic() - begin), indent=2)
    (folder / "summary.json").write_text(output)
    (folder / "last").write_text(output)
    (folder / "last").replace(CACHE / "last")
    return int(bool(failed))


if __name__ == "__main__":
    raise SystemExit(main())
