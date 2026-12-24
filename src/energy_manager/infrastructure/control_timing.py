"""按快照及设备记录血缘，保留采集身份与测量源时标，不回读可变缓存。"""

from collections.abc import Mapping
from datetime import UTC, datetime

from core.infrastructure.control_archive import ControlArchive
from energy_manager.application.use_cases.control_cycle import ChannelCycle
from energy_manager.domain.value_objects.device import Sample


def _source_ns(rows: list[tuple[str, str, str]]) -> str | None:
    """同一组样本仅在源时标明确且一致时显示公共时刻。"""
    values = {item[2] for item in rows}
    if len(values) != 1:
        return None
    try:
        instant = datetime.fromisoformat(values.pop())
        if instant.tzinfo is None:
            return None
        delta = instant - datetime(1970, 1, 1, tzinfo=UTC)
        return str(((delta.days * 86400 + delta.seconds) * 1000000 + delta.microseconds) * 1000)
    except (ValueError, OverflowError):
        return None


def record_cycle(
    archive: ControlArchive,
    out: ChannelCycle,
    slots: Mapping[str, tuple[int, float, int, str]],
    state_ns: int,
) -> None:
    """每批输入仅保存一次读取时间，测点按角色关联。"""
    t13, t14, t15, t16, t17, compute_ns, alloc_ns = out.marks
    calculation = out.calculation
    candidate = out.allocation
    axis = out.channel
    source = out.selected.input
    target_id = source.request_id
    if calculation:
        archive.timing(
            device=archive.farm,
            signal="target",
            at=t14,
            revision=calculation.config_hash,
            cycle=calculation.cycle_id,
            detail={
                "T13": str(t13),
                "T14": str(t14),
                "T15": str(t15),
                "duration_ns": compute_ns,
                "target_id": target_id,
                "target": source.value,
                "source_ns": str(round(source.timestamp * 1e9)),
                "channel": axis,
                "slot": slots.get("target_" + axis),
                "output": calculation.target,
                "mode": calculation.mode.value,
                "revision": calculation.state_revision,
            },
        )
    if candidate:
        for item in candidate.plan.devices:
            archive.timing(
                device=item.device_id,
                signal="allocation",
                at=t16,
                revision=candidate.config_hash,
                cycle=candidate.cycle_id,
                detail={
                    "input_snapshot_ns": str(t13),
                    "T16": str(t16),
                    "T17": str(t17),
                    "duration_ns": alloc_ns,
                    "control_cycle_id": candidate.control_cycle_id,
                    "channel": axis,
                    "target_id": target_id,
                    "slot": slots.get("allocation_" + axis),
                    "revision": candidate.state_revision,
                    "set": item.setpoint,
                },
            )
    if archive.mode in ("off", "basic"):
        return
    operation = candidate or calculation
    if not operation:
        return

    def links(device: str, values: Mapping[str, Sample]) -> None:
        groups: dict[tuple[str, str, int], list[tuple[str, str, str]]] = {}
        first: dict[tuple[str, str, int], Sample] = {}
        for role, sample in values.items():
            if not sample.read_ns:
                continue
            key = (sample.source_device, sample.batch_id, sample.read_ns)
            groups.setdefault(key, []).append((role, sample.sample_id, sample.device_time))
            first[key] = sample
        for key, rows in groups.items():
            origin, batch, start = key
            reading = first[key]
            for offset in range(0, len(rows), 16):
                archive.timing(
                    device=device,
                    signal="inputs",
                    at=t13,
                    revision=operation.config_hash,
                    cycle=operation.cycle_id,
                    verbose=True,
                    detail={
                        "origin": origin,
                        "batch_id": batch,
                        "T01": _source_ns(rows),
                        "T10": str(start),
                        "T11": str(reading.received_ns),
                        "T12": str(state_ns) if state_ns and device != archive.farm else None,
                        "T13": str(t13),
                        "duration_ns": reading.read_duration_ns,
                        "part": offset // 16,
                        "count": len(rows),
                        "samples": rows[offset : offset + 16],
                        "target_id": target_id,
                        "channel": axis,
                        "control_cycle_id": candidate.control_cycle_id
                        if candidate
                        else operation.cycle_id,
                    },
                )

    links(archive.farm, out.raw_inputs)
    for state in out.states:
        links(state.definition.device_id, state.signals)
