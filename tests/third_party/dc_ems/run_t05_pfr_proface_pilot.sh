#!/usr/bin/env bash
# Isolated OEM Proface PFR industrial-input experiment; PFR remains disabled.
set -euo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../../.." && pwd -P)"
cd "${ROOT}"
export PYTHONPATH="${ROOT}/src:${ROOT}${PYTHONPATH:+:${PYTHONPATH}}"

fail() { printf 'T05 PFR Proface: %s\n' "$*" >&2; exit 1; }
[[ "${DCEMS_T05_PFR_PROFACE_PILOT:-0}" == 1 ]] || \
    fail "set explicit DCEMS_T05_PFR_PROFACE_PILOT=1"
[[ "${DCEMS_T05_MODE:-}" == agc || "${DCEMS_T05_MODE:-}" == pfr ]] || \
    fail "pilot mode must be agc (input proof) or pfr (metadata install)"
[[ "${DCEMS_ALLOW_LOCAL_SMOKE:-0}" == 1 ]] || \
    fail "local smoke opt-in required"
BASE="${DCEMS_T05_ROOT:-}"
PROJECT="${DCEMS_T05_COMPOSE_PROJECT:-}"
[[ "${BASE}" == "${ROOT}"/run/*/dcems-t05 ]] || \
    fail "a dedicated run/<test>/dcems-t05 root is mandatory"
[[ "${PROJECT}" == dcems-t05-pfr-* ]] || fail "isolated PFR Compose project required"
[[ -f "${BASE}/server/data.json" ]] || fail "run T05 --prepare first"
[[ "${1:-}" == --install || "${1:-}" == --verify ]] || \
    fail "usage: $0 --install|--verify"

case "$1" in
    --install)
        SQL="${BASE}/state/pfr-proface-config.sql"
        MANIFEST="${BASE}/state/pfr-proface-config.json"
        python -m tests.third_party.dc_ems.t05_pfr_proface_candidate \
            --output "${SQL}" --manifest "${MANIFEST}"
        # Only metadata tables are written; never set fp_emsFreDst through SQL.
        docker exec -i "${PROJECT}-dc-ems-db-1" \
            psql -v ON_ERROR_STOP=1 -U postgres -d dcems_smoke < "${SQL}"
        # Reinitialize OEM ConfigLoader.loadProfacePoints() from the isolated DB.
        docker restart "${PROJECT}-dc-ems-server-1" >/dev/null
        printf 'OEM Proface metadata staged; live FC16 proof still required.\n'
        ;;
    --verify)
        [[ "${DCEMS_T05_MODE}" == agc ]] || \
            fail "PFR input probe must be run with PFR disabled in AGC seed"
        export DCEMS_T05_LIVE=1
        python -m pytest -q tests/third_party/dc_ems/test_t05_pfr_proface_live.py
        ;;
esac
