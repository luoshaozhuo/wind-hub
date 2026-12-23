"""历史评价只读查询业务样本，分页期间锁定同一物理口径。"""

from collections.abc import Iterator
from hashlib import sha256
from math import isfinite

import grpc

from contracts import storage_service_pb2 as storage
from contracts import storage_service_pb2_grpc as wire
from core.infrastructure.service_endpoint import validate_service_endpoint
from energy_evaluator.domain.services.response import Sample
from energy_evaluator.infrastructure.adapters.outbound.ledger import encode, micros


class History:
    def __init__(self, endpoint: str, token: str) -> None:
        validate_service_endpoint(endpoint)
        if len(token) < 32 or not token.isascii() or not token.isprintable() or " " in token:
            raise ValueError("缺少 Storage 只读身份")
        self.endpoint = endpoint
        self._metadata = (("authorization", "Bearer " + token),)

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
        with grpc.insecure_channel(self.endpoint, options=(("grpc.enable_retries", 0),)) as channel:
            stub = wire.StorageServiceStub(channel)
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
