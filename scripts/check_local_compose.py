"""在启动隔离场之前检查 docker compose config --format json 的实际发布地址。"""

import ipaddress
import json
import sys
from typing import Any


def check(config: dict[str, Any]) -> None:
    """拒绝主机网络、未展开的短格式、通配地址和非回环发布。"""
    services = config.get("services")
    if not isinstance(services, dict) or not services:
        raise ValueError("missing Compose services")
    for name, service in services.items():
        if service.get("network_mode") == "host":
            raise ValueError(f"{name}: host networking not allowed")
        for entry in service.get("ports", []):
            host = entry.get("host_ip") if isinstance(entry, dict) else None
            if not isinstance(host, str) or not ipaddress.ip_address(host).is_loopback:
                raise ValueError(f"{name}: explicit loopback address required")


if __name__ == "__main__":
    check(json.load(sys.stdin))
