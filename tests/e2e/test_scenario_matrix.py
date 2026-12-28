"""All designed physical E2E stimuli share the same true three-outlet path.

Scenario configuration is explicit and frozen before the run. Missing cases
fail as BLOCKED rather than shrinking the acceptance denominator.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import grpc
import pytest

from contracts import data_generator_pb2 as dg
from contracts import data_generator_pb2_grpc as dg_rpc
from tests.e2e.conftest import docker_inspect, require_token
from tests.e2e.test_control_matrix import _disturbance
from tests.e2e.test_dcems_control import _inject_env
from tests.e2e.test_full_chain_fault import (
    _wait_common,
)
from tests.support.standard_cases import record_case, scenarios, verify_inputs

pytestmark = [
    pytest.mark.e2e,
    pytest.mark.real_service,
    pytest.mark.docker,
    pytest.mark.slow,
]

# E2E-07/08/09/10 have dedicated fault/reload/deployment/capacity semantics;
# they must never be passed by an ordinary source-only sampling test.
SCENARIOS = ("E2E-01", "E2E-02", "E2E-03", "E2E-04", "E2E-05", "E2E-06")


@pytest.mark.parametrize("case_id", SCENARIOS)
def test_physical_scenario_reaches_all_three_actual_outlets(
    live_e2e: dict[str, Any], evidence_dir: Path, case_id: str
) -> None:
    cases = live_e2e["scenarios"]
    assert (
        isinstance(cases, dict) and case_id in cases
    ), f"BLOCKED: missing E2E scenario {case_id} from approved isolated deployment"
    raw = cases[case_id]
    runs = (
        scenarios(case_id, raw)
        if case_id in {"E2E-02", "E2E-03", "E2E-05"}
        else [{**raw, "steps": [raw["input_updates"]]}]
    )
    for index, case in enumerate(runs):
        assert isinstance(case["scenario_id"], str) and case["scenario_id"]
        assert case["steps"] and all(isinstance(step, list) for step in case["steps"])
        if case_id in {"E2E-01", "E2E-02", "E2E-03", "E2E-04"}:
            assert all(case["steps"]), case_id
        label = f"{case_id}-{index}"
        record_case(evidence_dir / f"{label}.sha256", case)
        _run_scenario(live_e2e, evidence_dir, label, case)


def _run_scenario(
    live_e2e: dict[str, Any], evidence_dir: Path, label: str, case: dict[str, Any]
) -> None:
    config = {**live_e2e, **case["endpoints"]}
    source = {**live_e2e["generator"], **case["source"]}
    config["generator"] = source
    assert source["device_id"] == config["storage"]["device_id"]
    assert source["point_id"] == config["storage"]["point_id"]
    docker_inspect(source["container"], live_e2e["business_project"])
    docker_inspect(config["storage"]["container"], live_e2e["business_project"])
    for service in ("nats", "kafka", "redis", "tdengine"):
        docker_inspect(config[service]["container"], live_e2e["infrastructure_project"])
    docker_inspect(config["dcems"]["db_container"], config["dcems"]["compose_project"])
    metadata = (("authorization", f"Bearer {require_token(source['token_env'])}"),)
    with grpc.insecure_channel(source["endpoint"]) as channel:
        stub = dg_rpc.DataGeneratorServiceStub(channel)
        started = stub.StartGeneration(
            dg.StartGenerationRequest(scenario_id=case["scenario_id"]),
            metadata=metadata,
            timeout=20,
        )
        assert started.accepted and started.generation_id
        try:
            verify_inputs(
                stub, started.generation_id, [u for step in case["steps"] for u in step], metadata
            )
            for number, updates in enumerate(case["steps"]):
                case_id = f"{label}-{number}"
                commands = _disturbance(stub, started.generation_id, updates, _inject_env(source))
                stimulus_completed_at = datetime.now(UTC)
                matched, outlets = _wait_common(
                    config,
                    started.generation_id,
                    stimulus_completed_at,
                    120,
                    evidence_dir / f"{case_id}-timeout.json",
                )
                (evidence_dir / f"scenario-{case_id}.json").write_text(
                    json.dumps(
                        {
                            "case_id": case_id,
                            "generation_id": started.generation_id,
                            "scenario_id": case["scenario_id"],
                            "input_requests": commands,
                            "stimulus_completed_at": stimulus_completed_at.isoformat(),
                            "source": {
                                "device_id": matched["device_id"],
                                "point_id": matched["point_id"],
                                "time": matched["time"].isoformat(),
                                "value": matched["value"],
                                "quality": matched["quality"],
                            },
                            "outlets": {name: len(rows) for name, rows in outlets.items()},
                            "kafka_ack_as_storage_persistence": False,
                        },
                        indent=2,
                    ),
                    encoding="utf-8",
                )
        finally:
            stopped = stub.StopGeneration(
                dg.StopGenerationRequest(generation_id=started.generation_id),
                metadata=metadata,
                timeout=20,
            )
            assert stopped.accepted
