"""资源变更的字段与身份约束。"""

_PROTECTED = frozenset(
    {
        "meta_db_version",
        "serv_configuration",
    }
)
_MAX_REQUEST_MUTATIONS = 128


def validate_request(request_id: str, count: int) -> None:
    if not request_id or len(request_id.encode("utf-8")) > 256:
        raise ValueError("request_id must contain 1..256 UTF-8 bytes")
    if not 1 <= count <= _MAX_REQUEST_MUTATIONS:
        raise ValueError("UpdateResources requires 1..128 mutations")


def validate_target(table: str, key_type: int, record_type: int) -> None:
    if table in _PROTECTED:
        raise PermissionError(f"resource {table} is protected")
    if record_type not in (0, key_type):
        raise ValueError("mutation record type does not match key type")


def validate_update(
    exists: bool,
    enabled_only: bool,
    columns: set[str],
    primary: list[str],
    values: dict[str, object],
) -> None:
    if not exists:
        raise LookupError("resource to modify does not exist")
    if enabled_only:
        if "enabled" not in columns or set(values) != {"enabled"}:
            raise ValueError("SET_ENABLED requires only an enabled field")
        if type(values["enabled"]) is not bool:
            raise ValueError("enabled must use ScalarValue.bool_value")
    if not values or any(name in primary for name in values):
        raise ValueError("UPDATE needs mutable non-key fields")


def validate_publication(
    *, published: bool, retained: bool, unchanged: bool, imported_approval: bool, same_signal: bool
) -> None:
    """已发布内容只能停用。外部导入不得借用其他信号的审批记录。"""
    if published and not retained:
        raise ValueError("cannot delete a published policy")
    if published and not unchanged:
        raise ValueError("published policy requires a new revision")
    if imported_approval and not same_signal:
        raise ValueError("untrusted imported signal review")
