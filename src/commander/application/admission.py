"""接纳前核验请求身份、写入范围和逐设备及全局队列预算。"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from datetime import UTC, datetime

from commander.application.device_queue import QueueOccupancy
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


class DeviceUnavailableError(AdmissionUnavailableError):
    """在同一准入临界区内标识首个不可用设备，不在异常正文中泄漏标识。"""

    def __init__(self, device_id: str) -> None:
        super().__init__("device unavailable for control")
        self.device_id = device_id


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
    occupancy: QueueOccupancy,
    device_limit: int,
    global_limit: int,
    reloading: set[str],
    blocked: set[str],
    authorize: Callable[[CommandSpec], bool],
    prepare: Callable[[CommandSpec], ProtocolWrite],
) -> list[ProtocolWrite]:
    writes: list[ProtocolWrite] = []
    for spec in commands:
        if spec.expires_at is not None and spec.expires_at <= datetime.now(UTC):
            raise AdmissionExpiredError("expires_at is in the past")
        if spec.device_id in reloading or spec.device_id in blocked:
            raise DeviceUnavailableError(spec.device_id)
        if not authorize(spec):
            raise AdmissionDeniedError("command device/point/config reference is not authorized")
        # Reject invalid values before admitting them to the in-memory journal.
        writes.append(prepare(spec))
        if len(occupancy.by_device.get(spec.device_id, ())) >= device_limit:
            raise AdmissionFullError("per-device pending batch capacity exceeded")
    if len(occupancy.global_batches) >= global_limit:
        raise AdmissionFullError("global pending batch capacity exceeded")
    return writes
