"""Validate static Sink target ownership in the authoritative Configuration domain.

Deployment across independent Configuration databases requires an external
deployment-level uniqueness check; no local process file is a remote I/O fence.
"""

from __future__ import annotations

import json
import sqlite3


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
            addresses: tuple[str, ...] = tuple(
                sorted({host.strip().lower() for host in parsed})
            )
        else:
            if type(port) is not int or not 1 <= port <= 65535:
                raise ValueError("enabled Sink target has invalid physical port")
            names = {
                str(address).strip().lower()
                for address in (hostname, ip)
                if address is not None and str(address).strip()
            }
            if not names:
                raise ValueError("enabled Sink target has no physical address")
            # A configured hostname and IP are aliases of the same target.
            # Check both aliases without rejecting otherwise valid DTOs.
            addresses = tuple(f"{name}:{port}" for name in sorted(names))
        for address in addresses:
            key = (str(kind), address)
            previous = owners.setdefault(key, str(service_id))
            if previous != service_id:
                raise ValueError(
                    "enabled Sink physical endpoint is assigned to multiple Service owners"
                )
