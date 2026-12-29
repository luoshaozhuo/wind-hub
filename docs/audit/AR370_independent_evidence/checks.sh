#!/usr/bin/env bash
set -eu
changed=$(git diff --name-only afcbdcd91a839fba8dc6b07783f62e8d5bbc63d2 6188af5c04244870125bb7cdec1fa9a59f7bb53a -- src tests)
ruff check $changed
ruff format --check $changed
mypy --strict $changed
git diff --check afcbdcd9 6188af5c0
pytest -q tests/sink_service/redis tests/sink_service/delivery/test_{realtime*,output*}.py -rs
pytest -q tests/sink_service/{modbus,test_realtime_real_link.py,test_p1_idempotence_and_redis_db.py,kafka/test_kafka_wire_parity.py,delivery/test_current_config_scalar.py} -rs
PYTHONPATH=src python docs/audit/AR370_independent_evidence/resp.py
