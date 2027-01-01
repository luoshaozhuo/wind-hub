"""策略图校验、运行投影及事务回滚。"""

import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from configuration_service.infrastructure.adapters.inbound.changes import ConfigurationWriter
from configuration_service.infrastructure.persistence.domain_policy import (
    runtime_policies,
    validate_policies,
)
from contracts import configuration_pb2 as pb

pytestmark = [pytest.mark.module, pytest.mark.functional]


def _policy(ident: str, kind: str) -> pb.DomainPolicy:
    return pb.DomainPolicy(
        id=ident,
        farm_id="simulation",
        scope="farm",
        object_id="simulation",
        kind=kind,
        name=ident,
        revision=1,
        from_ms=1,
        enabled=True,
    )


def _insert(db: sqlite3.Connection, p: pb.DomainPolicy) -> None:
    db.execute(
        "INSERT INTO serv_domain_policy VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (
            p.id,
            p.farm_id,
            p.scope,
            p.object_id,
            p.kind,
            p.name,
            p.revision,
            p.from_ms,
            p.to_ms if p.HasField("to_ms") else None,
            p.enabled,
            p.SerializeToString(deterministic=True),
        ),
    )


def test_projection_and_rejected_revision(isolated_seed: Path) -> None:
    with closing(sqlite3.connect(isolated_seed)) as db:
        db.row_factory = sqlite3.Row
        resource = _policy("r", "resource")
        resource.resource_spec.CopyFrom(
            pb.ResourceSpec(
                infrastructure_id="redis",
                kind="redis",
                db_index=4,
                key_prefix="events:",
                quota_bytes=100,
                rate_limit=5,
                ttl_ms=100,
            )
        )
        _insert(db, resource)
        binding = _policy("b", "binding")
        binding.binding_spec.CopyFrom(
            pb.BindingSpec(resource_id="r", consumer="sink-main", access="read", purpose="events")
        )
        _insert(db, binding)
        db.commit()
        response = pb.ServiceRuntimeConfigResponse(
            service_type=pb.SERVICE_SINK, service_id="sink-main"
        )
        response.sink.service.farm_id = "simulation"
        assert runtime_policies(db, response) == [binding, resource]
        response.service_id = "another-sink"
        assert not runtime_policies(db, response)
        request = pb.UpdateResourcesRequest(request_id="edit")
        update = request.mutations.add(action=pb.MUTATION_UPDATE)
        update.key.type = pb.RESOURCE_SERV_DOMAIN_POLICY
        update.key.key_fields.add(column="id").value.string_value = "r"
        resource.resource_spec.rate_limit = 50
        update.record.fields.add(column="payload").value.bytes_value = resource.SerializeToString(
            deterministic=True
        )
        with pytest.raises(ValueError, match="new revision"):
            ConfigurationWriter(isolated_seed).update(request)
        assert validate_policies(db)["r"].resource_spec.rate_limit == 5


def test_reference_cycle_and_noncanonical_payload(isolated_seed: Path) -> None:
    with closing(sqlite3.connect(isolated_seed)) as db:
        db.row_factory = sqlite3.Row
        for name, dep in (("one", "two"), ("two", "one")):
            p = _policy(name, "signal")
            p.signal_spec.CopyFrom(pb.SignalSpec(role=name, operator="sum", unit="kilowatt"))
            p.inputs.append(dep)
            _insert(db, p)
        with pytest.raises(ValueError, match="cyclic"):
            validate_policies(db)
        db.execute(
            "UPDATE serv_domain_policy SET payload=? WHERE id='two'",
            (p.SerializeToString() + bytes([56, 1]),),
        )
        with pytest.raises(ValueError, match="noncanonical"):
            validate_policies(db)


def test_intervals_and_scope(isolated_seed: Path) -> None:
    with closing(sqlite3.connect(isolated_seed)) as db:
        db.row_factory = sqlite3.Row
        existing = set(validate_policies(db))
        p = _policy("a", "parameter")
        p.parameter_spec.CopyFrom(pb.ParameterSpec(value=1, minimum=0, maximum=2, unit="kilowatt"))
        p.to_ms = 10
        _insert(db, p)
        p.id = "b"
        p.revision = 2
        p.from_ms = 10
        p.ClearField("to_ms")
        _insert(db, p)
        assert set(validate_policies(db)) == existing | {"a", "b"}
        p.id = "c"
        p.revision = 3
        p.from_ms = 9
        _insert(db, p)
        with pytest.raises(ValueError, match="overlapping"):
            validate_policies(db)
