"""固定故障窗。独立比对受理帧、可靠流、数据库和查询服务。"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import struct
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import nats

from contracts import acquisition_frame as frame
from contracts import storage_service_pb2 as storage
from contracts.ordered_values import micros
from tests.e2e.reconcile import SLOT_PERIOD, acquisition_window
from tests.e2e.test_three_exit import _storage, _tdengine, _truth
from tests.support.functional_capture import read_layouts


def _records(path: Path) -> list[dict[str, Any]]:
    # 后台写入时只消费以换行结束的完整记录。
    with path.open("rb") as source:
        return [json.loads(line) for line in source if line.endswith(b"\n")]


def _key(row: dict[str, Any]) -> tuple[Any, ...]:
    value = row["value"]
    return (
        row["device_id"],
        row["point_id"],
        row["time"],
        row["quality"],
        struct.pack(">f", value) if value is not None else None,
    )


def compare_history(
    accepted: list[dict[str, Any]], observed: list[dict[str, Any]]
) -> dict[str, int]:
    """保留重复、缺口和额外记录，空集不能证明交付。"""
    expected = Counter(map(_key, accepted))
    actual = Counter(map(_key, observed))
    return {
        "matched": sum((expected & actual).values()),
        "missing": sum((expected - actual).values()),
        "extra": sum((actual - expected).values()),
        "duplicates": len(observed) - len(actual),
    }


def history_rows(
    config: dict[str, Any], left: datetime, right: datetime, folder: Path
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """固定 SQL 与 RPC 时间边界，保留原始无效品质及响应。"""
    td = dict(config["tdengine"])
    base, order, _ = td["sql"].partition(" ORDER BY ")
    assert order and " WHERE " in base
    td["sql"] = f"{base} AND ts >= {micros(left)} AND ts < {micros(right)} ORDER BY ts ASC"
    sql = _tdengine(td, capture=folder / "history-sql.json", include_invalid=True)
    rpc = _storage(
        dict(config["storage"], data_level=storage.STORAGE_DATA_LEVEL_PROTOCOL),
        left,
        right,
        capture=folder / "history-rpc.jsonl",
        include_invalid=True,
    )
    return sql, rpc


async def _stream(
    route: dict[str, Any], after: int, left: datetime, right: datetime, layout: frame.Layout
) -> dict[str, tuple[int, str]]:
    """只读序号围栏后的消息，不推进业务消费组。"""
    client = await nats.connect(os.environ[route["url_env"]], allow_reconnect=False)
    found: dict[str, tuple[int, str]] = {}
    try:
        js = client.jetstream()
        stream = route["stream"]
        state = (await js.stream_info(stream)).state
        assert state.first_seq <= after + 1 and state.last_seq >= after
        for start in range(after + 1, state.last_seq + 1, 32):
            ids = range(start, min(start + 32, state.last_seq + 1))
            items = await asyncio.gather(*(js.get_msg(stream, seq=i) for i in ids))
            for i, msg in zip(ids, items, strict=True):
                assert msg.seq == i and msg.data and msg.subject
                if msg.subject != route["subject"]:
                    continue
                batch = frame.decode(
                    msg.subject,
                    msg.data,
                    layout,
                    mode="reliable",
                    max_samples=65535,
                    max_bytes=16777216,
                )
                if left <= batch.sample_time < right:
                    assert msg.headers and msg.headers.get("Nats-Msg-Id") == batch.batch_id
                    assert batch.batch_id not in found
                    found[batch.batch_id] = (i, hashlib.sha256(msg.data).hexdigest())
        return found
    finally:
        await client.close()


def fault_inputs(
    config: dict[str, Any],
    generation: str,
    after: int,
    left: datetime,
    right: datetime,
    folder: Path,
) -> list[dict[str, Any]]:
    """按实际可靠队列接纳建立分母，禁止用恢复后的新数据补位。"""
    source = config["generator"]
    path = Path(source["recording_dir"])
    route = config["nats"]
    layout = read_layouts(Path(config["redis"]["database"]))[route["subject"]]
    accepted: list[dict[str, Any]] = []
    ack = []
    for event in _records(path / "collector.jsonl"):
        if event["event"] == "overflow":
            assert not micros(left) <= event["ns"] // 1000 < micros(right), "可靠队列拒收"
            continue
        at = datetime.fromisoformat(event["at"])
        if not left <= at < right:
            continue
        if event["event"] == "ack":
            ack.append(event["id"])
            continue
        assert event["event"] == "accepted" and event["route"] == route["subject"]
        batch = frame.decode(
            event["route"],
            bytes.fromhex(event["payload"]),
            layout,
            mode="reliable",
            max_samples=65535,
            max_bytes=16777216,
        )
        assert batch.batch_id == event["id"] and batch.sample_time == at
        item = batch.samples[layout.names.index(source["point_id"])]
        assert item.sample_time == at and item.point_id == source["point_id"]
        if item.quality == "good":
            assert (
                item.raw_payload_hex
                and struct.unpack(">f", bytes.fromhex(item.raw_payload_hex))[0] == item.value
            )
        accepted.append(
            {
                "time": at,
                "received": item.receive_time,
                "device_id": batch.device_id,
                "point_id": item.point_id,
                "batch_id": batch.batch_id,
                "sample_id": item.sample_id,
                "raw": item.raw_payload_hex,
                "digest": hashlib.sha256(bytes.fromhex(event["payload"])).hexdigest(),
                "quality": item.quality.upper(),
                "value": item.value if item.quality == "good" else None,
            }
        )
    ids = [r["batch_id"] for r in accepted]
    stream = asyncio.run(_stream(route, after, left, right, layout))
    model = [
        r
        for r in _truth(source, generation, left, execution=True, with_sequence=True)
        if left <= r["time"] < right
    ]
    sent = [
        r
        for r in _records(path / f"{generation}-gateway.jsonl")
        if r["device_id"] == source["device_id"]
        and left <= datetime.fromisoformat(r["produced_at"]) < right
    ]
    proof = {
        "generation": generation,
        "left": left,
        "right": right,
        "accepted": accepted,
        "acks": ack,
        "after": after,
        "jetstream": stream,
        "model": model,
        "deliveries": sent,
    }
    (folder / "fault-inputs.json").write_text(json.dumps(proof, default=str))
    assert ids and len(ids) == len(set(ids)) == len({r["sample_id"] for r in accepted})
    assert (
        Counter(ids) == Counter(ack) == Counter(stream.keys())
    ), "受理、PubAck、JetStream 身份不一致"
    assert all(stream[r["batch_id"]][1] == r["digest"] for r in accepted), "可靠帧内容改变"
    assert (
        model
        and sent
        and all(r["generation_id"] == generation and r["status"] == "SUCCESS" for r in sent)
    )
    assert len(model) >= int((right - left) / SLOT_PERIOD)
    assert all(b["sequence"] == a["sequence"] + 1 for a, b in zip(model, model[1:], strict=False))
    # 模型计算和设备编码跨越窗口边沿时，以同代步号回查，禁止丢掉边沿步。
    returned = Counter(
        r["sequence"]
        for r in _records(path / f"{generation}-gateway.jsonl")
        if r["device_id"] == source["device_id"]
        and r["generation_id"] == generation
        and r["status"] == "SUCCESS"
    )
    assert all(returned[r["sequence"]] == 1 for r in model), "物理输出缺失"
    if any(r["quality"] == "GOOD" for r in accepted):
        deliveries = _truth(source, generation, left, with_sequence=True)
        installed = _records(path / "installed.jsonl")
        matches = physical_matches(accepted, deliveries, installed)
        (folder / "physical-matches.json").write_text(json.dumps(matches, default=str))
        assert all(row["candidates"] for row in matches), "有效测量缺少同代已安装物理源"
    return accepted


def physical_matches(
    accepted: list[dict[str, Any]],
    deliveries: list[dict[str, Any]],
    installed: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """以实际安装区间核对协议浮点值。保留全部候选，不能依时间接近强配。"""
    by_id = {(r["sequence"], r["time"]): r for r in deliveries}
    frames = [r for r in installed if r["port"] == 15321]
    result = []
    for item in accepted:
        if item["quality"] != "GOOD":
            continue
        candidates = []
        for i, entry in enumerate(frames):
            stamp = datetime.fromisoformat(entry["source"])
            source = by_id.get((entry["sequence"], stamp))
            received = item["received"]
            if (
                not source
                or not received
                or not stamp <= received < stamp + timedelta(milliseconds=500)
            ):
                continue
            # 整帧时标是首个协议块的接收时刻。按当前点接收时刻回查安装区间。
            sample_ns = micros(received) * 1000
            if not micros(stamp) * 1000 <= entry["read_ns"] <= entry["apply_ns"] <= sample_ns + 999:
                continue
            if i + 1 < len(frames) and frames[i + 1]["apply_ns"] <= sample_ns - 20_000_000:
                continue
            if all(item[k] == source[k] for k in ("device_id", "point_id")) and struct.pack(
                ">f", source["value"]
            ) == bytes.fromhex(item["raw"]):
                candidates.append(entry["sequence"])
        result.append(
            {"sample_id": item["sample_id"], "time": item["time"], "candidates": candidates}
        )
    return result


def assert_outage(rows: list[dict[str, Any]], paused: datetime, resuming: datetime) -> None:
    """暂停完成前的在途请求单列，留出实时帧原有的绝对有效期。"""
    unavailable = [r for r in rows if paused + timedelta(milliseconds=500) <= r["time"] < resuming]
    assert unavailable and all(r["quality"] in {"BAD", "NOT_COLLECTED"} for r in unavailable), (
        "通信中断缺少异常品质或出现伪正常值",
        unavailable[:3],
    )


def slot_bounds(anchor: datetime, start: datetime, end: datetime) -> tuple[datetime, datetime]:
    """按计划槽的最近邻边界取证，墙钟边缘不得少算一个应采槽。"""
    expected, _ = acquisition_window(anchor, start, end, 0.02)
    return min(expected) - SLOT_PERIOD / 2, max(expected) + SLOT_PERIOD / 2


def verify_offsets(
    accepted: list[dict[str, Any]],
    lines: list[str],
    marks: dict[tuple[str, int], int],
    left: datetime,
    right: datetime,
) -> None:
    """核对目标协议记录身份和固定分区前缀。不得拿其他等级的副本补缺。"""
    assert lines and lines[-1] == "KEND" and accepted
    actual = []
    for line in lines[:-1]:
        kind, topic, part, offset, _, device, level, batch, stamp, _, record = line.split()
        assert kind == "K"
        if device != accepted[0]["device_id"] or level != "protocol":
            continue
        at = datetime.fromisoformat(stamp)
        if left <= at < right:
            assert record and 0 <= int(offset) < marks[topic, int(part)]
            actual.append((batch, at))
    assert Counter(actual) == Counter(
        (r["batch_id"], r["time"]) for r in accepted
    ), "Kafka 协议记录不完整"


def kafka_prefix(
    config: dict[str, Any],
    folder: Path,
    accepted: list[dict[str, Any]],
    marks: dict[tuple[str, int], int],
    left: datetime,
    right: datetime,
) -> None:
    """在本轮隔离网络只读已提交批次，旁路不加入业务组。"""
    from tests.support.qualification_stack import docker

    assert config["isolated"] and config["run_id"].startswith("d12-")
    reader = Path(__file__).parents[1] / "support" / "functional_capture.py"
    database = Path(config["redis"]["database"]).resolve(strict=True)
    snapshot = docker(
        "run",
        "--rm",
        "--pull=never",
        "--read-only",
        "--cap-drop=ALL",
        "--network",
        "windhub-" + config["run_id"] + "-windhub",
        "-v",
        f"{database}:/world/configuration.sqlite3:ro",
        "-v",
        f"{reader.resolve()}:/probe.py:ro",
        "--entrypoint",
        "python",
        config["first_party_image_id"],
        "-c",
        "import asyncio,runpy,time; "
        "asyncio.run(runpy.run_path('/probe.py')['kafka'](time.monotonic()))",
    )
    (folder / "fault-kafka.txt").write_text(snapshot + "\n")
    verify_offsets(accepted, snapshot.splitlines(), marks, left, right)
