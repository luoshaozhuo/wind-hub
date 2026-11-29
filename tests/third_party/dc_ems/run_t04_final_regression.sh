#!/usr/bin/env bash
# Re-run T04 end-to-end on the current source SHA with isolated resources.
# T03 device-level behaviour is covered by T04 D1-D6, but this is NOT the
# historical T03 runtime suite and must never be reported as T03_REGRESSION PASS.
set -euo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../../.." && pwd -P)"
cd "${ROOT}"
export PYTHONPATH="${ROOT}/src:${ROOT}${PYTHONPATH:+:${PYTHONPATH}}"

fail() { printf 'T04 final regression: %s\n' "$*" >&2; exit 1; }
[[ "${DCEMS_ALLOW_LOCAL_SMOKE:-0}" == "1" ]] || fail "local smoke consent missing"
[[ "${DCEMS_T04_LIVE:-0}" == "1" ]] || fail "set DCEMS_T04_LIVE=1"
[[ "${DCEMS_T04_ROOT:-}" == "${ROOT}/run/dcems-t04" ]] || \
    fail "T04 original runtime and tests require fixed isolated run/dcems-t04 root"
[[ ! -e "${DCEMS_T04_ROOT}" ]] || fail "existing T04 root: preserve and select clean worktree"
[[ "${1:-}" == --run ]] || fail "usage: $0 --run"
if command -v docker >/dev/null 2>&1; then
    [[ -z "$(docker ps -aq --filter label=com.docker.compose.project=dcems-t04)" ]] || \
        fail "dcems-t04 containers already exist; do not reuse or clean them blindly"
    # --down preserves volumes; a prior run's DB volume would silently reuse dirty state.
    if docker volume ls -q | grep -qx 'dcems-t04_database'; then
        fail "dcems-t04_database volume exists; remove only that project volume before --run"
    fi
fi
python - <<'PY'
import socket

# T04 live uses these fixed listeners; refuse to disturb another runtime.
ports = (52061, 52073, 52074, 15121, 15221, 15321, 18453)
for port in ports:
    with socket.socket() as connection:
        connection.settimeout(0.3)
        if connection.connect_ex(("127.0.0.1", port)) == 0:
            raise SystemExit(f"T04 dedicated port already in use: {port}")
PY

EVIDENCE="${DCEMS_T04_FINAL_EVIDENCE:-${ROOT}/run/dcems-t04-final-evidence}"
[[ "${EVIDENCE}" == "${ROOT}"/run/* ]] || fail "evidence must stay under run/"
[[ ! -e "${EVIDENCE}" ]] || fail "evidence directory exists"
mkdir -m 700 -p "${EVIDENCE}"

SCRIPT="${ROOT}/tests/third_party/dc_ems/run_t04_unified.sh"
started=0
cleanup() {
    local status=$?
    trap - EXIT
    if (( started )); then
        bash "${SCRIPT}" --down > "${EVIDENCE}/cleanup.log" 2>&1 || \
            printf 'CLEANUP_FAILED\n' > "${EVIDENCE}/cleanup.failed"
    fi
    printf 'T04 final regression exit=%s\n' "${status}" \
        > "${EVIDENCE}/exit-status.txt"
    exit "${status}"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

git rev-parse HEAD > "${EVIDENCE}/tested-sha.txt"
started=1  # --prepare may partially create resources; cleanup regardless.
bash "${SCRIPT}" --prepare > "${EVIDENCE}/prepare.log" 2>&1
bash "${SCRIPT}" --check > "${EVIDENCE}/check.log" 2>&1
DCEMS_T04_LIVE=1 bash "${SCRIPT}" --up > "${EVIDENCE}/up.log" 2>&1

# --up returns as soon as containers start; OEM Server still needs to create
# data.d_wtg*, write live rows, and the probe must accumulate polling frames.
python - <<'PY' > "${EVIDENCE}/ready.log" 2>&1
import ssl
import subprocess
import time
from pathlib import Path
from urllib.request import urlopen

def psql(sql: str) -> tuple[int, str]:
    finished = subprocess.run(
        [
            "docker", "exec", "dcems-t04-dc-ems-db-1",
            "psql", "-U", "postgres", "-d", "dcems_smoke",
            "-t", "-A", "-c", sql,
        ],
        capture_output=True, text=True, check=False, timeout=20,
    )
    return finished.returncode, finished.stdout.strip()

def http_ok() -> bool:
    try:
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        with urlopen("https://127.0.0.1:18453/dc-ems/", timeout=3, context=ctx) as response:
            return response.status == 200
    except Exception:
        return False

deadline = time.monotonic() + 300
last = ""
while time.monotonic() < deadline:
    rc_tables, tables = psql(
        "SELECT count(*) FROM information_schema.tables "
        "WHERE table_schema='data' AND table_name LIKE 'd_wtg%';"
    )
    # Empty result is not a row: require an actual measurement row with comOk.
    rc_rows, rows = psql(
        "SELECT count(*) FROM data.d_wtg01 WHERE ems_com_state IS NOT NULL;"
    ) if rc_tables == 0 and tables == "10" else (1, "")
    frames_path = Path("run/dcems-t04/state/modbus-frames.jsonl")
    frame_count = 0
    if frames_path.is_file():
        frame_count = sum(
            1 for _ in frames_path.open(encoding="utf-8", errors="replace")
        )
    web = http_ok()
    last = f"tables={tables!r} rows={rows!r} frames={frame_count} http={web}"
    if (
        rc_tables == 0 and tables == "10"
        and rc_rows == 0 and rows.isdigit() and int(rows) > 0
        and frame_count >= 500
        and web
    ):
        print(f"READY {last}")
        raise SystemExit(0)
    time.sleep(3)
print(f"NOT_READY {last}")
raise SystemExit(1)
PY

# pytest exit code alone does not reject skipped integration tests.
# Require all expected live tests to run, and record the exact test names.
pytest -v -ra --strict-markers \
    tests/third_party/dc_ems/test_t04_unified_live.py \
    > "${EVIDENCE}/t04-live.log" 2>&1
if grep -E -q '(^|[[:space:]])[0-9]+ skipped' "${EVIDENCE}/t04-live.log"; then
    fail "T04 has skipped tests; NOT_RUN is not PASS"
fi

# Live suite leaves residual delivery/gateway state (disconnect + control).
# Restart the stack before F1/F2/F3 so freeze/isolation asserts see a clean path.
# Volumes are intentionally reused here (same run root); allow only that reuse.
bash "${SCRIPT}" --down > "${EVIDENCE}/between-down.log" 2>&1 || true
DCEMS_T04_LIVE=1 DCEMS_WTG_ALLOW_REUSE=1 bash "${SCRIPT}" --up \
    > "${EVIDENCE}/between-up.log" 2>&1
python - <<'PY' > "${EVIDENCE}/between-ready.log" 2>&1
import ssl
import subprocess
import time
from pathlib import Path
from urllib.request import urlopen

def psql(sql: str) -> tuple[int, str]:
    finished = subprocess.run(
        [
            "docker", "exec", "dcems-t04-dc-ems-db-1",
            "psql", "-U", "postgres", "-d", "dcems_smoke",
            "-t", "-A", "-c", sql,
        ],
        capture_output=True, text=True, check=False, timeout=20,
    )
    return finished.returncode, finished.stdout.strip()

def http_ok() -> bool:
    try:
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        with urlopen("https://127.0.0.1:18453/dc-ems/", timeout=3, context=ctx) as response:
            return response.status == 200
    except Exception:
        return False

deadline = time.monotonic() + 300
last = ""
while time.monotonic() < deadline:
    rc_tables, tables = psql(
        "SELECT count(*) FROM information_schema.tables "
        "WHERE table_schema='data' AND table_name LIKE 'd_wtg%';"
    )
    rc_rows, rows = psql(
        "SELECT count(*) FROM data.d_wtg01 WHERE ems_com_state IS NOT NULL;"
    ) if rc_tables == 0 and tables == "10" else (1, "")
    frames_path = Path("run/dcems-t04/state/modbus-frames.jsonl")
    frame_count = 0
    if frames_path.is_file():
        frame_count = sum(
            1 for _ in frames_path.open(encoding="utf-8", errors="replace")
        )
    web = http_ok()
    last = f"tables={tables!r} rows={rows!r} frames={frame_count} http={web}"
    if (
        rc_tables == 0 and tables == "10"
        and rc_rows == 0 and rows.isdigit() and int(rows) > 0
        and frame_count >= 500
        and web
    ):
        print(f"READY {last}")
        raise SystemExit(0)
    time.sleep(3)
print(f"NOT_READY {last}")
raise SystemExit(1)
PY

pytest -v -ra --strict-markers \
    tests/third_party/dc_ems/test_t04_f1f2f3_live.py \
    > "${EVIDENCE}/t04-f1f2f3.log" 2>&1
if grep -E -q '(^|[[:space:]])[0-9]+ skipped' "${EVIDENCE}/t04-f1f2f3.log"; then
    fail "T04 F1/F2/F3 skipped; NOT_RUN is not PASS"
fi

printf 'T04_LIVE_CURRENT_SHA_PASS; T03_ORIGINAL_SUITE_NOT_RUN\n' \
    > "${EVIDENCE}/scope-status.txt"
