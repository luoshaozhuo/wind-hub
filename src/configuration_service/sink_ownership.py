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
    Aliases cannot be assumed distinct: require one explicit target address.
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
            address = ",".join(sorted(set(host.strip().lower() for host in parsed)))
        else:
            if hostname and ip and hostname.lower() != ip.lower():
                # Two different text addresses may resolve to one endpoint.
                # Refuse an unverifiable per-target alias in static ownership.
                raise ValueError("Sink target physical address alias is ambiguous")
            address = str(hostname or ip or "").strip().lower()
            if not address or type(port) is not int or not 1 <= port <= 65535:
                raise ValueError("enabled Sink target has invalid physical endpoint")
            address = f"{address}:{port}"
        key = (str(kind), address)
        previous = owners.setdefault(key, str(service_id))
        if previous != service_id:
            raise ValueError(
                "enabled Sink physical endpoint is assigned to multiple Service owners"
            )
