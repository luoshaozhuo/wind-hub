"""配置写入协议转换及回执编码。"""

from __future__ import annotations

import hashlib
from collections import OrderedDict
from collections.abc import Iterable
from pathlib import Path

from configuration_service.application.use_cases.changes import Change, apply_changes
from configuration_service.domain.services.changes import validate_request, validate_target
from configuration_service.infrastructure.persistence.mutations import transact
from configuration_service.infrastructure.persistence.resources import _source_table
from contracts import common_pb2
from contracts import configuration_pb2 as pb


def _decode(value: common_pb2.ScalarValue) -> object:
    kind = value.WhichOneof("kind")
    if kind is None:
        return None  # Unset ScalarValue represents SQL NULL.
    return getattr(value, kind)


def _fields(
    fields: Iterable[pb.ScalarField],
) -> dict[str, object]:
    result: dict[str, object] = {}
    for field in fields:
        if field.column in result:
            raise ValueError("unknown or duplicate mutation field")
        result[field.column] = _decode(field.value)
    return result


class ConfigurationWriter:
    """One writer transaction per UpdateResources request.

    The in-process replay cache is only an optimization. Durable replay after
    process restart requires adding an operation ledger to the frozen SQLite
    schema; this implementation does not claim that stronger guarantee.
    """

    def __init__(self, database: Path) -> None:
        self._database = database
        self._replays: OrderedDict[str, tuple[str, bytes]] = OrderedDict()

    def invalidate_after_restore(self) -> None:
        self._replays.clear()

    def update(self, request: pb.UpdateResourcesRequest) -> pb.UpdateResourcesResponse:
        validate_request(request.request_id, len(request.mutations))
        digest = hashlib.sha256(request.SerializeToString(deterministic=True)).hexdigest()
        data = apply_changes(
            self._replays, request.request_id, digest, lambda: self._apply(request)
        )
        return pb.UpdateResourcesResponse.FromString(data)

    def _apply(self, request: pb.UpdateResourcesRequest) -> bytes:
        changes = []
        for mutation in request.mutations:
            table = _source_table(mutation.key.type)
            validate_target(table, mutation.key.type, mutation.record.type)
            changes.append(
                Change(
                    table,
                    pb.MutationAction.Name(mutation.action),
                    _fields(mutation.key.key_fields),
                    _fields(mutation.record.fields),
                )
            )

        def encode(actions: list[str], config_hash: str) -> bytes:
            reply = pb.UpdateResourcesResponse(config_hash=config_hash)
            for action, mutation in zip(actions, request.mutations, strict=True):
                reply.results.add(result=action).key.CopyFrom(mutation.key)
            return reply.SerializeToString(deterministic=True)

        return transact(self._database, changes, encode)
