"""可靠投递的重放、拉取和确认窗口约束。"""

from collections.abc import Mapping
from typing import Any


def reliable_limits(
    settings: Mapping[str, Any], options: Mapping[str, Any], timeout: int
) -> dict[str, int]:
    limits = {
        "max_record_bytes": min(int(settings["max_batch_bytes"]), 131072),
        "ack_wait_seconds": int(settings["ack_wait_seconds"]),
        "retry_base_ms": int(options.get("retry_base_ms") or settings["retry_base_ms"]),
        "retry_max_ms": int(options.get("retry_max_ms") or settings["retry_max_ms"]),
        "replay_max_rate_per_second": int(settings["replay_max_rate_per_second"]),
        "replay_starvation_alarm_seconds": int(settings["replay_starvation_alarm_seconds"]),
    }
    if limits["retry_max_ms"] < limits["retry_base_ms"]:
        raise ValueError("Reliable retry bounds are inverted")
    limits["write_timeout_ms"] = timeout
    for field, lower, upper in (
        ("pull_max_messages", 1, 4096),
        ("pull_max_bytes", 1024, 67108864),
        ("pull_max_wait_ms", 1, 1000),
    ):
        value = settings.get(field)
        if type(value) is not int or not lower <= value <= upper:
            raise ValueError(f"Invalid Reliable {field}")
        limits[field] = value
    if limits["pull_max_bytes"] < int(settings["max_batch_bytes"]) + 1024:
        raise ValueError("pull_max_bytes must accommodate one source batch plus framing")
    if limits["pull_max_wait_ms"] * 2 > limits["ack_wait_seconds"] * 1000:
        raise ValueError("pull_max_wait_ms exceeds half of AckWait")
    if limits["write_timeout_ms"] <= 0 or limits["replay_max_rate_per_second"] <= 0:
        raise ValueError("Kafka timeout and replay rate must be positive")
    from sink_service.application.history_buffer import FIELDS

    limits.update({k: int(settings[k]) for k in FIELDS})
    return limits
