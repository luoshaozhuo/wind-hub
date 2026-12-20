"""业务拒绝原因，传输状态由入站适配器映射。"""

from enum import Enum, auto


class Reason(Enum):
    INVALID = auto()
    SESSION = auto()
    FORBIDDEN = auto()
    MISSING = auto()
    CONFLICT = auto()
    EXPIRED = auto()
    PRECONDITION = auto()
    TOO_LARGE = auto()
    BUSY = auto()
    INTERNAL = auto()
    INVALID_RECEIPT = auto()
    UNAVAILABLE = auto()
    TIMEOUT = auto()


class RejectedError(Exception):
    def __init__(self, reason: Reason, detail: str) -> None:
        super().__init__(detail)
        self.reason = reason
        self.detail = detail

    @property
    def uncertain(self) -> bool:
        return self.reason in {
            Reason.INTERNAL,
            Reason.INVALID_RECEIPT,
            Reason.UNAVAILABLE,
            Reason.TIMEOUT,
        }


def require(test: object, status: Reason = Reason.INVALID, reason: str = "参数无效") -> None:
    if not test:
        raise RejectedError(status, reason)
