"""Operator-only Kafka + TDengine physical revocation preflight.

This command never activates a replacement owner. If an operation fails after
the earlier revocation succeeds, it deliberately preserves that denial.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
from pathlib import Path
from typing import Any

from deployment.infrastructure.owner_authority import OwnerAuthority
from deployment.infrastructure.kafka_owner_fence import deny_old_kafka_writer
from deployment.infrastructure.tdengine_owner_fence import revoke_tdengine_old_writer
from storage_service.infrastructure.kafka_cluster_identity import (
    verify_kafka_bootstrap_cluster,
)


async def revoke(
    *,
    kafka_brokers: tuple[str, ...],
    kafka_cli: Path,
    kafka_admin_properties: Path,
    kafka_old_principal: str,
    kafka_topics: tuple[str, ...],
    tdengine_host: str,
    tdengine_port: int,
    tdengine_admin_user: str,
    tdengine_admin_password: str,
    tdengine_old_user: str,
    tdengine_new_user: str,
    tdengine_databases: tuple[str, ...],
) -> dict[str, Any]:
    """Query the live Kafka cluster, deny old ACLs, then revoke TDengine rights."""
    if (
        not kafka_brokers
        or len(set(kafka_brokers)) != len(kafka_brokers)
        or not tdengine_host
        or not 1 <= tdengine_port <= 65535
        or not tdengine_admin_user
        or not tdengine_admin_password
    ):
        raise ValueError("physical revocation requires complete authoritative endpoints")
    cluster_id = await verify_kafka_bootstrap_cluster(kafka_brokers)
    kafka = await asyncio.to_thread(
        deny_old_kafka_writer,
        kafka_acls=kafka_cli,
        admin_properties=kafka_admin_properties,
        bootstrap=kafka_brokers[0],
        old_principal=kafka_old_principal,
        topics=kafka_topics,
    )
    from importlib import import_module

    def revoke_tdengine() -> Any:
        tdengine = import_module("taosws")
        connection = tdengine.connect(
            user=tdengine_admin_user,
            password=tdengine_admin_password,
            host=tdengine_host,
            port=tdengine_port,
            read_timeout="10s",
        )
        try:
            return revoke_tdengine_old_writer(
                connection,
                old_user=tdengine_old_user,
                new_user=tdengine_new_user,
                databases=tdengine_databases,
            )
        finally:
            connection.close()

    # Both native Kafka CLI and taosws calls are blocking. A failed or
    # cancelled cutover retains its pending CAS reservation for reconciliation.
    td = await asyncio.to_thread(revoke_tdengine)
    return {
        "result": "PHYSICAL_REVOCATION_PRELIMINARY",
        "kafka_cluster_id": cluster_id,
        "kafka_old_principal": kafka.principal,
        "kafka_topics": list(kafka.topics),
        "tdengine_old_user": td.old_user,
        "tdengine_databases": list(td.databases),
        "tdengine_sessions_killed": td.connections_killed,
        "old_owner_write_probe_verified": False,
        "cross_host_owner_authority_verified": False,
        "activation_authorized": False,
    }


async def reserve_and_revoke(
    authority: OwnerAuthority,
    *,
    service_id: str,
    previous_owner: str,
    next_owner: str,
    physical_options: dict[str, Any],
) -> dict[str, Any]:
    """Reserve the next epoch before beginning physical revocation."""
    reservation = await authority.reserve(
        service_id=service_id,
        previous_owner=previous_owner,
        next_owner=next_owner,
    )
    result = await revoke(**physical_options)
    return {
        **result,
        "authority_id": reservation.authority_id,
        "owner_service_id": reservation.service_id,
        "pending_owner": reservation.next_owner,
        "pending_ticket": reservation.ticket,
        "pending_revision": reservation.revision,
        "activation_authorized": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--authority-nats-url", required=True)
    parser.add_argument("--authority-nats-creds", type=Path, required=True)
    parser.add_argument("--authority-bucket", required=True)
    parser.add_argument("--authority-id", required=True)
    parser.add_argument("--service-id", required=True)
    parser.add_argument("--previous-owner", default="")
    parser.add_argument("--next-owner", required=True)
    parser.add_argument("--kafka-broker", required=True, action="append")
    parser.add_argument("--kafka-acls", required=True, type=Path)
    parser.add_argument("--kafka-admin-properties", required=True, type=Path)
    parser.add_argument("--kafka-old-principal", required=True)
    parser.add_argument("--kafka-topic", required=True, action="append")
    parser.add_argument("--tdengine-host", required=True)
    parser.add_argument("--tdengine-port", required=True, type=int)
    parser.add_argument("--tdengine-admin-user", required=True)
    parser.add_argument("--tdengine-admin-secret-env", required=True)
    parser.add_argument("--tdengine-old-user", required=True)
    parser.add_argument("--tdengine-new-user", required=True)
    parser.add_argument("--tdengine-database", required=True, action="append")
    options = parser.parse_args()
    if not options.tdengine_admin_secret_env.isidentifier():
        parser.error("invalid TDengine administrator secret name")
    secret = os.environ.get(options.tdengine_admin_secret_env, "")
    if not secret or any(ch in secret for ch in ("\r", "\n")):
        parser.error("TDengine administrator secret is unavailable")
    from stat import S_IMODE

    credential_path = options.authority_nats_creds
    if (
        credential_path.is_symlink()
        or not credential_path.is_file()
        or S_IMODE(credential_path.stat().st_mode) & 0o077
    ):
        parser.error("owner authority credentials must be a private regular file")

    physical_options = {
        "kafka_brokers": tuple(options.kafka_broker),
        "kafka_cli": options.kafka_acls,
        "kafka_admin_properties": options.kafka_admin_properties,
        "kafka_old_principal": options.kafka_old_principal,
        "kafka_topics": tuple(options.kafka_topic),
        "tdengine_host": options.tdengine_host,
        "tdengine_port": options.tdengine_port,
        "tdengine_admin_user": options.tdengine_admin_user,
        "tdengine_admin_password": secret,
        "tdengine_old_user": options.tdengine_old_user,
        "tdengine_new_user": options.tdengine_new_user,
        "tdengine_databases": tuple(options.tdengine_database),
    }

    async def operate() -> dict[str, Any]:
        import nats

        client = await nats.connect(
            servers=[options.authority_nats_url],
            user_credentials=str(credential_path),
            connect_timeout=10,
            max_reconnect_attempts=0,
        )
        try:
            jetstream = client.jetstream()
            stream = await jetstream.stream_info("KV_" + options.authority_bucket)
            if stream.config.num_replicas < 3:
                raise ValueError("owner authority requires at least three JetStream replicas")
            store = await jetstream.key_value(options.authority_bucket)
            authority = OwnerAuthority(store, authority_id=options.authority_id)
            return await reserve_and_revoke(
                authority,
                service_id=options.service_id,
                previous_owner=options.previous_owner,
                next_owner=options.next_owner,
                physical_options=physical_options,
            )
        finally:
            await client.close()

    result = asyncio.run(operate())
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
