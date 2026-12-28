"""按受信对象授权查询已封存事实，游标随授权、过滤和结果快照失效。"""

import hmac
import json
import secrets

from contracts import energy_evaluator_pb2 as rpc
from energy_evaluator.application.use_cases.access import Grant
from energy_evaluator.application.use_cases.results import VERDICTS
from energy_evaluator.domain.services.statistics import Statistics
from energy_evaluator.infrastructure.adapters.outbound.ledger import (
    ConflictError,
    Ledger,
    digest,
    encode,
    micros,
)


def authorized_window(grant: Grant, scope: rpc.Scope) -> tuple[int, int]:
    grant.require(scope.farm_id, scope.target_scope, list(scope.target_ids))
    window = scope.window
    left, right = micros(window.start), micros(window.end)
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
            str(
                self.ledger.db.execute("SELECT count(*),max(computed_at) FROM ee_event").fetchone()[
                    :
                ]
            ),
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
        start, end = authorized_window(grant, scope)
        args: list[object] = [
            scope.farm_id,
            scope.target_scope,
            start,
            end,
            json.dumps(list(scope.target_ids)),
        ]
        where = """ FROM ee_event e
          WHERE e.farm_id=? AND e.target_scope=? AND e.start_us>=? AND e.start_us<?
          AND e.object_id IN (SELECT value FROM json_each(?))"""
        if batch:
            where += " AND e.batch_id=?"
            args.append(batch)
        return where, args

    @staticmethod
    def _effective() -> str:
        return "e.original"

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
            if query.coverage_only:
                if query.batch_id or query.trial_id or query.verdicts:
                    raise ValueError("覆盖查询不接受事件过滤条件")
                coverage = """ FROM ee_coverage WHERE farm=? AND scope=? AND last>? AND first<?
 AND target IN (SELECT value FROM json_each(?))"""
                snapshot = digest(
                    grant.actor,
                    grant.farm,
                    json.dumps(sorted(grant.targets)),
                    str(
                        self.ledger.db.execute(
                            "SELECT count(*),min(first),max(first)" + coverage, args
                        ).fetchone()[:]
                    ),
                )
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
            if query.coverage_only:
                total = db.execute("SELECT count(*)" + coverage, args).fetchone()[0]
                page = rpc.EventPage(snapshot=snapshot, total=total)
                for entry in db.execute(
                    "SELECT *"
                    + coverage
                    + " ORDER BY first DESC,task,target,binding_hash LIMIT ? OFFSET ?",
                    [*args, size, offset],
                ):
                    seg = page.segments.add(
                        task_id=entry["task"],
                        target_id=entry["target"],
                        status=entry["status"],
                        samples=entry["samples"],
                        revision=entry["revision"],
                        reason=entry["reason"],
                        pending_count=entry["pending"],
                        algorithm=entry["algorithm"],
                        violation_seconds=entry["violation"],
                        energy_kwh=entry["energy"],
                    )
                    if entry["events"] is not None:
                        seg.event_count = entry["events"]
                    seg.checked_at.FromMicroseconds(entry["checked"])
                    seg.window.start.FromMicroseconds(entry["first"])
                    seg.window.end.FromMicroseconds(entry["last"])
                if offset + size < total:
                    page.next_page_token = self._token(query, snapshot, offset + size)
                return page
            total, first, last = db.execute(
                "SELECT count(*),min(e.start_us),max(e.end_us)" + where, args
            ).fetchone()
            page = rpc.EventPage(snapshot=snapshot, total=total)
            if total:
                page.coverage.start.FromMicroseconds(first)
                page.coverage.end.FromMicroseconds(last)
            rows = db.execute(
                "SELECT e.id" + where + " ORDER BY e.start_us,e.id LIMIT ? OFFSET ?",
                [*args, size, offset],
            )
            for row in rows:
                page.items.add().CopyFrom(self.ledger.detail(grant.farm, row[0]).summary)
            if offset + size < total:
                page.next_page_token = self._token(query, snapshot, offset + size)
            return page

    def statistics(self, query: rpc.StatisticsQuery, grant: Grant) -> rpc.Statistics:
        """统计事件数口径，按原始分子分母累计，零分母不生成比率。"""
        stats = Statistics(query.metrics, query.group_by)
        where, args = self._filter(query.scope, grant, query.batch_id)
        sql = (
            "SELECT e.id,e.start_us,e.end_us,e.object_id,e.batch_id,e.rule_id,"
            "e.algorithm_id,e.result,"
            + self._effective()
            + " AS verdict"
            + where
            + " ORDER BY e.start_us"
        )
        with self.ledger.lock:
            result = rpc.Statistics(snapshot=self._snapshot(grant))
            for row in self.ledger.db.execute(sql, args):
                rule = row["rule_id"]
                if query.rule_id and query.rule_id != rule:
                    continue
                data = json.loads(row["result"])
                pieces = [(a, b, x, y, meter) for a, b, _, x, y, meter in data["intervals"]]
                summary = self.ledger.detail(grant.farm, row["id"]).summary
                values = {m.name: (m.value, m.unit) for m in summary.metrics if m.HasField("value")}
                stats.observe(
                    row["object_id"],
                    row["start_us"],
                    row["end_us"],
                    row["batch_id"],
                    row["verdict"],
                    rule,
                    row["algorithm_id"],
                    data["boundary"],
                    pieces if stats.needs_intervals(row["algorithm_id"]) else (),
                    values if stats.totals else {},
                )
        stats.finish()
        for group, (passed, total, incomplete, exempt) in sorted(stats.counts.items()):
            item = result.buckets.add(
                group_key=group,
                window=query.scope.window,
                numerator=passed,
                denominator=total,
                unit="event",
                incomplete=incomplete,
                exempt=exempt,
            )
            if group in stats.spans:
                item.window.start.FromMicroseconds(stats.spans[group][0])
                item.window.end.FromMicroseconds(stats.spans[group][1])
            for name in sorted(stats.requested - {"pass_rate"}):
                measurement = item.metrics.add(name=name, unit=stats.units[name])
                measurement.observed_at.CopyFrom(item.window.end)
                if (group, name) in stats.missing or (group, name) not in stats.sums:
                    measurement.quality, measurement.reason = "unavailable", "MISSING_EVIDENCE"
                else:
                    measurement.quality = "good" if name == "duration_s" else "estimated"
                    measurement.value = stats.sums[group, name]
            if "pass_rate" not in stats.requested:
                continue
            metric = item.metrics.add(name="pass_rate", unit="1")
            metric.observed_at.CopyFrom(item.window.end)
            if (rate := stats.rate(passed, total)) is not None:
                metric.value = rate
                metric.quality = "good"
            else:
                metric.reason = "ZERO_DENOMINATOR"
                metric.quality = "unavailable"
        return result
