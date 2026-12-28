"""检查首次失败样本在 IEEE 754 binary32 中是否逐位相同。未改动精确断言。"""

import struct

for a, b in [
    (1956366.6, 1956366.625),
    (1955317.9, 1955317.875),
    (1952514.6, 1952514.625),
    (1953116.8, 1953116.75),
]:
    x, y = map(lambda n: struct.pack(">f", n), (a, b))
    print(a, b, x.hex(), y.hex())
    assert a != b and x == y
