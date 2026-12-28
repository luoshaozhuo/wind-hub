"""接纳前核验请求身份、写入范围和逐设备及全局队列预算。"""

from __future__ import annotations

from collections import defaultdict, deque
from collections.abc import Callable, Sequence
from datetime import UTC, datetime

from commander.application.device_queue import QueueEntry
from commander.domain.command import (
    AcceptedCommand,
    CommandResult,
    CommandSpec,
    request_fingerprint,
)
from core.application.protocol_contract import (
    ProtocolWrite,
)


class AdmissionDeniedError(PermissionError):
    """本次授权检查失败，尚未登记任何控制指令。"""


class AdmissionFullError(OverflowError):
    """整批在登记前超过接纳容量。"""


class AdmissionUnavailableError(RuntimeError):
    """整批在登记前遇到停机、换代或设备隔离。"""


class AdmissionExpiredError(ValueError):
    """至少一点在接纳前已过期。"""


def replay(
    previous: Sequence[CommandResult], commands: Sequence[CommandSpec]
) -> tuple[AcceptedCommand, ...]:
    if request_fingerprint([item.command.spec for item in previous]) != (
        request_fingerprint(commands)
    ):
        raise FileExistsError("request_id already belongs to different commands")
    return tuple(result.command for result in previous)


def check_capacity(
    commands: Sequence[CommandSpec],
    queues: dict[str, deque[QueueEntry]],
    device_limit: int,
    global_limit: int,
    reloading: set[str],
    blocked: set[str],
    authorize: Callable[[CommandSpec], bool],
    prepare: Callable[[CommandSpec], ProtocolWrite],
) -> dict[str, int]:
    counts: dict[str, int] = defaultdict(int)
    for spec in commands:
        if spec.expires_at is not None and spec.expires_at <= datetime.now(UTC):
            raise AdmissionExpiredError("expires_at is in the past")
        if spec.device_id in reloading or spec.device_id in blocked:
            raise AdmissionUnavailableError("device unavailable for control")
        if not authorize(spec):
            raise AdmissionDeniedError("command device/point/config reference is not authorized")
        # Reject invalid values before admitting them to the in-memory journal.
        prepare(spec)
        counts[spec.device_id] += 1
    for device_id in counts:
        pending = {(item.command.caller_id, item.command.request_id) for item in queues[device_id]}
        if len(pending) >= device_limit:
            raise AdmissionFullError("per-device pending batch capacity exceeded")
    pending_global = {
        (item.command.caller_id, item.command.request_id)
        for queue in queues.values()
        for item in queue
    }
    if len(pending_global) >= global_limit:
        raise AdmissionFullError("global pending batch capacity exceeded")
    return counts
