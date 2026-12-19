"""按受信对象授权查询已封存事实，游标随授权、过滤和结果快照失效。"""

import hmac
import json
import secrets
from collections import defaultdict
from dataclasses import dataclass

from contracts import energy_evaluator_config_pb2 as cfg
from contracts import energy_evaluator_pb2 as rpc
from energy_evaluator.infrastructure.adapters.outbound.ledger import (
    VERDICTS,
    ConflictError,
    Ledger,
    digest,
    encode,
    ms,
)


@dataclass(frozen=True)
class Grant:
    """由认证层提供，权限显式绑定对象层级和 ID。"""

    actor: str
    farm: str
    targets: frozenset[tuple[str, str]]

    def require(self, farm: str, level: str, targets: list[str]) -> None:
        if (
            not self.actor.strip()
            or not farm
            or farm != self.farm
            or not targets
            or level not in {"FARM", "GROUP", "DEVICE"}
            or any(not value.strip() or (level, value) not in self.targets for value in targets)
        ):
            raise PermissionError("请求超出授权范围")

    def window(self, scope: rpc.Scope) -> tuple[int, int]:
        self.require(scope.farm_id, scope.target_scope, list(scope.target_ids))
        window = scope.window
        left, right = ms(window.start), ms(window.end)
        if (
            not window.HasField("start")
            or not window.HasField("end")
            or left >= right
            or len(set(scope.target_ids)) != len(scope.target_ids)
        ):
            raise ValueError("无效查询范围")
        return left, right


class Queries:
    """查询与写入共用库锁，分页期间库有变化则拒绝续页。"""

    def __init__(self, ledger: Ledger) -> None:
        self.ledger = ledger
        self._secret = secrets.token_bytes(32)

    def _snapshot(self, grant: Grant) -> str:
        return digest(
            grant.actor,
            grant.farm,
            json.dumps(sorted(grant.targets)),
            str(self.ledger.db.execute("SELECT max(rowid) FROM ee_event").fetchone()[0]),
            str(self.ledger.db.execute("SELECT max(rowid) FROM ee_review").fetchone()[0]),
        )

    def _token(self, query: rpc.EventQuery, snapshot: str, offset: int) -> str:
        filters = rpc.EventQuery()
        filters.CopyFrom(query)
        filters.ClearField("page_token")
        payload = f"{offset}.{snapshot}".encode() + encode(filters)
        return f"{offset}." + hmac.digest(self._secret, payload, "sha256").hex()

    def detail(self, key: rpc.EventKey, grant: Grant) -> rpc.EventDetail:
        with self.ledger.lock:
            row = self.ledger.db.execute(
                "SELECT target_scope,object_id FROM ee_event WHERE farm_id=? AND id=?",
                (key.farm_id, key.result_id),
            ).fetchone()
            if not row:
                raise PermissionError("结果不可见")
            grant.require(key.farm_id, row[0], [row[1]])
            return self.ledger.detail(key.farm_id, key.result_id)

    @staticmethod
    def _filter(scope: rpc.Scope, grant: Grant, batch: str) -> tuple[str, list[object]]:
        start, end = grant.window(scope)
        args: list[object] = [
            scope.farm_id,
            scope.target_scope,
            start,
            end,
            json.dumps(list(scope.target_ids)),
        ]
        where = """ FROM ee_event e JOIN ee_rule r ON r.id=e.rule_id
          WHERE e.farm_id=? AND e.target_scope=? AND e.start_ms>=? AND e.start_ms<?
          AND e.object_id IN (SELECT value FROM json_each(?))"""
        if batch:
            where += " AND e.batch_id=?"
            args.append(batch)
        else:
            where += " AND EXISTS (SELECT 1 FROM ee_selection s WHERE s.result_id=e.id)"
        return where, args

    @staticmethod
    def _effective() -> str:
        return """COALESCE((SELECT decision FROM ee_review v WHERE v.event_id=e.id
            ORDER BY v.rowid DESC LIMIT 1),e.original)"""

    def page(self, query: rpc.EventQuery, grant: Grant) -> rpc.EventPage:
        size = query.page_size if query.HasField("page_size") else 100
        if (
            not 1 <= size <= 500
            or not set(query.verdicts) <= VERDICTS
            or (query.HasField("batch_id") and not query.batch_id.strip())
            or (query.HasField("trial_id") and not query.trial_id.strip())
        ):
            raise ValueError("分页或过滤条件无效")
        where, args = self._filter(query.scope, grant, query.batch_id)
        if query.trial_id:
            where += " AND e.trial_id=?"
            args.append(query.trial_id)
        if query.verdicts:
            where += " AND " + self._effective() + " IN (SELECT value FROM json_each(?))"
            args.append(json.dumps(list(query.verdicts)))
        with self.ledger.lock:
            snapshot = self._snapshot(grant)
            offset = 0
            if query.page_token:
                head = query.page_token.partition(".")[0]
                if (
                    not head.isascii()
                    or not head.isdigit()
                    or len(head) > 19
                    or not hmac.compare_digest(
                        query.page_token.encode(), self._token(query, snapshot, int(head)).encode()
                    )
                ):
                    raise ConflictError("游标失效，请重新查询")
                offset = int(head)
            db = self.ledger.db
            total, first, last = db.execute(
                "SELECT count(*),min(e.start_ms),max(e.end_ms)" + where, args
            ).fetchone()
            page = rpc.EventPage(snapshot=snapshot, total=total)
            if total:
                page.coverage.start.FromMilliseconds(first)
                page.coverage.end.FromMilliseconds(last)
            rows = db.execute(
                "SELECT e.id" + where + " ORDER BY e.start_ms,e.id LIMIT ? OFFSET ?",
                [*args, size, offset],
            )
            for row in rows:
                page.items.add().CopyFrom(self.ledger.detail(grant.farm, row[0]).summary)
            if offset + size < total:
                page.next_page_token = self._token(query, snapshot, offset + size)
            return page

    def statistics(self, query: rpc.StatisticsQuery, grant: Grant) -> rpc.Statistics:
        """统计事件数口径，按原始分子分母累计，零分母不生成比率。"""
        units = {
            "violation_energy_kwh": "kWh",
            "duration_s": "s",
            "actual_energy_kwh": "kWh",
            "positive_deviation_kwh": "kWh",
            "negative_deviation_kwh": "kWh",
            "above_band_kwh": "kWh",
            "below_band_kwh": "kWh",
            "assessed_energy_kwh": "kWh",
        }
        requested = set(query.metrics) or {"pass_rate"}
        if query.group_by not in {"OBJECT", "RULE", "BATCH", "PERIOD", "ALL"} or (
            requested - units.keys() - {"pass_rate"}
        ):
            raise ValueError("不支持的统计口径")
        where, args = self._filter(query.scope, grant, query.batch_id)
        sql = (
            "SELECT e.id,e.start_ms,e.end_ms,e.object_id,e.batch_id,r.rule,"
            + self._effective()
            + " AS verdict"
            + where
            + " ORDER BY e.start_ms"
        )
        ends: dict[tuple[str, str], int] = {}
        sums: dict[tuple[str, str], float] = defaultdict(float)
        missing: set[tuple[str, str]] = set()
        spans: dict[str, tuple[int, int]] = {}
        intervals: dict[tuple[str, str, str], list[tuple[int, int, float, float, str]]] = (
            defaultdict(list)
        )
        totals = requested - {"pass_rate", "duration_s", "violation_energy_kwh"}
        counts: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0, 0])
        with self.ledger.lock:
            result = rpc.Statistics(snapshot=self._snapshot(grant))
            for row in self.ledger.db.execute(sql, args):
                definition = cfg.Rule.FromString(row["rule"])
                rule = definition.id
                if query.rule_id and query.rule_id != rule:
                    continue
                key = {
                    "OBJECT": row["object_id"],
                    "RULE": rule,
                    "BATCH": row["batch_id"],
                    "ALL": "ALL",
                    "PERIOD": f"{row['start_ms']}/{row['end_ms']}",
                }[query.group_by]
                if query.group_by == "PERIOD":
                    spans[key] = (row["start_ms"], row["end_ms"])
                bucket = counts[key]
                if (
                    requested & {"duration_s", "violation_energy_kwh"}
                    and definition.algorithm_id == "continuous"
                ):
                    boundary = definition.options.settlement.boundary
                    identity = (key, row["object_id"], boundary)
                    pieces = intervals[identity]
                    for a, b, raw in self.ledger.db.execute(
                        "SELECT start_ms,end_ms,reason FROM ee_interval "
                        "WHERE event_id=? AND kind='violation'",
                        (row["id"],),
                    ):
                        evidence = json.loads(raw)
                        pieces.append(
                            (a, b, evidence["first"], evidence["last"], evidence["meter"])
                        )
                    if row["verdict"] == "INCOMPLETE":
                        missing.add((key, "violation_energy_kwh"))
                if totals:
                    metering_key = (key, row["object_id"])
                    if ends.get(metering_key, row["start_ms"]) > row["start_ms"]:
                        for name in totals:
                            missing.add((key, name))
                    ends[metering_key] = row["end_ms"]
                    values = {
                        name: (value, unit)
                        for name, value, unit in self.ledger.db.execute(
                            "SELECT name,value,unit FROM ee_metric "
                            "WHERE event_id=? AND kind='metric'",
                            (row["id"],),
                        )
                    }
                    for name in totals:
                        value, unit = values.get(name, (None, ""))
                        if value is None or unit != units[name]:
                            missing.add((key, name))
                        else:
                            sums[key, name] += value
                verdict = row["verdict"]
                bucket[0] += int(verdict == "PASS")
                bucket[1] += int(verdict in {"PASS", "FAIL"})
                bucket[2] += int(verdict == "INCOMPLETE")
                bucket[3] += int(verdict == "EXEMPT")
        for (group, _, _), pieces in intervals.items():
            stop = None
            duration = 0
            energy = 0.0
            last_kwh = 0.0
            previous_meter = ""
            for a, b, first_kwh, end_kwh, meter in sorted(pieces):
                if stop is None or a >= stop:
                    duration += b - a
                    energy += end_kwh - first_kwh
                else:
                    if previous_meter != meter:
                        missing.add((group, "violation_energy_kwh"))
                    if b <= stop:
                        continue
                    duration += b - stop
                    energy += end_kwh - last_kwh
                stop, last_kwh, previous_meter = b, end_kwh, meter
            sums[group, "duration_s"] += duration / 1000
            sums[group, "violation_energy_kwh"] += energy
        for group, (passed, total, incomplete, exempt) in sorted(counts.items()):
            item = result.buckets.add(
                group_key=group,
                window=query.scope.window,
                numerator=passed,
                denominator=total,
                unit="event",
                incomplete=incomplete,
                exempt=exempt,
            )
            if group in spans:
                item.window.start.FromMilliseconds(spans[group][0])
                item.window.end.FromMilliseconds(spans[group][1])
            for name in sorted(requested - {"pass_rate"}):
                measurement = item.metrics.add(name=name, unit=units[name])
                measurement.observed_at.CopyFrom(item.window.end)
                if (group, name) in missing or (group, name) not in sums:
                    measurement.quality, measurement.reason = "unavailable", "MISSING_EVIDENCE"
                else:
                    measurement.quality = "good" if name == "duration_s" else "estimated"
                    measurement.value = sums[group, name]
            if "pass_rate" not in requested:
                continue
            metric = item.metrics.add(name="pass_rate", unit="1")
            metric.observed_at.CopyFrom(item.window.end)
            if total:
                metric.value = passed / total
                metric.quality = "good"
            else:
                metric.reason = "ZERO_DENOMINATOR"
                metric.quality = "unavailable"
        return result
