"""ADS 单连接参数解析。"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Literal

from core.application.errors import ConfigError
from core.domain import ConnectionEndpoint, ProtocolOptions

_ALLOWED_OPTIONS = frozenset(
    {
        "target_net_id",
        "timeout",
        "twincat_version",
        "max_subs_per_sum",
        "max_block_bytes",
        "max_delay",
        "notification_interval",
        "notification_interval_ms",
        "notification_trigger",
        "notification_queue_capacity",
        "route_auto_add",
        "username",
        "password",
    }
)


@dataclass(frozen=True, slots=True)
class ADSConfig:
    """单个 ADS ConnectionEndpoint 的解析后参数。"""

    host: str
    target_net_id: str
    target_port: int
    timeout: float = 5.0
    twincat_version: str = "2"
    max_subs_per_sum: int = 500
    max_block_bytes: int = 1024
    max_delay: float = 0.06
    notification_interval: float = 0.1
    notification_trigger: Literal["cyclic", "on_change"] = "cyclic"
    notification_queue_capacity: int = 1000
    route_auto_add: bool = False
    # 远程 PLC 路由注册凭据：wind-hub 应用层默认值，非 pyads 函数默认值。
    # 空密码只表示未提供有效密码，不保证远程 PLC 接受；
    # route_auto_add=false 时不使用凭据。
    username: str = "Administrator"
    password: str = field(default="", repr=False)


def parse_ads_config(
    endpoint: ConnectionEndpoint,
    options: ProtocolOptions,
) -> ADSConfig:
    """从 ConnectionEndpoint 解析并严格校验 ADS 参数。"""
    unknown = set(options) - _ALLOWED_OPTIONS
    if unknown:
        raise ConfigError(f"connection '{endpoint}' has unknown ADS options: " f"{sorted(unknown)}")

    target_net_id = _string_option(
        options.get("target_net_id"),
        "target_net_id",
        default="",
        allow_empty=True,
    )
    if target_net_id and not is_valid_ams_net_id(target_net_id):
        raise ConfigError(f"connection '{endpoint}': invalid target_net_id " f"'{target_net_id}'")

    twincat_version = _string_option(
        options.get("twincat_version"),
        "twincat_version",
        default="2",
    )
    if twincat_version not in {"2", "3"}:
        raise ConfigError(f"connection '{endpoint}': twincat_version must be " "'2' or '3'")

    timeout = _float_option(options.get("timeout"), "timeout", default=5.0)
    if timeout <= 0:
        raise ConfigError(f"connection '{endpoint}': timeout must be > 0")

    max_subs = _int_option(
        options.get("max_subs_per_sum"),
        "max_subs_per_sum",
        default=500,
    )
    if max_subs <= 0:
        raise ConfigError(f"connection '{endpoint}': max_subs_per_sum must be > 0")

    max_block_bytes = _int_option(options.get("max_block_bytes"), "max_block_bytes", default=1024)
    if max_block_bytes <= 0:
        raise ConfigError("ADS max_block_bytes must be > 0")

    max_delay = _float_option(
        options.get("max_delay"),
        "max_delay",
        default=0.06,
    )
    if max_delay < 0:
        raise ConfigError(f"connection '{endpoint}': max_delay must be >= 0")

    if "notification_interval_ms" in options:
        if "notification_interval" in options:
            raise ConfigError("ADS notification_interval has conflicting units")
        value_ms = options["notification_interval_ms"]
        if type(value_ms) is not int or value_ms <= 0:
            raise ConfigError("ADS notification_interval_ms must be a positive integer")
        notification_interval = value_ms / 1000.0
    else:
        notification_interval = _float_option(
            options.get("notification_interval"), "notification_interval", default=0.1
        )
    if not math.isfinite(notification_interval) or notification_interval <= 0:
        raise ConfigError("ADS notification_interval must be a positive finite number")
    trigger = _string_option(
        options.get("notification_trigger"),
        "notification_trigger",
        default="cyclic",
    )
    if trigger not in {"cyclic", "on_change"}:
        raise ConfigError("ADS notification_trigger must be cyclic or on_change")
    notification_trigger: Literal["cyclic", "on_change"] = (
        "cyclic" if trigger == "cyclic" else "on_change"
    )
    notification_queue_capacity = _int_option(
        options.get("notification_queue_capacity"), "notification_queue_capacity", default=1000
    )
    if notification_queue_capacity <= 0:
        raise ConfigError("ADS notification_queue_capacity must be > 0")

    route_auto_add_value = options.get("route_auto_add", False)
    if type(route_auto_add_value) is bool:
        route_auto_add = route_auto_add_value
    elif type(route_auto_add_value) is int and route_auto_add_value in (0, 1):
        # SQLite stores boolean fields as INTEGER; only its canonical bits
        # are accepted. Reject strings and any other non-boolean integer.
        route_auto_add = bool(route_auto_add_value)
    else:
        raise ConfigError("ADS route_auto_add must be a boolean or SQLite 0/1")

    username = _string_option(options.get("username"), "username", default="Administrator")
    # 密码允许为空（默认未提供有效密码），不套用非空字符串校验。
    password = _string_option(
        options.get("password"),
        "password",
        default="",
        allow_empty=True,
    )
    # AMS Runtime Port：TwinCAT 2 第一 PLC Runtime 为 801，
    # TwinCAT 3 第一 PLC Runtime 为 851（非 ADS 路由器 TCP 端口）。
    default_port = 801 if twincat_version == "2" else 851
    target_port = endpoint.port or default_port

    return ADSConfig(
        host=endpoint.host,
        target_net_id=target_net_id,
        target_port=target_port,
        timeout=timeout,
        twincat_version=twincat_version,
        max_subs_per_sum=max_subs,
        max_block_bytes=max_block_bytes,
        max_delay=max_delay,
        notification_interval=notification_interval,
        notification_trigger=notification_trigger,
        notification_queue_capacity=notification_queue_capacity,
        route_auto_add=route_auto_add,
        username=username,
        password=password,
    )


def is_valid_ams_net_id(value: str) -> bool:
    parts = value.split(".")
    return len(parts) == 6 and all(part.isdigit() and 0 <= int(part) <= 255 for part in parts)


def _string_option(
    value: object,
    name: str,
    *,
    default: str,
    allow_empty: bool = False,
) -> str:
    if value is None:
        return default
    if not isinstance(value, str):
        raise ConfigError(f"ADS option '{name}' must be a string")
    normalized = value.strip()
    if not normalized and not allow_empty:
        raise ConfigError(f"ADS option '{name}' must not be empty")
    return normalized


def _int_option(value: object, name: str, *, default: int) -> int:
    if value is None:
        return default
    if isinstance(value, bool) or not isinstance(value, int):
        raise ConfigError(f"ADS option '{name}' must be an integer")
    return value


def _float_option(value: object, name: str, *, default: float) -> float:
    if value is None:
        return default
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ConfigError(f"ADS option '{name}' must be numeric")
    result = float(value)
    if not math.isfinite(result):
        raise ConfigError(f"ADS option '{name}' must be finite")
    return result
