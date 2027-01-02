"""One physical generation reconciled against three actual, independent consumers.

The test never treats Kafka acknowledgement as proof of TDengine persistence.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import socket
import sqlite3
import struct
import subprocess
import time
from contextlib import closing
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from pathlib import Path
from typing import Any
from urllib.request import Request, urlopen

import grpc
import pytest
from google.protobuf.json_format import MessageToDict
from google.protobuf.timestamp_pb2 import Timestamp

from contracts import data_generator_pb2 as dg
from contracts import data_generator_pb2_grpc as dg_rpc
from contracts import storage_service_pb2 as storage
from contracts import storage_service_pb2_grpc as storage_rpc
from contracts.configuration_pb2 import FrozenDelivery
from contracts.redis_frame import Selection, physical, project, reference
from core.configuration.redis_layout import ReadLayouts
from storage_service.domain.quality_bitmap import PointQuality, unpack_quality_bitmap
from tests.e2e.conftest import docker_inspect, require_token

pytestmark = [
    pytest.mark.e2e,
    pytest.mark.real_service,
    pytest.mark.docker,
    pytest.mark.slow,
]


def _timestamp(value: object) -> datetime:
    if isinstance(value, datetime):
        assert value.tzinfo is not None
        return value.astimezone(UTC)
    if isinstance(value, int | float):
        scalar = float(value)
        if scalar > 1e14:
            scalar /= 1_000_000
        elif scalar > 1e11:
            scalar /= 1_000
        return datetime.fromtimestamp(scalar, UTC)
    assert isinstance(value, str) and value
    result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    assert result.tzinfo is not None
    return result.astimezone(UTC)


def _sample(
    value: object, timestamp: object, quality: object, *, device_id: str, point_id: str
) -> dict[str, Any]:
    assert type(value) is int or type(value) is float, value
    assert math.isfinite(float(value))
    assert quality in ("GOOD", "good", 1, "1"), (device_id, point_id, timestamp, quality)
    assert isinstance(device_id, str) and device_id
    assert isinstance(point_id, str) and point_id
    return {
        "device_id": device_id,
        "point_id": point_id,
        "value": float(value),
        "time": _timestamp(timestamp),
        "quality": "GOOD",
    }


def _metadata(name: str) -> tuple[tuple[str, str], ...]:
    return (("authorization", f"Bearer {require_token(name)}"),)


def _sql(query: str) -> str:
    stripped = query.strip()
    assert stripped.upper().startswith("SELECT "), "only read-only SELECT is permitted"
    assert ";" not in stripped and "--" not in stripped and "/*" not in stripped
    assert "..." not in stripped, "replace the manifest's placeholder SQL"
    return stripped


def _binary(value: Any) -> bytes:
    if isinstance(value, str):
        return bytes.fromhex(value.removeprefix("\\x").removeprefix("0x"))
    return bytes(value)


def _modbus_float(value: Any) -> float:
    """隔离夹具 WTG_SIM01 的两个大端输入寄存器。"""
    (number,) = struct.unpack(">f", _binary(value))
    assert math.isfinite(number)
    return float(number)


def _tdengine_rows(config: dict[str, Any], *, capture: Path | None = None) -> list[list[Any]]:
    endpoint = os.environ[config["url_env"]]
    secret = os.environ[config["auth_env"]]
    assert endpoint.startswith(("http://127.0.0.1:", "http://localhost:"))
    request = Request(
        endpoint,
        data=_sql(config["sql"]).encode("utf-8"),
        method="POST",
        headers={
            "Authorization": f"Basic {secret}",
            "Content-Type": "text/plain",
        },
    )
    with urlopen(request, timeout=20) as response:
        payload = json.loads(response.read())
    if capture is not None:
        capture.write_text(
            json.dumps({"sql": config["sql"], "response": payload}), encoding="utf-8"
        )
    assert payload.get("status") == "succ" or payload.get("code") == 0, payload
    rows = payload["data"]
    assert isinstance(rows, list)
    return rows


def _tdengine(
    config: dict[str, Any],
    *,
    capture: Path | None = None,
    include_invalid: bool = False,
    since: datetime | None = None,
) -> list[dict[str, Any]]:
    rows = _tdengine_rows(config, capture=capture)
    assert all(
        len(row) == 5 for row in rows
    ), "TDengine SQL must return device/point/time/value/quality"
    index = int(config["quality_point_index"])
    out = []
    for row in rows:
        if since is not None and _timestamp(row[2]) < since:
            continue
        bitmap = _binary(row[4])
        quality = (bitmap[index // 4] >> (2 * (index % 4))) & 0b11
        if include_invalid and quality != PointQuality.GOOD:
            out.append(
                {
                    "time": _timestamp(row[2]),
                    "device_id": row[0],
                    "point_id": row[1],
                    "quality": PointQuality(quality).name,
                    "value": None,
                }
            )
        if quality == PointQuality.NOT_COLLECTED:
            assert row[3] is None, "TDengine NOT_COLLECTED must not contain a value"
            continue
        if quality != PointQuality.GOOD:
            continue
        reading = _modbus_float(row[3]) if config.get("raw_modbus_float") else row[3]
        out.append(_sample(reading, row[2], "GOOD", device_id=row[0], point_id=row[1]))
    return out


class _DcemsWindow:
    """单场固定下界，只允许准备阶段出现明确的无效测量。"""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.started = time.monotonic()
        self.last_invalid: datetime | None = None
        self.seen: set[tuple[datetime, str]] = set()
        self.confirmed: datetime | None = None
        self.first_good: datetime | None = None

    def observe_query(self, started: datetime, finished: datetime, rows: list[list[str]]) -> None:
        """连续保留查询边界和源时标，区分采样间距与批量可见，不推定内部提交时刻。"""
        times = sorted({_timestamp(row[2]) for row in rows})
        newest = times[-1] if times else None
        record = {
            "query_started": started.isoformat(),
            "query_finished": finished.isoformat(),
            "rows": len(rows),
            "newest": newest.isoformat() if newest else None,
            "age_s": (finished - newest).total_seconds() if newest else None,
            "source_times": [stamp.isoformat() for stamp in times],
        }
        with self.path.with_suffix(".queries.jsonl").open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(record) + "\n")

    def record(self, instant: datetime, state: str) -> None:
        if state == "GOOD" and self.first_good is not None:
            return
        marker = instant, state
        if marker in self.seen:
            return
        self.seen.add(marker)
        if state == "GOOD":
            self.first_good = instant
        with self.path.open("a", encoding="utf-8") as stream:
            stream.write(
                json.dumps(
                    {
                        "time": instant.isoformat(),
                        "state": state,
                        "elapsed_s": time.monotonic() - self.started,
                    }
                )
                + "\n"
            )
        if state == "GOOD":
            return
        if self.confirmed is not None and instant >= self.confirmed:
            raise AssertionError(f"DCEMS lost quality after recovery: {instant} {state}")
        self.last_invalid = max(self.last_invalid or instant, instant)


def _dcems(
    config: dict[str, Any], *, since: datetime, transition: _DcemsWindow | None = None
) -> list[dict[str, Any]]:
    docker_inspect(config["db_container"], config["compose_project"])
    password_env = config["db_password_env"]
    assert password_env.startswith(("WIND_HUB_D12_", "WIND_HUB_INT_"))
    password = os.environ.get(password_env, "")
    assert password, "BLOCKED: missing isolated DCEMS database credential"
    environment = {
        **os.environ,
        "PGPASSWORD": password,
        "PGOPTIONS": "-c default_transaction_read_only=on",
    }
    started = datetime.now(UTC)
    result = subprocess.run(
        [
            "docker",
            "exec",
            "-e",
            "PGPASSWORD",
            "-e",
            "PGOPTIONS",
            config["db_container"],
            "psql",
            "-X",
            "-A",
            "-t",
            "-F",
            "\t",
            "-U",
            os.environ[config["user_env"]],
            "-d",
            config["database"],
            "-c",
            _sql(config["sql"]),
        ],
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
        env=environment,
    )
    finished = datetime.now(UTC)
    rows = [line.split("\t") for line in result.stdout.splitlines() if line]
    assert all(
        len(row) == 5 for row in rows
    ), "DCEMS SQL must return device/point/time/value/quality"
    # 厂商查询可能包含上一代或启动前的空值。先按源时标划界，再校验本场数据。
    rows = [row for row in rows if _timestamp(row[2]) >= since]
    assert all(
        row[0] == config["device_id"] and row[1] == config["measurement_point_id"] for row in rows
    ), "DCEMS industrial device/point identity mismatch"
    if transition is not None:
        transition.observe_query(started, finished, rows)
    samples = []
    for device, point, stamp, raw, quality in rows:
        instant = _timestamp(stamp)
        missing = raw.strip().upper() in {"", "NULL", r"\N"}
        status = quality.strip().upper()
        assert status in {
            "GOOD",
            "1",
            "BAD",
            "0",
            "UNCERTAIN",
            "NOT_COLLECTED",
            "",
            "NULL",
            r"\N",
        }, (device, point, stamp, quality)
        if missing or status not in {"GOOD", "1"}:
            reason = f"NULL/{status}" if missing else status or "NULL_QUALITY"
            if transition is None:
                if missing:
                    raise ValueError((device, point, stamp, reason))
                raise AssertionError((device, point, stamp, reason))
            transition.record(instant, reason)
            continue
        sample = _sample(
            float(raw),
            instant,
            quality,
            device_id=config["source_device_id"],
            point_id=config["source_point_id"],
        )
        samples.append(sample)
        if transition is not None:
            transition.record(instant, "GOOD")
    if transition is not None and transition.last_invalid is not None:
        cutoff = transition.last_invalid
        samples = [row for row in samples if row["time"] > cutoff]
    return samples


def _sync_redis_get(host: str, port: int, key: str, db: int = 0) -> bytes | None:
    """最小同步 RESP2 GET（测试边界独立实现，不引入第三方依赖）。"""
    request = f"*2\r\n$3\r\nGET\r\n${len(key.encode())}\r\n{key}\r\n".encode()
    with socket.create_connection((host, port), timeout=5) as sock:
        if db:
            assert type(db) is int and db > 0
            sock.sendall(f"*2\r\n$6\r\nSELECT\r\n${len(str(db))}\r\n{db}\r\n".encode())
            assert sock.recv(5, socket.MSG_WAITALL) == b"+OK\r\n"
        sock.sendall(request)
        buffer = b""
        while b"\r\n" not in buffer:
            chunk = sock.recv(4096)
            if not chunk:
                raise ConnectionError("Redis closed connection")
            buffer += chunk
        prefix, rest = buffer[:1], buffer[1:]
        line, _, remainder = rest.partition(b"\r\n")
        if prefix == b"-":
            raise RuntimeError(f"Redis command failed: {line.decode(errors='replace')}")
        if prefix != b"$":
            raise RuntimeError(f"unexpected RESP reply prefix: {prefix!r}")
        length = int(line)
        if length < 0:
            return None
        while len(remainder) < length + 2:
            chunk = sock.recv(4096)
            if not chunk:
                raise ConnectionError("Redis closed connection")
            remainder += chunk
        return remainder[:length]


@lru_cache(maxsize=1024)
def _selection(database: str, delivery: str, key: str) -> tuple[str, Selection]:
    """独立从本场配置库取冻结定义，避免共享被测写入端的运行时目录。"""
    with closing(sqlite3.connect(Path(database).resolve().as_uri() + "?mode=ro", uri=True)) as db:
        ((raw,),) = db.execute("SELECT definition FROM delivery_catalog WHERE id=?", (delivery,))
    frozen = FrozenDelivery.FromString(raw)
    assert frozen.delivery_id == delivery
    prefix, farm, collector, device, point = key.rsplit(":", 4)
    assert prefix and (frozen.farm_id, frozen.collector_id) == (farm, collector)
    from hashlib import sha256

    layouts = ReadLayouts.from_frozen((frozen,), sha256(raw).hexdigest())
    (source,), (selection,) = layouts.bind((reference(key, delivery),))
    return source + ":" + point, selection


def _redis_payload(config: dict[str, Any]) -> dict[str, Any] | None:
    address = os.environ[config["url_env"]]
    assert address.startswith("redis://127.0.0.1:") or address.startswith(
        "redis://localhost:"
    ), "live Redis endpoint must be isolated on loopback"
    host_port = address.removeprefix("redis://").rstrip("/")
    host, _, port_text = host_port.rpartition(":")
    ref, selection = _selection(config["database"], config["delivery_id"], config["key"])
    raw = _sync_redis_get(host, int(port_text), physical(ref), config["db_index"])
    row = project((ref,), [raw], (selection,))[0]
    if row is None:
        return None
    value = {
        k: row[k]
        for k in (
            "wind_farm_id",
            "device_id",
            "point_id",
            "sample_id",
            "sample_time",
            "quality",
            "data_level",
            "business_point_id",
            "unit",
            "value",
            "delivery_id",
        )
    }
    assert value["delivery_id"] == config["delivery_id"]
    assert value["device_id"] == config["device_id"]
    assert value["point_id"] == config["point_id"]
    sample_id = value.get("sample_id")
    assert isinstance(sample_id, str) and sample_id, "Redis sample identity is required"
    return value


def _redis(
    config: dict[str, Any], *, since: datetime | None = None, transition: _DcemsWindow | None = None
) -> list[dict[str, Any]]:
    value = _redis_payload(config)
    if value is None or (since is not None and _timestamp(value["sample_time"]) < since):
        return []
    if transition is not None and value["quality"] in {"bad", "uncertain", "not_collected"}:
        transition.record(_timestamp(value["sample_time"]), "REDIS_" + value["quality"].upper())
        return []
    return [
        {
            **_sample(
                value["value"],
                value["sample_time"],
                value["quality"],
                device_id=value["device_id"],
                point_id=value["point_id"],
            ),
            "sample_id": value["sample_id"],
            "data_level": value.get("data_level"),
            "business_point_id": value.get("business_point_id"),
            "unit": value.get("unit"),
        }
    ]


class _RedisWindow:
    """在一个取证阶段保留实际读到的短 TTL 样本，按源标识去重。"""

    def __init__(self, since: datetime, transition: _DcemsWindow | None = None) -> None:
        self.transition = transition
        self.since = since
        self.samples: dict[str, dict[str, Any]] = {}

    def observe(self, config: dict[str, Any]) -> list[dict[str, Any]]:
        for index in range(6):
            if index:
                time.sleep(0.1)
            for row in _redis(config, since=self.since, transition=self.transition):
                if row["time"] >= self.since:
                    previous = self.samples.setdefault(row["sample_id"], row)
                    assert previous == row, "Redis sample identity changed within generation"
        if self.transition and self.transition.last_invalid is not None:
            return [r for r in self.samples.values() if r["time"] > self.transition.last_invalid]
        return list(self.samples.values())


def _storage_good_value(value: Any, quality: PointQuality) -> int | float | None:
    """Return only valid GOOD samples; absent values are legal only when not collected."""
    kind = value.WhichOneof("value")
    if quality == PointQuality.NOT_COLLECTED:
        assert kind is None, "NOT_COLLECTED must not carry a numeric value"
        return None
    if quality != PointQuality.GOOD:
        return None
    assert kind in {"value_i64", "value_u64", "value_f64"}
    number = getattr(value, kind)
    assert type(number) is int or type(number) is float
    return number


def _storage(
    config: dict[str, Any],
    since: datetime,
    until: datetime,
    *,
    capture: Path | None = None,
    include_invalid: bool = False,
) -> list[dict[str, Any]]:
    def stamp(instant: datetime) -> Timestamp:
        result = Timestamp()
        result.FromDatetime(instant)
        return result

    evidence: list[dict[str, Any]] = []
    page_token = ""
    seen: set[str] = set()
    with grpc.insecure_channel(config["endpoint"]) as channel:
        client = storage_rpc.StorageServiceStub(channel)
        for _ in range(1000):
            reply = client.QuerySamples(
                storage.QuerySamplesRequest(
                    filter=storage.StorageFilter(
                        wind_farm_id=config["wind_farm_id"],
                        device_ids=[config["device_id"]],
                        point_ids=[config["point_id"]],
                        data_level=config.get(
                            "data_level",
                            storage.STORAGE_DATA_LEVEL_PROTOCOL,
                        ),
                        start_time=stamp(since),
                        end_time=stamp(until),
                    ),
                    page_size=200,
                    page_token=page_token,
                ),
                metadata=_metadata(config["token_env"]),
                timeout=30,
            )
            if capture is not None:
                # 原始质量位图和载荷在解码、过滤和断言之前保存，不包含认证元数据。
                with capture.open("a" if page_token else "w", encoding="utf-8") as stream:
                    stream.write(json.dumps(MessageToDict(reply)) + "\n")
            for group in reply.groups:
                assert group.device_id == config["device_id"]
                if include_invalid:
                    assert group.wind_farm_id == config["wind_farm_id"]
                    assert group.data_level == config["data_level"]
                indexes = [
                    i
                    for i, column in enumerate(group.columns)
                    if column.point_id == config["point_id"]
                ]
                assert len(indexes) == 1
                index = indexes[0]
                for row in group.rows:
                    qualities = unpack_quality_bitmap(row.quality, len(group.columns))
                    value: int | float | None
                    if config.get("raw_modbus_float") and qualities[index] == PointQuality.GOOD:
                        assert row.values[index].WhichOneof("value") == "payload_bytes"
                        value = _modbus_float(row.values[index].payload_bytes)
                    else:
                        value = _storage_good_value(row.values[index], qualities[index])
                    if value is None:
                        if include_invalid:
                            evidence.append(
                                {
                                    "time": row.sample_time.ToDatetime(tzinfo=UTC),
                                    "device_id": group.device_id,
                                    "point_id": config["point_id"],
                                    "quality": PointQuality(qualities[index]).name,
                                    "value": None,
                                }
                            )
                        continue
                    evidence.append(
                        _sample(
                            value,
                            row.sample_time.ToDatetime(tzinfo=UTC),
                            int(qualities[index]),
                            device_id=group.device_id,
                            point_id=config["point_id"],
                        )
                    )
            if not reply.next_page_token:
                assert reply.complete
                return evidence
            assert not reply.complete and reply.next_page_token not in seen
            seen.add(reply.next_page_token)
            page_token = reply.next_page_token
    raise AssertionError("Storage pagination exceeded 1000 pages")


def _truth(
    config: dict[str, Any],
    generation_id: str,
    since: datetime,
    *,
    with_sequence: bool = False,
    execution: bool = False,
) -> list[dict[str, Any]]:
    root = Path(config["recording_dir"])
    assert root.is_dir() and not root.is_symlink(), root
    samples: list[dict[str, Any]] = []
    # 长稳只读取目标设备投递文件，保留完整代次、设备和点身份校验。
    prefix = f"{generation_id}-frame-"
    selected = prefix + hashlib.sha256(config["device_id"].encode()).hexdigest() + ".jsonl"
    for file in sorted(root.glob("*.jsonl")):
        if file.name.startswith(prefix) and (execution or file.name != selected):
            continue
        # Only current-run recordings may enter the comparison.
        filename_matches = generation_id in file.name
        if not filename_matches and file.stat().st_mtime < since.timestamp():
            continue
        # 读取追加中的 JSONL，只消费已提交的完整行。下次轮询会重新读取末行。
        with file.open("rb") as stream:
            for line in stream:
                if not line.endswith(b"\n"):
                    break
                if not line.strip():
                    continue
                record = json.loads(line)
                # 控制取证读取全部实际步。出口测试仅使用参与发布的样本。
                if "probe" in record and record["probe"] != ("model" if execution else "delivery"):
                    continue
                if record.get("execution_only") and not execution:
                    continue
                if not filename_matches and record.get("generation_id") != generation_id:
                    continue
                if filename_matches and record.get("generation_id", generation_id) != generation_id:
                    continue
                points = record.get("points", [])
                if "names" in record or "values" in record:
                    assert record["probe"] == "delivery" and "points" not in record
                    names, values = record["names"], record["values"]
                    assert isinstance(names, list) and isinstance(values, list)
                    assert len(names) == len(values) and len(names) > 0
                    if (
                        record["device_id"] != config["device_id"]
                        or config["point_id"] not in names
                    ):
                        continue
                    assert names.count(config["point_id"]) == 1
                    points = [
                        {
                            "device_id": record["device_id"],
                            "point_id": config["point_id"],
                            "value": values[names.index(config["point_id"])],
                        }
                    ]
                for point in points:
                    if (
                        point.get("device_id") == config["device_id"]
                        and point.get("point_id") == config["point_id"]
                    ):
                        sample = _sample(
                            point["value"],
                            point.get("source_time", record.get("produced_at")),
                            point.get("quality", "GOOD"),
                            device_id=point["device_id"],
                            point_id=point["point_id"],
                        )
                        if with_sequence:
                            sample["sequence"] = record["sequence"]
                        if sample["time"] >= since - timedelta(seconds=2):
                            samples.append(sample)
    return samples


def _quality_key(quality: object) -> str:
    """Normalize quality labels; GOOD/good/1 are the same canonical state."""
    return str(quality).strip().lower()


def _matching(
    truth: list[dict[str, Any]], actual: list[dict[str, Any]], *, seconds: float, relative: float
) -> bool:
    return any(
        a["device_id"] == t["device_id"]
        and a["point_id"] == t["point_id"]
        and _quality_key(a["quality"]) == _quality_key(t["quality"])
        and abs((a["time"] - t["time"]).total_seconds()) <= seconds
        and math.isclose(a["value"], t["value"], abs_tol=0.001, rel_tol=relative)
        for t in truth
        for a in actual
    )


def test_one_generation_reaches_dcems_redis_and_persisted_tdengine(
    live_e2e: dict[str, Any], evidence_dir: Path
) -> None:
    settings = live_e2e
    generator = settings["generator"]
    docker_inspect(generator["container"], settings["business_project"])
    docker_inspect(settings["storage"]["container"], settings["business_project"])
    tolerance = settings["tolerance"]
    since = datetime.now(UTC)
    with grpc.insecure_channel(generator["endpoint"]) as channel:
        client = dg_rpc.DataGeneratorServiceStub(channel)
        response = client.StartGeneration(
            dg.StartGenerationRequest(scenario_id=generator["scenario_id"]),
            metadata=_metadata(generator["token_env"]),
            timeout=20,
        )
        assert response.accepted and response.generation_id, response
        generation_id = response.generation_id
        try:
            deadline = time.monotonic() + 120
            while time.monotonic() < deadline:
                truth = _truth(generator, generation_id, since)
                if truth:
                    break
                time.sleep(1)
            else:
                pytest.fail("FAIL: actual Data Generator recording not observed")

            since_query = max(since, min(row["time"] for row in truth))
            until_query = since + timedelta(minutes=5)
            transition = _DcemsWindow(evidence_dir / "three-exit-startup.jsonl")
            window = _RedisWindow(since_query, transition)
            final: dict[str, list[dict[str, Any]]] = {}
            deadline = time.monotonic() + 120
            while time.monotonic() < deadline:
                final = {
                    "redis": window.observe(settings["redis"]),
                    "tdengine": _tdengine(settings["tdengine"], since=since_query),
                    "storage_rpc": _storage(settings["storage"], since_query, until_query),
                    "dcems": _dcems(settings["dcems"], since=since_query, transition=transition),
                }
                truth = _truth(generator, generation_id, since)
                # Every outlet must match one and the SAME immutable DG
                # source sample. Matching four unrelated source rows is not
                # evidence of a coherent three-exit generation.
                common_truth = next(
                    (
                        sample
                        for sample in reversed(truth)
                        if sample["time"] >= since_query
                        and all(
                            _matching(
                                [sample],
                                observed,
                                seconds=float(tolerance["seconds"]),
                                relative=float(tolerance["value_relative"]),
                            )
                            for observed in final.values()
                        )
                    ),
                    None,
                )
                if common_truth is not None:
                    break
            else:
                pytest.fail(
                    "FAIL: same source generation was not observed in all three "
                    "independently queried endpoints and formal Storage RPC"
                )

            evidence = {
                "generation_id": generation_id,
                "device_id": generator["device_id"],
                "point_id": generator["point_id"],
                "source_count": len(truth),
                "source_first_time": truth[0]["time"].isoformat(),
                "matched_source": {
                    "time": common_truth["time"].isoformat(),
                    "value": common_truth["value"],
                    "quality": common_truth["quality"],
                    "device_id": common_truth["device_id"],
                    "point_id": common_truth["point_id"],
                },
                "consumers": {
                    name: {
                        "count": len(items),
                        "matched_samples": [
                            {
                                "time": item["time"].isoformat(),
                                "value": item["value"],
                                "quality": item["quality"],
                                "device_id": item["device_id"],
                                "point_id": item["point_id"],
                            }
                            for item in items
                            if _matching(
                                [common_truth],
                                [item],
                                seconds=float(tolerance["seconds"]),
                                relative=float(tolerance["value_relative"]),
                            )
                        ],
                    }
                    for name, items in final.items()
                },
                "kafka_ack_count_as_persistence": False,
            }
            (evidence_dir / "three-exit.json").write_text(
                json.dumps(evidence, indent=2), encoding="utf-8"
            )
        finally:
            stopped = client.StopGeneration(
                dg.StopGenerationRequest(generation_id=generation_id),
                metadata=_metadata(generator["token_env"]),
                timeout=20,
            )
            assert stopped.accepted, stopped
