"""FIND-S §4: operator recovery CLI verification on synthetic isolated markers.

All artifacts live in /tmp/fq-recovery-test (never a live Sink fence directory).
Covers: entrypoints, required attestations, identity mismatch, live-process
rejection, corrupt/symlink/cross-phase evidence, and the audited success path.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, "/home/luosh/wind-hub/src")
sys.path.insert(0, "/home/luosh/wind-hub")

from sink_service.infrastructure.runtime import SinkRuntime  # noqa: E402

DIR = Path("/tmp/fq-recovery-test")
TOKEN = "a" * 32
HASH = "b" * 64
BASE = dict(
    version=1,
    phase="active",
    token=TOKEN,
    config_hash=HASH,
    service_id="sink-main",
    role="reliable",
)


def write_marker(name: str, **over: object) -> Path:
    boot_id, namespace = SinkRuntime._host_identity()
    rec = {
        **BASE,
        "boot_id": boot_id,
        "pid_namespace": namespace,
        "owner_pid": 999998,
        "owner_start": "1",
        "worker_pid": 999999,
        "worker_start": "1",
    }
    rec.update(over)
    path = DIR / name
    path.write_text(json.dumps(rec))
    return path


def run(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "sink_service.infrastructure.fence_recovery", *args],
        capture_output=True,
        text=True,
        timeout=60,
        cwd="/home/luosh/wind-hub",
    )


def good_args() -> list[str]:
    return [
        "--fence-dir", str(DIR),
        "--service-id", "sink-main",
        "--role", "reliable",
        "--token", TOKEN,
        "--config-hash", HASH,
        "--ticket", "OPS-2026-1211-0001",
        "--confirm-target-fenced",
        "--confirm-no-inflight-io",
    ]


def main() -> None:
    import shutil

    shutil.rmtree(DIR, ignore_errors=True)
    DIR.mkdir(parents=True)

    # 1) entrypoints respond (module + wrapper script)
    r = run(["--help"])
    print("ENTRY_MODULE_HELP", r.returncode == 0)
    r2 = subprocess.run([sys.executable, "scripts/sink_fence_recover.py", "--help"],
                        capture_output=True, text=True, timeout=60, cwd="/home/luosh/wind-hub")
    print("ENTRY_SCRIPT_HELP", r2.returncode == 0)

    # 2) missing attestations / ticket -> reject
    write_marker("a1.owner")
    r = run([a for a in good_args() if a not in ("--confirm-target-fenced", "--confirm-no-inflight-io")])
    print("REJECT_NO_ATTEST", r.returncode != 0 and "attestations" in (r.stderr + r.stdout))
    r = run([a for a in good_args() if a != "--ticket"] + ["--ticket", "x"])
    print("REJECT_BAD_TICKET", r.returncode != 0)

    # 3) token mismatch -> reject
    r = run([a if a != TOKEN else "c" * 32 for a in good_args()])
    print("REJECT_TOKEN_MISMATCH", r.returncode != 0 and "cannot be safely reclaimed" in (r.stderr + r.stdout))

    # 4) live owner PID -> reject (use our own live pid/start)
    my_start = Path(f"/proc/{os.getpid()}/stat").read_text().rsplit(")", 1)[1].strip().split()[19]
    for p in DIR.glob("*.owner"):
        p.unlink()
    write_marker("a2.owner", owner_pid=os.getpid(), owner_start=my_start)
    r = run(good_args())
    print("REJECT_LIVE_PID", r.returncode != 0 and "cannot be safely reclaimed" in (r.stderr + r.stdout))

    # 5) symlink marker -> reject
    for p in DIR.glob("*.owner"):
        p.unlink()
    target = DIR / "real.json"
    target.write_text(json.dumps({**BASE}))
    (DIR / "a3.owner").symlink_to(target)
    r = run(good_args())
    print("REJECT_SYMLINK_MARKER", r.returncode != 0)

    # 6) corrupt JSON -> reject
    (DIR / "a3.owner").unlink()
    (DIR / "a4.owner").write_text("{corrupt")
    r = run(good_args())
    print("REJECT_CORRUPT", r.returncode != 0)

    # 7) cross-namespace evidence -> reject
    (DIR / "a4.owner").unlink()
    write_marker("a5.owner", pid_namespace="pid:[1]")
    r = run(good_args())
    print("REJECT_CROSS_NAMESPACE", r.returncode != 0)

    # 8) non-active phase -> reject (reserved is auto-path material)
    for p in DIR.glob("*.owner"):
        p.unlink()
    write_marker("a6.owner", phase="reserved")
    r = run(good_args())
    print("REJECT_NON_ACTIVE_PHASE", r.returncode != 0)

    # 9) SUCCESS: dead pids, exact identity -> archive + audit
    for p in DIR.glob("*.owner"):
        p.unlink()
    write_marker("a7.owner")
    write_marker("a8.owner", token=TOKEN)  # multi-fence (same token)
    r = run(good_args())
    print("SUCCESS_RC", r.returncode == 0, r.stdout.strip().replace("\n", " | "))
    archives = sorted(p.name for p in DIR.glob("*.recovered.*"))
    print("ARCHIVES", len(archives), archives)
    audit = (DIR / "operator-recovery.audit.jsonl").read_text().strip().splitlines()
    phases = [json.loads(line)["phase"] for line in audit]
    last = json.loads(audit[-1])
    print("AUDIT_PHASES", phases)
    print("AUDIT_TOKEN_HASHED", "token" not in last and "token_sha256" in last)
    print("AUDIT_TICKET", last.get("ticket"), "PATHS", last.get("paths"))

    # 10) wrapper script performs the same recovery on a fresh marker
    write_marker("a9.owner")
    r2 = subprocess.run(
        [sys.executable, "scripts/sink_fence_recover.py", *good_args()],
        capture_output=True, text=True, timeout=60, cwd="/home/luosh/wind-hub",
    )
    print("SCRIPT_SUCCESS", r2.returncode == 0 and "RECOVERED_ARCHIVE" in r2.stdout)
    print("RECOVERY_CHECK_DONE")


if __name__ == "__main__":
    main()
