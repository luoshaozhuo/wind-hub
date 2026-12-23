"""重复历史读取必须检测归档变化，且不得共享可变消息。"""

from pathlib import Path

import pytest

from contracts import configuration_pb2 as pb
from core.configuration.semantic_archive import SemanticBindingArchive

pytestmark = [pytest.mark.unit, pytest.mark.functional]


def test_pin_rechecks_bytes_and_isolates_callers(tmp_path: Path) -> None:
    archive = SemanticBindingArchive(tmp_path)
    device = pb.RuntimeDevice(
        device_id="d", farm_id="farm", protocol="modbus", point_table_name="t"
    )
    table = pb.RuntimePointTable(protocol="modbus", table_name="t")
    table.points.add(point_name="p")
    pinned = archive.pin(device, table)
    key = pinned.device_config_id, pinned.point_table_id
    first = archive.load(*key)
    first.device.device_id = "mutated"
    assert archive.load(*key).device.device_id == "d"
    archive.binding_path(key[0]).write_bytes(b"corrupt")
    with pytest.raises(ValueError):
        archive.load(*key)
