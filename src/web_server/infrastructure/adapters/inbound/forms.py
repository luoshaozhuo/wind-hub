"""项目变更和确认表单。"""

from typing import Any, Literal

from pydantic import Field

from web_server.infrastructure.adapters.inbound.identity import Form


class Change(Form):
    kind: str
    action: Literal["create", "delete", "update"]
    key: dict[str, str | float | int | None]
    values: dict[str, Any] = Field(default_factory=dict)


class Check(Form):
    action: str
    payload: dict[str, Any]
    id: str = ""
    farm_id: str = ""
    base_digest: str = ""
