"""仿真测量独立逻辑库。设备身份位于键，值按设备原子替换。"""

import os
from typing import Any
from urllib.parse import quote

import msgspec

from core.infrastructure.redis_reader import RedisReader


class Frame(msgspec.Struct, array_like=True, frozen=True):
    owner: str
    sequence: int
    stamp_us: int
    names: tuple[str, ...]
    values: tuple[Any, ...]


decode = msgspec.msgpack.Decoder(Frame).decode


def connection(timeout: float) -> RedisReader:
    return RedisReader(
        os.environ.get("WIND_HUB_DG_REDIS_ENDPOINT", "redis:6379"),
        db_index=int(os.environ.get("WIND_HUB_DG_REDIS_DB", "2")),
        timeout_s=timeout,
    )


def key(farm: str, server: str) -> str:
    prefix = os.environ.get("WIND_HUB_DG_REDIS_PREFIX", "wh:dg")
    if not prefix or not farm or not server:
        raise ValueError("missing simulation source identity")
    return f"{prefix}:{quote(farm, safe='')}:{quote(server, safe='')}"
