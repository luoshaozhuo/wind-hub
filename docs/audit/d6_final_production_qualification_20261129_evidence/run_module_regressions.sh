#!/usr/bin/env bash
set -u
root=docs/audit/d6_final_production_qualification_20261129_evidence/module_regressions
mkdir -p "$root"
overall=0
: > "$root/summary.log"
echo "=== contracts ===" | tee -a "$root/summary.log"
python3 -m pytest -q -rs tests/contracts --junitxml="$root/contracts.xml" > "$root/contracts.log" 2>&1
result=$?; printf "%s exit=%s\n" "contracts" "$result" | tee -a "$root/summary.log"
if (( result != 0 )); then overall=1; fi
echo "=== core ===" | tee -a "$root/summary.log"
python3 -m pytest -q -rs tests/core --junitxml="$root/core.xml" > "$root/core.log" 2>&1
result=$?; printf "%s exit=%s\n" "core" "$result" | tee -a "$root/summary.log"
if (( result != 0 )); then overall=1; fi
echo "=== configuration_service ===" | tee -a "$root/summary.log"
python3 -m pytest -q -rs tests/configuration_service --junitxml="$root/configuration_service.xml" > "$root/configuration_service.log" 2>&1
result=$?; printf "%s exit=%s\n" "configuration_service" "$result" | tee -a "$root/summary.log"
if (( result != 0 )); then overall=1; fi
echo "=== cli ===" | tee -a "$root/summary.log"
python3 -m pytest -q -rs tests/cli --junitxml="$root/cli.xml" > "$root/cli.log" 2>&1
result=$?; printf "%s exit=%s\n" "cli" "$result" | tee -a "$root/summary.log"
if (( result != 0 )); then overall=1; fi
echo "=== collector ===" | tee -a "$root/summary.log"
python3 -m pytest -q -rs tests/collector/unit tests/collector/component tests/collector/integration --junitxml="$root/collector.xml" > "$root/collector.log" 2>&1
result=$?; printf "%s exit=%s\n" "collector" "$result" | tee -a "$root/summary.log"
if (( result != 0 )); then overall=1; fi
echo "=== commander ===" | tee -a "$root/summary.log"
python3 -m pytest -q -rs tests/commander/unit tests/commander/component tests/commander/rpc tests/commander/integration --junitxml="$root/commander.xml" > "$root/commander.log" 2>&1
result=$?; printf "%s exit=%s\n" "commander" "$result" | tee -a "$root/summary.log"
if (( result != 0 )); then overall=1; fi
echo "=== data_generator ===" | tee -a "$root/summary.log"
python3 -m pytest -q -rs tests/data_generator/unit tests/data_generator/component tests/data_generator/integration --junitxml="$root/data_generator.xml" > "$root/data_generator.log" 2>&1
result=$?; printf "%s exit=%s\n" "data_generator" "$result" | tee -a "$root/summary.log"
if (( result != 0 )); then overall=1; fi
echo "=== industrial_gateway ===" | tee -a "$root/summary.log"
python3 -m pytest -q -rs tests/industrial_gateway/unit tests/industrial_gateway/component tests/industrial_gateway/integration --junitxml="$root/industrial_gateway.xml" > "$root/industrial_gateway.log" 2>&1
result=$?; printf "%s exit=%s\n" "industrial_gateway" "$result" | tee -a "$root/summary.log"
if (( result != 0 )); then overall=1; fi
echo "=== sink_service ===" | tee -a "$root/summary.log"
python3 -m pytest -q -rs tests/sink_service/unit tests/sink_service/component tests/sink_service/integration --junitxml="$root/sink_service.xml" > "$root/sink_service.log" 2>&1
result=$?; printf "%s exit=%s\n" "sink_service" "$result" | tee -a "$root/summary.log"
if (( result != 0 )); then overall=1; fi
echo "=== storage_service ===" | tee -a "$root/summary.log"
python3 -m pytest -q -rs tests/storage_service/unit tests/storage_service/component tests/storage_service/integration --junitxml="$root/storage_service.xml" > "$root/storage_service.log" 2>&1
result=$?; printf "%s exit=%s\n" "storage_service" "$result" | tee -a "$root/summary.log"
if (( result != 0 )); then overall=1; fi
exit "$overall"
