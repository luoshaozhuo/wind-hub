"""隔离联验库专用。只接受已核准的完整 EE 配置，网关地址取自部署端网卡记录。"""

import argparse
import sqlite3
from contextlib import closing
from ipaddress import ip_address
from pathlib import Path, PurePosixPath

from configuration_service.infrastructure.persistence.evaluation_runtime import (
    assemble_evaluator,
    decode_options,
)
from contracts.energy_evaluator_config_pb2 import EnergyEvaluatorServiceConfig


def install_evaluation(db: sqlite3.Connection, raw: bytes) -> None:
    """在新建的联验副本中写入同场任务，再由生产装配器逐字段反查。"""
    config = EnergyEvaluatorServiceConfig()
    decode_options(config, raw)
    result = PurePosixPath(config.options.result_path)
    if (
        not config.enabled
        or not config.service_id
        or not any(t.enabled and t.start_on_boot for t in config.tasks)
        or not config.sources
        or any(t.service_id != config.service_id for t in config.tasks)
        or not result.is_relative_to("/var/lib/windhub/ee")
        or result == PurePosixPath("/var/lib/windhub/ee")
        or ".." in result.parts
    ):
        raise ValueError(
            "require enabled evaluation with linked tasks, sources and isolated volume"
        )
    origins = set()
    for source in config.sources:
        row = db.execute(
            "SELECT s.configuration_id FROM task_delivery t JOIN serv_sink s "
            "ON t.sink_service_id=s.id WHERE t.id=? AND s.farm_id=? AND s.enabled=1 "
            "AND t.enabled=1 AND t.delivery_mode='reliable' AND t.data_level='business'",
            (source.delivery_id, config.farm_id),
        ).fetchone()
        if not row:
            raise ValueError("missing active same-farm business delivery")
        origins.add(row[0])
    if len(origins) != 1:
        raise ValueError("mixed configuration services")
    configuration_id = origins.pop()
    if (
        config.options.HasField("energy_manager_id")
        and not db.execute(
            "SELECT 1 FROM serv_energy_manager WHERE enabled=1 AND farm_id=? "
            "AND configuration_id=? AND id=?",
            (config.farm_id, configuration_id, config.options.energy_manager_id),
        ).fetchone()
    ):
        raise ValueError("missing active same-farm manager")
    db.execute(
        "INSERT INTO serv_energy_evaluator "
        "(id,configuration_id,farm_id,hostname,bind_host,port,enabled,options) "
        "VALUES (?,?,?,?,?,?,1,?)",
        (
            config.service_id,
            configuration_id,
            config.farm_id,
            "energy-evaluator",
            config.bind_host,
            config.port,
            config.options.SerializeToString(deterministic=True),
        ),
    )
    for basis in config.bases:
        db.execute(
            "INSERT INTO serv_evaluation_basis "
            "(id,farm_id,document_key,version,effective_from_ms,effective_to_ms,options) "
            "VALUES (?,?,?,?,?,?,?)",
            (
                basis.id,
                basis.farm_id,
                basis.document_key,
                basis.version,
                basis.effective_from_ms,
                basis.effective_to_ms if basis.HasField("effective_to_ms") else None,
                basis.options.SerializeToString(deterministic=True),
            ),
        )
    for rule in config.rules:
        db.execute(
            "INSERT INTO serv_evaluation_rule "
            "(id,basis_id,clause_id,algorithm_id,options) VALUES (?,?,?,?,?)",
            (
                rule.id,
                rule.basis_id,
                rule.clause_id,
                rule.algorithm_id,
                rule.options.SerializeToString(deterministic=True),
            ),
        )
    for task in config.tasks:
        db.execute(
            "INSERT INTO task_evaluation "
            "(id,service_id,rule_id,kafka_delivery_id,enabled,start_on_boot,options) "
            "VALUES (?,?,?,?,?,?,?)",
            (
                task.id,
                task.service_id,
                task.rule_id,
                task.kafka_delivery_id,
                task.enabled,
                task.start_on_boot,
                task.options.SerializeToString(deterministic=True),
            ),
        )
    if (
        db.execute("PRAGMA foreign_key_check").fetchone()
        or assemble_evaluator(db, config.service_id) != config
    ):
        raise ValueError("evaluation supply differs from approved runtime configuration")


def check_listeners(db: sqlite3.Connection, gateway: str, addresses: list[str]) -> list[str]:
    """仅离线比对本容器地址，禁止通过扩大监听范围修复地址错误。"""
    local = {ip_address(value) for value in addresses}
    seen: set[tuple[str, int]] = set()
    rows = []
    for task, host, port, protocol in db.execute(
        "SELECT t.id,t.listen_host,t.listen_port,d.protocol FROM task_gateway t "
        "JOIN inst_device d ON d.id=t.device_id WHERE t.gateway_id=? AND t.enabled=1 ORDER BY t.id",
        (gateway,),
    ):
        address = ip_address(host)
        if not address.is_unspecified and address not in local:
            raise ValueError(f"{gateway}/{task} {protocol} {host}:{port} not assigned to container")
        for other, number in seen:
            if port == number and (
                ip_address(other).is_unspecified
                or address.is_unspecified
                or ip_address(other) == address
            ):
                raise ValueError(f"{gateway}/{task} duplicate listener on {port}")
        seen.add((host, port))
        rows.append(f"{gateway} {task} {protocol} {host}:{port}")
    if not rows:
        raise ValueError(f"missing enabled listeners for {gateway}")
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("--g1", nargs="+", required=True)
    parser.add_argument("--g2", nargs="+", required=True)
    args = parser.parse_args()
    with closing(
        sqlite3.connect(args.database.resolve(strict=True).as_uri() + "?mode=ro", uri=True)
    ) as database:
        database.execute("BEGIN")
        for name, ips in (("gateway-g1", args.g1), ("gateway-g2", args.g2)):
            print(*check_listeners(database, name, ips), sep="\n")
