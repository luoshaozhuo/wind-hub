"""Validate static Sink target ownership in the authoritative Configuration domain.

Deployment across independent Configuration databases requires an external
deployment-level uniqueness check; no local process file is a remote I/O fence.
"""

from __future__ import annotations

import json
import sqlite3
from ipaddress import ip_address


def _address(value: str) -> str:
    """统一 DNS 绝对名称、IP 文本和 IPv4 映射地址，不向外部 DNS 发起查询。"""
    name = value.strip().lower().removesuffix(".")
    if not name:
        raise ValueError("enabled Sink target has no physical address")
    try:
        address = ip_address(name)
    except ValueError:
        return name
    return str(getattr(address, "ipv4_mapped", None) or address)


def _broker(value: str) -> str:
    host, separator, port = value.strip().rpartition(":")
    if not separator or not port.isascii() or not port.isdecimal() or not 1 <= int(port) <= 65535:
        raise ValueError("enabled Kafka target has invalid brokers")
    if host.startswith("[") and host.endswith("]"):
        host = host[1:-1]
        if ip_address(host).version != 6:
            raise ValueError("enabled Kafka target has invalid brokers")
    elif any(char in host for char in "[]:"):
        raise ValueError("enabled Kafka target has invalid brokers")
    return f"{_address(host)}:{int(port)}"


def validate_sink_ownership(db: sqlite3.Connection) -> None:
    """Reject enabled Deliveries from different Services sharing a target.

    The check is transactionally evaluated over the entire Configuration View,
    independent of the Service currently requesting its local runtime DTO.
    Compare both configured hostname and IP aliases when supplied.
    """
    rows = db.execute(
        """SELECT t.id, t.sink_service_id, i.id, i.target_type,
                  i.hostname, i.ip, i.port,
                  k.bootstrap_servers
           FROM task_delivery t
           JOIN serv_sink s ON s.id = t.sink_service_id
           JOIN inst_sink i ON i.id = t.sink_id
           LEFT JOIN inst_sink_ext_kafka k ON k.sink_id = i.id
           WHERE t.enabled = 1 AND s.enabled = 1 AND i.enabled = 1
           ORDER BY t.id"""
    ).fetchall()
    # 仅使用本配置库中明确绑定的地址对。不同端口可共享主机别名。
    aliases: dict[str, set[str]] = {}
    for host, address in db.execute(
        "SELECT hostname, ip FROM inst_sink WHERE enabled = 1 AND hostname IS NOT NULL "
        "AND ip IS NOT NULL AND trim(hostname) <> '' AND trim(ip) <> ''"
    ):
        aliases.setdefault(_address(host), set()).add(_address(address))
    owners: dict[tuple[str, str], str] = {}
    for _task, service_id, _target_id, kind, hostname, ip, port, brokers in rows:
        if kind == "kafka":
            try:
                parsed = json.loads(brokers)
            except (ValueError, TypeError) as exc:
                raise ValueError("enabled Kafka target has invalid brokers") from exc
            if (
                not isinstance(parsed, list)
                or not parsed
                or any(not isinstance(host, str) or not host.strip() for host in parsed)
            ):
                raise ValueError("enabled Kafka target has invalid brokers")
            # Broker lists are not physical-owner identities: two distinct
            # bootstrap subsets can refer to the same Kafka cluster. Reject
            # overlapping advertised brokers across different Service owners.
            addresses: tuple[str, ...] = tuple(sorted({_broker(host) for host in parsed}))
        else:
            if type(port) is not int or not 1 <= port <= 65535:
                raise ValueError("enabled Sink target has invalid physical port")
            names = {
                _address(str(address))
                for address in (hostname, ip)
                if address is not None and str(address).strip()
            }
            if not names:
                raise ValueError("enabled Sink target has no physical address")
            # A configured hostname and IP are aliases of the same target.
            # Check both aliases without rejecting otherwise valid DTOs.
            addresses = tuple(f"{name}:{port}" for name in sorted(names))
        expanded = set(addresses)
        for address in addresses:
            host, _, number = address.rpartition(":")
            expanded.update(f"{alias}:{number}" for alias in aliases.get(host, ()))
        for address in expanded:
            key = (str(kind), address)
            previous = owners.setdefault(key, str(service_id))
            if previous != service_id:
                raise ValueError(
                    "enabled Sink physical endpoint is assigned to multiple Service owners"
                )
