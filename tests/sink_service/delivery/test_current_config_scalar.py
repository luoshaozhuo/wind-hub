"""The current Sink gRPC boundary must read actual ScalarValue wire variants."""

from __future__ import annotations

import pytest

from contracts import common_pb2 as common
from contracts import configuration_pb2 as config
from sink_service.main import _max_active_rpcs

pytestmark = [pytest.mark.module, pytest.mark.functional]


def _field(value: common.ScalarValue) -> config.ScalarField:
    return config.ScalarField(column="max_active_rpcs", value=value)


def test_sink_grpc_concurrency_decodes_sqlite_uint64() -> None:
    assert _max_active_rpcs([_field(common.ScalarValue(uint64_value=64))]) == 64


@pytest.mark.parametrize(
    "fields",
    [
        [],
        [_field(common.ScalarValue(string_value="64"))],
        [_field(common.ScalarValue(bool_value=True))],
        [_field(common.ScalarValue(uint64_value=0))],
        [_field(common.ScalarValue(uint64_value=513))],
        [_field(common.ScalarValue(uint64_value=4)), _field(common.ScalarValue(uint64_value=5))],
    ],
)
def test_sink_grpc_concurrency_rejects_invalid_or_ambiguous_values(
    fields: list[config.ScalarField],
) -> None:
    with pytest.raises(ValueError, match="max_active_rpcs"):
        _max_active_rpcs(fields)
