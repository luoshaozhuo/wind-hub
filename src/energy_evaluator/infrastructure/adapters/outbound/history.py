"""历史评价只读查询业务样本及控制证据，按事件核对身份与覆盖。"""

from collections.abc import Iterator
from contextlib import contextmanager
from copy import copy
from hashlib import sha256
from math import isfinite

import grpc

from contracts import storage_service_pb2 as storage
from contracts import storage_service_pb2_grpc as wire
from core.infrastructure.service_endpoint import validate_service_endpoint
from energy_evaluator.domain.services.response import Sample
from energy_evaluator.infrastructure.adapters.outbound.execution import (
    Dispatch,
    attach_dispatch,
    channel_for_unit,
)
from energy_evaluator.infrastructure.adapters.outbound.ledger import Fact, encode, micros


class History:
    def __init__(self, endpoint: str, token: str, *, control: bool = False) -> None:
        validate_service_endpoint(endpoint)
        if len(token) < 32 or not token.isascii() or not token.isprintable() or " " in token:
            raise ValueError("缺少 Storage 只读身份")
        self.control = control
        self.endpoint = endpoint
        self._metadata = (("authorization", "Bearer " + token),)

        self._stub: wire.StorageServiceStub | None = None

    @contextmanager
    def connected(self) -> Iterator["History"]:
        """派生本进程独享的查询会话，原描述符不携带连接，可用于 spawn。"""
        with grpc.insecure_channel(self.endpoint, options=(("grpc.enable_retries", 0),)) as channel:
            reader = copy(self)
            reader._stub = wire.StorageServiceStub(channel)
            yield reader

    @contextmanager
    def _connection(self) -> Iterator[wire.StorageServiceStub]:
        if self._stub is not None:
            yield self._stub
            return
        with self.connected() as reader:
            assert reader._stub is not None
            yield reader._stub

    def samples(
        self, selector: storage.StorageFilter, signals: dict[str, tuple[str, str, str]]
    ) -> Iterator[tuple[Sample, str]]:
        if {v[2] for v in signals.values()} != {"target", "actual", "wind"}:
            raise ValueError("跟踪回放信号不完整")
        for at, values, ref in self.measurements(selector, signals):
            yield Sample(at, values["target"], values["actual"], values["wind"]), ref

    def measurements(
        self, selector: storage.StorageFilter, signals: dict[str, tuple[str, str, str]]
    ) -> Iterator[tuple[int, dict[str, float | None], str]]:
        """固定单机、点表、点集和半开范围，拒绝版本漂移或伪造终页。"""
        if (
            not selector.HasField("start_time")
            or not selector.HasField("end_time")
            or selector.start_time.ToNanoseconds() >= selector.end_time.ToNanoseconds()
            or len(selector.point_ids) != len(signals)
            or selector.data_level != storage.STORAGE_DATA_LEVEL_BUSINESS
            or len(selector.device_ids) != 1
            or not selector.wind_farm_id
            or not selector.point_table_id
            or set(selector.point_ids) != signals.keys()
            or not signals
            or len({v[2] for v in signals.values()}) != len(signals)
        ):
            raise ValueError("历史查询范围无效")
        left, right = micros(selector.start_time), micros(selector.end_time)
        request = storage.QuerySamplesRequest(filter=selector, page_size=200)
        seen: set[str] = set()
        fingerprint = ""
        previous = left - 1
        with self._connection() as stub:
            while True:
                page = stub.QuerySamples(request, metadata=self._metadata, timeout=10)
                if page.complete == bool(page.next_page_token) or page.next_page_token in seen:
                    raise ValueError("历史分页不完整或游标重复")
                if not page.complete and not any(group.rows for group in page.groups):
                    raise ValueError("历史游标没有推进样本")
                for group in page.groups:
                    if (
                        group.wind_farm_id != selector.wind_farm_id
                        or group.device_id != selector.device_ids[0]
                        or group.device_type != selector.device_type
                        or group.point_table_id != selector.point_table_id
                        or group.data_level != selector.data_level
                        or not group.schema_fingerprint
                        or (fingerprint and fingerprint != group.schema_fingerprint)
                    ):
                        raise ValueError("历史测量身份不匹配")
                    fingerprint = group.schema_fingerprint
                    if (
                        len(group.columns) != len(signals)
                        or {c.point_id for c in group.columns} != signals.keys()
                    ):
                        raise ValueError("历史点表不完整")
                    roles = []
                    for col in group.columns:
                        point, unit, role = signals[col.point_id]
                        if (col.business_point_id, col.unit) != (point, unit):
                            raise ValueError("历史测量单位或业务点改变")
                        roles.append(role)
                    header = storage.StorageGroup()
                    header.CopyFrom(group)
                    header.ClearField("rows")
                    prefix = encode(header)
                    for row in group.rows:
                        at = micros(row.sample_time)
                        if (
                            not row.HasField("sample_time")
                            or not previous < at < right
                            or len(row.values) != len(roles)
                            or len(row.quality) != (len(roles) + 3) // 4
                            or (len(roles) % 4 and row.quality[-1] >> (2 * (len(roles) % 4)))
                        ):
                            raise ValueError("历史行顺序、范围或质量位图无效")
                        previous = at
                        values: dict[str, float | None] = {}
                        for i, role in enumerate(roles):
                            value = row.values[i]
                            kind = value.WhichOneof("value")
                            quality = (row.quality[i // 4] >> (2 * (i % 4))) & 3
                            if quality == 1 and kind in {"value_i64", "value_u64", "value_f64"}:
                                reading = float(getattr(value, kind))
                                values[role] = reading if isfinite(reading) else None
                            else:
                                values[role] = None
                        yield (
                            at,
                            values,
                            "storage:" + sha256(prefix + encode(row)).hexdigest(),
                        )
                if page.complete:
                    return
                request.page_token = page.next_page_token
                seen.add(request.page_token)

    def attach_control(
        self, fact: Fact, revision: str, start_us: int, previous_us: int | None
    ) -> None:
        """在历史子进程内核验同一风场、对象、指令及分发区间的归档。"""
        summary = fact.detail.summary
        if not self.control or summary.event_type != "tracking" or summary.target_scope != "DEVICE":
            return
        target = next(
            b
            for b in fact.snapshot.task.options.signal_bindings
            if b.device_id == summary.target_id and b.role == "target"
        )
        at = summary.window.start.ToNanoseconds()
        if previous_us is None or previous_us * 1000 >= at:
            attach_dispatch(fact, [])
            return
        previous_ns = previous_us * 1000
        query = storage.TraceQuery(
            farm_id=summary.key.farm_id,
            device_id=summary.target_id,
            from_ns=max(0, min(start_us * 1000, previous_ns)),
            to_ns=summary.window.end.ToNanoseconds() + 1,
            limit=500,
        )
        records: list[storage.ControlRecord] = []
        with self._connection() as stub:
            seen: set[str] = set()
            while True:
                page = stub.QueryControl(query, metadata=self._metadata, timeout=10)
                if page.gaps:
                    attach_dispatch(fact, [])
                    return
                for row in page.records:
                    if row.farm_id != query.farm_id or row.device_id != query.device_id:
                        raise ValueError("控制证据越界")
                    if row.stage in {"dispatch", "output"}:
                        if len(records) >= 4096:
                            raise ValueError("历史控制证据超限，请缩短范围")
                        if (
                            not query.from_ns <= row.source_ns < query.to_ns
                            or not row.instance_id
                            or not row.seq
                        ):
                            raise ValueError("控制证据缺少来源或时间越界")
                        records.append(row)
                if not page.next_cursor:
                    break
                if not page.records or page.next_cursor in seen or len(seen) >= 63:
                    raise ValueError("控制证据分页不完整")
                query.cursor = page.next_cursor
                seen.add(page.next_cursor)
            query.ClearField("cursor")
            candidates = match_dispatch(records, revision, target.unit, at, previous_ns)
            if len(candidates) == 1:
                candidate = candidates[0]
                query.signal_id = next(
                    r.signal_id
                    for r in records
                    if r.stage == "output"
                    and r.command_id == candidate.command
                    and r.request_id == candidate.request
                )
                coverage = stub.QueryCoverage(query, metadata=self._metadata, timeout=10)
                if coverage.next_cursor or not any(
                    c.config_hash == revision
                    and c.signal_id == query.signal_id
                    and c.good
                    and not c.bad
                    and not c.duplicates
                    and not c.gaps
                    and c.HasField("first_ns")
                    and c.first_ns <= candidate.submitted <= c.last_ns
                    for c in coverage.items
                ):
                    candidates = []
            attach_dispatch(fact, candidates)


def match_dispatch(
    rows: list[storage.ControlRecord], revision: str, unit: str, at: int, previous_ns: int
) -> list[Dispatch]:
    """仅唯一、已确认、有同一请求及命令关联的记录可以承载试验归属。"""
    channel = channel_for_unit(unit)
    if channel is None:
        return []
    matches = []
    for sent in rows:
        if sent.stage != "dispatch" or not previous_ns < sent.source_ns <= at:
            continue
        if not sent.request_id or not sent.command_id or not sent.signal_id:
            return []
        linked = [
            r
            for r in rows
            if (r.command_id, r.request_id, r.signal_id)
            == (sent.command_id, sent.request_id, sent.signal_id)
        ]
        outputs = [r for r in linked if r.stage == "output"]
        if len(outputs) != 1:
            return []
        output = outputs[0]
        if channel_for_unit(output.unit) != channel:
            continue
        if (
            any(r.config_hash != revision or r.device_id != output.device_id for r in linked)
            or sum(r.stage == "dispatch" for r in linked) != 1
            or any(
                (r.cycle_id and r.cycle_id != output.cycle_id)
                or (r.trial_id and r.trial_id != output.trial_id)
                or (r.round_no and r.round_no != output.round_no)
                for r in linked
            )
            or not output.cycle_id
            or output.source_ns > sent.source_ns
            or any(r.quality != "GOOD" for r in linked)
        ):
            return []
        matches.append(
            Dispatch(
                revision,
                output.device_id,
                channel,
                output.cycle_id,
                sent.request_id,
                sent.command_id,
                output.source_ns,
                sent.source_ns,
                output.trial_id,
                output.round_no,
                True,
            )
        )
    return matches


def business_filter(
    farm: str,
    device_id: str,
    device_type: str,
    table_id: str,
    points: list[str],
    first: int,
    last: int,
) -> storage.StorageFilter:
    selector = storage.StorageFilter(
        wind_farm_id=farm,
        device_ids=[device_id],
        device_type=device_type,
        point_table_id=table_id,
        point_ids=points,
        data_level=storage.STORAGE_DATA_LEVEL_BUSINESS,
    )
    selector.start_time.FromMicroseconds(first)
    selector.end_time.FromMicroseconds(last + 1)
    return selector
