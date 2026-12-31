"""冻结任务批次只按物理消息结算，设备索引不得跨任务推断。"""

import pytest

from core.domain.history_batch import Member, batches, partition, unpack

pytestmark = [pytest.mark.unit, pytest.mark.functional]


@pytest.mark.parametrize(
    "limit,capacity,expected",
    [
        (1, 1000, [1] * 5),
        (2, 1000, [2, 2, 1]),
        (128, 41, [2, 2, 1]),
        (128, 40, [1] * 5),
        (128, 1000, [5]),
    ],
)
def test_ready_members(limit: int, capacity: int, expected: list[int]) -> None:
    members = [Member(i, 1780000000000000 + i, b"x") for i in range(5)]
    groups = list(batches("场", [m.encode() for m in members], limit, capacity))
    assert [len(ids) for _, ids in groups] == expected
    assert [i for _, ids in groups for i in ids] == list(range(5))
    for data, ids in groups:
        assert len(data) <= capacity
        assert unpack(data) == ("场", [members[i] for i in ids])
        for cut in range(len(data)):
            with pytest.raises(ValueError):
                unpack(data[:cut])
        with pytest.raises(ValueError):
            unpack(data + b"x")
    with pytest.raises(ValueError):
        list(batches("场", [members[0].encode()], 1, 23))


@pytest.mark.parametrize("n", [1, 2, 3, 4, 6, 8])
def test_device_partition(n: int) -> None:
    import zlib

    # 固定跨语言线路向量，避免依赖进程哈希种子。
    assert partition("farm", "WTG01", n) == zlib.crc32(b"\x00\x04farm\x00\x05WTG01") % n
    assert {partition("farm", str(i), n) for i in range(100)} == set(range(n))
