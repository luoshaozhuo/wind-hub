"""评价结果枚举及乐观并发冲突。"""

VERDICTS = frozenset({"PASS", "FAIL", "NOT_APPLICABLE", "INCOMPLETE", "EXEMPT"})


class ConflictError(Exception):
    """覆盖状态、请求或计算依据已改变。"""
