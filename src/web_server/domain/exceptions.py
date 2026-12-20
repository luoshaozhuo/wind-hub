"""可向调用方披露的拒绝原因，与传输框架无关。"""


class RejectedError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def require(test: object, status: int = 400, reason: str = "参数无效") -> None:
    if not test:
        raise RejectedError(status, reason)
