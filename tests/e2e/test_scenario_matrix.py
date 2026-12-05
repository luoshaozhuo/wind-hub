"""All designed physical E2E stimuli share the same true three-outlet path.

Scenario configuration is explicit and frozen before the run. Missing cases
fail as BLOCKED rather than shrinking the acceptance denominator.
"""

from __future__ import annotations

import json
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

import grpc
import pytest

from contracts import common_pb2 as common
from contracts import data_generator_pb2 as dg
from contracts import data_generator_pb2_grpc as dg_rpc
from tests.e2e.conftest import docker_inspect, require_token
from tests.e2e.test_dcems_control import _inject_env
from tests.e2e.test_full_chain_fault import (
    _one_source_at_every_exit,
    _outlets,
)
from tests.e2e.test_three_exit import _truth

pytestmark = [
    pytest.mark.e2e,
    pytest.mark.real_service,
    pytest.mark.docker,
    pytest.mark.slow,
]

# E2E-07/08/09/10 have dedicated fault/reload/deployment/capacity semantics;
# they must never be passed by an ordinary source-only sampling test.
SCENARIOS = ("E2E-01", "E2E-02", "E2E-03", "E2E-04", "E2E-05", "E2E-06")


def _actuate_input(
    stub: dg_rpc.DataGeneratorServiceStub,
    *,
    generation_id: str,
    case: dict[str, Any],
    metadata: tuple[tuple[str, str], ...],
) -> list[str]:
    requests: list[str] = []
    for item in case["input_updates"]:
        identifier = str(uuid4())
        reply = stub.UpdateVariables(
            dg.UpdateVariablesRequest(
                generation_id=generation_id,
                device_id=item["device_id"],
                request_id=identifier,
                values=[
                    dg.VariableUpdate(
                        point_id=item["point_id"],
                        value=(
                            common.ScalarValue(sint64_value=item["value"])
                            if isinstance(item["value"], int)
                            else common.ScalarValue(double_value=float(item["value"]))
                        ),
                    )
                ],
            ),
            metadata=metadata,
            timeout=15,
        )
        assert reply.accepted and reply.request_id == identifier, reply
        execution = stub.GetInputExecution(
            dg.GetInputExecutionRequest(
                generation_id=generation_id,
                request_id=identifier,
            ),
            metadata=metadata,
            timeout=15,
        )
        deadline = time.monotonic() + 15
        while execution.state == "PENDING" and time.monotonic() < deadline:
            time.sleep(0.1)
            execution = stub.GetInputExecution(
                dg.GetInputExecutionRequest(
                    generation_id=generation_id,
                    request_id=identifier,
                ),
                metadata=metadata,
                timeout=15,
            )
        assert execution.state == "APPLIED" and execution.effective_step > 0, execution
        requests.append(identifier)
    return requests


@pytest.mark.parametrize("case_id", SCENARIOS)
def test_physical_scenario_reaches_all_three_actual_outlets(
    live_e2e: dict[str, Any], evidence_dir: Path, case_id: str
) -> None:
    cases = live_e2e["scenarios"]
    assert (
        isinstance(cases, dict) and case_id in cases
    ), f"BLOCKED: missing E2E scenario {case_id} from approved isolated deployment"
    case = cases[case_id]
    assert isinstance(case["scenario_id"], str) and case["scenario_id"]
    assert isinstance(case["input_updates"], list), case_id
    if case_id in {"E2E-01", "E2E-02", "E2E-03", "E2E-04"}:
        assert case["input_updates"], f"{case_id} requires actual physical input excitation"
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
    inject_metadata = (("authorization", f"Bearer {require_token(_inject_env(source))}"),)
    begun = datetime.now(UTC)
    with grpc.insecure_channel(source["endpoint"]) as channel:
        stub = dg_rpc.DataGeneratorServiceStub(channel)
        started = stub.StartGeneration(
            dg.StartGenerationRequest(scenario_id=case["scenario_id"]),
            metadata=metadata,
            timeout=20,
        )
        assert started.accepted and started.generation_id
        try:
            commands = _actuate_input(
                stub,
                generation_id=started.generation_id,
                case=case,
                metadata=inject_metadata,
            )
            # A pre-stimulus sample cannot prove the effect of this scenario.
            stimulus_completed_at = datetime.now(UTC)
            deadline = time.monotonic() + 120
            matched: dict[str, Any] | None = None
            outlets: dict[str, list[dict[str, Any]]] = {}
            while time.monotonic() < deadline:
                truth = [
                    sample
                    for sample in _truth(source, started.generation_id, begun)
                    if sample["time"] >= stimulus_completed_at
                ]
                if truth:
                    outlets = _outlets(
                        config,
                        begun - timedelta(seconds=2),
                        begun + timedelta(minutes=5),
                    )
                    matched = _one_source_at_every_exit(
                        truth,
                        outlets,
                        config["tolerance"],
                    )
                    if matched:
                        break
                time.sleep(2)
            assert (
                matched is not None
            ), f"{case_id}: physical source sample did not reach all final outputs"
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
