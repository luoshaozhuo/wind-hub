"""在 Configuration 的同一 SQLite 快照中解析评价任务和业务值来源。"""

from __future__ import annotations

import json
import math
import sqlite3
from pathlib import PurePosixPath
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from google.protobuf.message import DecodeError, Message

from configuration_service.infrastructure.persistence.runtime_tables import devices as device_rows
from configuration_service.infrastructure.persistence.runtime_tables import point_tables
from contracts import configuration_pb2 as pb
from contracts import energy_evaluator_config_pb2 as ee
from contracts.evaluation_policy import evaluation_fields
from core.configuration.semantic_identity import delivery_table, point_table_identity
from evaluation_rules import check_evaluation, register_interval


def decode_options(message: Message, data: bytes) -> None:
    """确定性重编码同时检查未知字段、重复标量与非规范编码。"""
    try:
        message.ParseFromString(data)
    except DecodeError as exc:
        raise ValueError("invalid configuration protobuf") from exc
    message.DiscardUnknownFields()
    if message.SerializeToString(deterministic=True) != data:
        raise ValueError("noncanonical or unknown configuration fields")


def _basis(row: sqlite3.Row) -> ee.Basis:
    basis = ee.Basis(
        id=row["id"],
        farm_id=row["farm_id"],
        document_key=row["document_key"],
        version=row["version"],
        effective_from_ms=row["effective_from_ms"],
    )
    if row["effective_to_ms"] is not None:
        basis.effective_to_ms = row["effective_to_ms"]
    decode_options(basis.options, row["options"])
    opts = basis.options
    if not all(
        s.strip() for s in (opts.title, opts.issuer, opts.category, opts.region, opts.source_ref)
    ):
        raise ValueError("incomplete evaluation basis")
    return basis


def _rule(row: sqlite3.Row) -> ee.Rule:
    rule = ee.Rule(
        id=row["id"],
        basis_id=row["basis_id"],
        clause_id=row["clause_id"],
        algorithm_id=row["algorithm_id"],
    )
    decode_options(rule.options, row["options"])
    if not rule.options.algorithm_version.strip():
        raise ValueError("missing evaluation algorithm version")
    names: set[str] = set()
    for param in rule.options.parameters:
        value = param.WhichOneof("value")
        if (
            not param.name.strip()
            or param.name in names
            or not value
            or not math.isfinite(param.number)
        ):
            raise ValueError("invalid evaluation parameter")
        names.add(param.name)
        if param.name.endswith("_ms") and (
            value != "number" or not param.number.is_integer() or not 0 <= param.number < 2**53
        ):
            raise ValueError("invalid millisecond parameter")
        if param.name == "integration_mode" and param.text not in {"HOLD", "LINEAR"}:
            raise ValueError("invalid integration mode")
    return rule


def _source(db: sqlite3.Connection, farm: str, task: ee.EvaluationTask) -> ee.DeliverySource:
    row = db.execute(
        """
        SELECT t.device_group,t.point_group,t.sink_id,k.topic,k.bootstrap_servers,
               d.infrastructure_id,t.enabled AND s.enabled AND i.enabled AND c.enabled AS ready
        FROM task_delivery t JOIN serv_sink s ON t.sink_service_id=s.id
        JOIN serv_collector c ON t.collector_id=c.id AND c.farm_id=s.farm_id
        JOIN inst_sink i ON i.id=t.sink_id AND i.target_type='kafka'
        JOIN inst_sink_ext_kafka k ON k.sink_id=i.id
        LEFT JOIN inst_dependency d ON d.sink_id=i.id
        WHERE t.id=? AND s.farm_id=? AND t.delivery_mode='reliable' AND t.data_level='business'
    """,
        (task.kafka_delivery_id, farm),
    ).fetchone()
    if row is None or (task.enabled and not row["ready"]):
        raise ValueError("evaluation requires same-farm reliable business Kafka delivery")
    servers = json.loads(row["bootstrap_servers"])
    if (
        not isinstance(servers, list)
        or not servers
        or not row["topic"].strip()
        or any(not isinstance(s, str) or not s.strip() or "@" in s for s in servers)
    ):
        raise ValueError("invalid Kafka endpoints or topic")
    model = None
    period = None
    version = db.execute("SELECT version FROM meta_db_version").fetchone()[0]
    if version == "2.5.0":
        period = db.execute(
            """SELECT a.interval_ms*d.sampling_multiplier
            FROM task_delivery d JOIN task_collector a ON d.collector_task_id=a.id
            WHERE d.id=?""",
            (task.kafka_delivery_id,),
        ).fetchone()[0]
    if version in {"2.4.0", "2.5.0"}:
        binding = db.execute(
            """SELECT a.model_id FROM task_delivery d JOIN task_collector a
            ON d.collector_task_id=a.id WHERE d.id=? AND NOT d.retired AND NOT a.retired""",
            (task.kafka_delivery_id,),
        ).fetchone()
        if binding is None:
            raise ValueError("无有效分发绑定")
        model = binding["model_id"]
    devices = {
        r["id"]: r["point_table_name"]
        for r in db.execute(
            "SELECT id,point_table_name,model_id FROM inst_device_view "
            'WHERE farm_id=? AND "group"=?',
            (farm, row["device_group"]),
        )
        if model is None or r["model_id"] == model
    }
    opts = task.options
    targets = set(opts.target_ids)
    if not devices or not targets or len(targets) != len(opts.target_ids):
        raise ValueError("empty or duplicate evaluation targets")
    if opts.target_scope == "device":
        if not targets <= devices.keys():
            raise ValueError("evaluation device outside delivery")
    elif opts.target_scope == "group":
        if targets != {row["device_group"]}:
            raise ValueError("evaluation group outside delivery")
    elif opts.target_scope != "farm" or targets != {farm}:
        raise ValueError("invalid evaluation farm or target scope")
    if opts.period_zone:
        try:
            ZoneInfo(opts.period_zone)
        except ZoneInfoNotFoundError as exc:
            raise ValueError("unknown evaluation time zone") from exc
    seen: set[tuple[str, str]] = set()
    for binding in opts.signal_bindings:
        key = (binding.device_id, binding.role)
        if (
            not binding.role.strip()
            or key in seen
            or binding.device_id not in devices
            or not binding.period_ms
            or not binding.max_gap_ms
            or (period is not None and (binding.period_ms != period or binding.max_gap_ms < period))
        ):
            raise ValueError("invalid evaluation signal binding")
        seen.add(key)
        matches = db.execute(
            """
            SELECT p.unit FROM pt_table_view p
            WHERE p.table_name=? AND p.business_point_name=?
            AND (? IS NULL OR EXISTS(SELECT 1 FROM pt_point_group g WHERE g.point_name=p.point_name
                AND g.point_set_id=p.point_set_id AND g."group"=?))
        """,
            (
                devices[binding.device_id],
                binding.business_point_id,
                row["point_group"],
                row["point_group"],
            ),
        ).fetchall()
        if len(matches) != 1 or matches[0][0] != binding.unit:
            raise ValueError("evaluation point or unit mismatch")
    if not seen or (
        opts.target_scope == "device" and not targets <= {device for device, _ in seen}
    ):
        raise ValueError("missing evaluation inputs")
    # EE 与 Storage 共用按分发点组冻结的列布局。
    projection = pb.CollectorRuntimeConfig()
    point_tables(
        db,
        [d for d in device_rows(db, farm, {row["device_group"]}) if d["id"] in devices],
        projection.point_tables,
    )
    return ee.DeliverySource(
        delivery_id=task.kafka_delivery_id,
        topic=row["topic"],
        cluster_ref=row["infrastructure_id"] or row["sink_id"],
        device_ids=sorted(devices),
        data_level="business",
        point_table_ids=sorted(
            point_table_identity(delivery_table(t, row["point_group"] or "all"))
            for t in projection.point_tables
        ),
        bootstrap_servers=servers,
    )


def assemble_evaluator(db: sqlite3.Connection, service_id: str) -> ee.EnergyEvaluatorServiceConfig:
    """仅返回该实例任务引用的规则、依据和分发来源。"""
    service = db.execute(
        "SELECT * FROM serv_energy_evaluator_view WHERE id=?", (service_id,)
    ).fetchone()
    if service is None:
        raise LookupError("missing evaluator")
    farm = service["farm_id"]
    result = ee.EnergyEvaluatorServiceConfig(
        service_id=service_id,
        farm_id=farm,
        bind_host=service["bind_host"],
        port=service["port"],
        enabled=bool(service["enabled"]),
    )
    decode_options(result.options, service["options"])
    opt = result.options
    path = PurePosixPath(opt.result_path)
    if (
        not opt.queue_limit
        or not path.is_absolute()
        or ".." in path.parts
        or not path.name
        or "\x00" in opt.result_path
    ):
        raise ValueError("invalid evaluation queue or result path")
    if (
        opt.HasField("energy_manager_id")
        and not db.execute(
            "SELECT 1 FROM serv_energy_manager WHERE id=? AND farm_id=?",
            (opt.energy_manager_id, farm),
        ).fetchone()
    ):
        raise ValueError("invalid evaluation EnergyManager reference")
    if (
        opt.HasField("storage_id")
        and not db.execute(
            "SELECT 1 FROM serv_storage_farm WHERE storage_id=? AND farm_id=?",
            (opt.storage_id, farm),
        ).fetchone()
    ):
        raise ValueError("invalid evaluation Storage reference")
    sources: dict[str, ee.DeliverySource] = {}
    rules: dict[str, ee.Rule] = {}
    bases: dict[str, ee.Basis] = {}
    intervals: dict[tuple[str, ...], list[tuple[int, int]]] = {}
    for row in db.execute(
        "SELECT * FROM task_evaluation_view WHERE service_id=? ORDER BY id", (service_id,)
    ):
        task = result.tasks.add(
            id=row["id"],
            service_id=service_id,
            rule_id=row["rule_id"],
            kafka_delivery_id=row["kafka_delivery_id"],
            enabled=bool(row["enabled"]),
            start_on_boot=bool(row["start_on_boot"]),
        )
        decode_options(task.options, row["options"])
        rule_row = db.execute(
            "SELECT * FROM serv_evaluation_rule_view WHERE id=?", (task.rule_id,)
        ).fetchone()
        if rule_row is None:
            raise ValueError("missing evaluation rule")
        rule = rules[task.rule_id] = _rule(rule_row)
        basis_row = db.execute(
            "SELECT * FROM serv_evaluation_basis_view WHERE id=? AND farm_id=?",
            (rule.basis_id, farm),
        ).fetchone()
        if basis_row is None:
            raise ValueError("missing or cross-farm evaluation basis")
        basis = bases[rule.basis_id] = _basis(basis_row)
        sources[task.kafka_delivery_id] = _source(db, farm, task)
        if task.enabled:
            fields = evaluation_fields(basis, rule, task)
            check_evaluation(fields)
            for target in task.options.target_ids:
                key = (
                    basis.document_key,
                    rule.clause_id,
                    rule.algorithm_id,
                    task.options.target_scope,
                    target,
                )
                spans = intervals.setdefault(key, [])
                register_interval(spans, fields.start, fields.end)
    result.sources.extend(sources[k] for k in sorted(sources))
    result.rules.extend(rules[k] for k in sorted(rules))
    result.bases.extend(bases[k] for k in sorted(bases))
    return result


def validate_evaluations(db: sqlite3.Connection) -> None:
    """独立建档的依据及规则也必须能解码。"""
    for row in db.execute("SELECT * FROM serv_evaluation_basis"):
        _basis(row)
    for row in db.execute("SELECT * FROM serv_evaluation_rule"):
        _rule(row)
    for (service_id,) in db.execute("SELECT id FROM serv_energy_evaluator"):
        assemble_evaluator(db, service_id)
