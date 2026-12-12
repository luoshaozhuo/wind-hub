"""Read-only Configuration source resources and predefined SQLite views.

All SQL identifiers originate from the fixed Protobuf enums and SQLite schema,
never from unchecked client text. Paging tokens bind the global View Hash,
resource type and filters.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import cast

from configuration_service.view_snapshot import global_config_hash
from contracts import configuration_pb2 as pb


def _source_table(value: pb.ResourceType.ValueType) -> str:
    name = pb.ResourceType.Name(value)
    if not name.startswith("RESOURCE_") or name == "RESOURCE_TYPE_UNSPECIFIED":
        raise ValueError("unknown resource type")
    return name.removeprefix("RESOURCE_").lower()


def _view_name(value: int) -> str:
    name = pb.ViewType.Name(cast("pb.ViewType.ValueType", value))
    if not name.startswith("VIEW_") or name == "VIEW_TYPE_UNSPECIFIED":
        raise ValueError("unknown view type")
    return name.removeprefix("VIEW_").lower() + "_view"


def _quote(column: str) -> str:
    return '"' + column.replace('"', '""') + '"'


def _decode_scalar(field: pb.ScalarField) -> object:
    value = field.value
    kind = value.WhichOneof("kind")
    if kind is None:
        return None
    return getattr(value, kind)


def _scalar(record: pb.ScalarField, name: str, value: object) -> None:
    record.column = name
    if (
        name
        in {
            "enabled",
            "farm_enabled",
            "service_enabled",
            "effective_enabled",
            "accept_new_data",
            "storage_enabled",
        }
        and type(value) is int
        and value in (0, 1)
    ):
        record.value.bool_value = bool(value)
    elif isinstance(value, int):
        if value < 0:
            record.value.sint64_value = value
        else:
            record.value.uint64_value = value
    elif isinstance(value, float):
        record.value.double_value = value
    elif isinstance(value, str):
        record.value.string_value = value
    elif isinstance(value, bytes):
        record.value.bytes_value = value
    else:
        raise ValueError("unsupported SQLite scalar")


def _columns(db: sqlite3.Connection, table: str) -> list[str]:
    columns = [str(row["name"]) for row in db.execute(f"PRAGMA table_info({_quote(table)})")]
    if not columns:
        raise ValueError(f"Configuration resource is not present: {table}")
    return columns


def _keys(db: sqlite3.Connection, table: str) -> list[str]:
    info = list(db.execute(f"PRAGMA table_info({_quote(table)})"))
    return [row["name"] for row in sorted(info, key=lambda item: item["pk"]) if row["pk"]]


_VIEW_KEYS: dict[str, tuple[str, ...]] = {
    "dev_farm_view": ("farm_id",),
    "inst_sink_view": ("sink_id",),
    "pt_table_view": ("table_name", "point_name", "point_set_id"),
    "serv_storage_farm_view": ("storage_id", "farm_id"),
    "serv_energy_manager_mode_view": ("service_id", "control_mode"),
    "serv_energy_manager_policy_view": ("service_id", "control_mode", "channel", "direction"),
    "serv_energy_manager_device_view": ("service_id", "device_id"),
}


def _logical_keys(view: str) -> tuple[str, ...]:
    return _VIEW_KEYS.get(view, ("id",))


def _predicates(
    columns: list[str], fields: list[pb.ScalarField], *, required_keys: list[str] | None = None
) -> tuple[str, list[object]]:
    names = [field.column for field in fields]
    if len(names) != len(set(names)) or any(name not in columns for name in names):
        raise ValueError("unknown or duplicate resource field")
    if required_keys is not None and set(names) != set(required_keys):
        raise ValueError("resource key must match the physical key fields exactly")
    if not names:
        return "", []
    values = [_decode_scalar(field) for field in fields]
    predicates: list[str] = []
    arguments: list[object] = []
    for field, value in zip(fields, values, strict=True):
        if value is None:
            predicates.append(f"{_quote(field.column)} IS NULL")
        else:
            predicates.append(f"{_quote(field.column)}=?")
            arguments.append(value)
    return " WHERE " + " AND ".join(predicates), arguments


class ResourceReader:
    """Expose typed reads, with opaque signed and revision-bound page tokens."""

    def __init__(self, database: Path) -> None:
        self._database = database
        self._cursor_key = secrets.token_bytes(32)
        self._page_limit = 1000

    def set_page_limit(self, value: int) -> None:
        if not 1 <= value <= 1000:
            raise ValueError("page limit must be in 1..1000")
        self._page_limit = value

    def invalidate_after_restore(self) -> None:
        self._cursor_key = secrets.token_bytes(32)

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(f"file:{self._database.resolve()}?mode=ro", uri=True, timeout=5.0)
        db.row_factory = sqlite3.Row
        return db

    def _token(self, *, table: str, filters: str, config_hash: str, offset: int) -> str:
        payload = json.dumps(
            {"table": table, "filters": filters, "config_hash": config_hash, "offset": offset},
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
        digest = hmac.new(self._cursor_key, payload, hashlib.sha256).digest()
        return base64.urlsafe_b64encode(payload + digest).decode("ascii")

    def _offset(self, token: str, *, table: str, filters: str, config_hash: str) -> int:
        if not token:
            return 0
        if len(token) > 4096:
            raise ValueError("invalid oversized page token")
        try:
            raw = base64.b64decode(token, altchars=b"-_", validate=True)
            if len(raw) < 33:
                raise ValueError("invalid page token")
            payload, digest = raw[:-32], raw[-32:]
            expected = hmac.new(self._cursor_key, payload, hashlib.sha256).digest()
            if not hmac.compare_digest(digest, expected):
                raise ValueError("invalid page token signature")
            decoded = json.loads(payload)
            if (
                decoded["table"] != table
                or decoded["filters"] != filters
                or decoded["config_hash"] != config_hash
                or type(decoded["offset"]) is not int
                or decoded["offset"] < 0
            ):
                raise ValueError("stale or mismatched page token")
            return decoded["offset"]
        except (ValueError, KeyError, TypeError, UnicodeError) as exc:
            raise ValueError("invalid page token") from exc

    def get_source(self, key: pb.ResourceKey) -> pb.SourceResourceResponse:
        table = _source_table(key.type)
        with closing(self._connect()) as db:
            db.execute("BEGIN")
            columns = _columns(db, table)
            where, params = _predicates(
                columns, list(key.key_fields), required_keys=_keys(db, table)
            )
            row = db.execute(f"SELECT * FROM {_quote(table)}{where}", params).fetchone()
            if row is None:
                raise LookupError("source resource does not exist")
            result = pb.SourceResourceResponse()
            result.resource.type = key.type
            for name in sorted(row.keys()):
                if row[name] is not None:
                    _scalar(result.resource.fields.add(), name, row[name])
            return result

    def get_view(self, key: pb.ViewKey) -> pb.ResourceResponse:
        table = _view_name(key.view)
        required = list(_logical_keys(table))
        with closing(self._connect()) as db:
            db.execute("BEGIN")
            columns = _columns(db, table)
            where, params = _predicates(columns, list(key.key_fields), required_keys=required)
            row = db.execute(f"SELECT * FROM {_quote(table)}{where}", params).fetchone()
            if row is None:
                raise LookupError("configuration view record does not exist")
            result = pb.ResourceResponse()
            result.resource.view = key.view
            for name in sorted(row.keys()):
                if row[name] is not None:
                    _scalar(result.resource.fields.add(), name, row[name])
            return result

    def _list(
        self,
        *,
        table: str,
        fields: list[pb.ScalarField],
        page_size: int,
        page_token: str,
    ) -> tuple[list[sqlite3.Row], str]:
        if not 1 <= page_size <= self._page_limit:
            raise ValueError("page_size exceeds configured page limit")
        with closing(self._connect()) as db:
            db.execute("BEGIN")
            columns = _columns(db, table)
            where, params = _predicates(columns, fields)
            config_hash = global_config_hash(db)
            # Preserve the exact ScalarValue wire type when binding a cursor
            # to filters; JSON stringification can conflate distinct values.
            filter_payload = b"".join(
                len(encoded).to_bytes(4, "big") + encoded
                for encoded in sorted(
                    field.SerializeToString(deterministic=True) for field in fields
                )
            )
            filter_identity = hashlib.sha256(filter_payload).hexdigest()
            offset = self._offset(
                page_token, table=table, filters=filter_identity, config_hash=config_hash
            )
            keys = list(_logical_keys(table)) if table.endswith("_view") else _keys(db, table)
            order = ", ".join(_quote(name) for name in keys)
            rows = list(
                db.execute(
                    f"SELECT * FROM {_quote(table)}{where} ORDER BY {order} LIMIT ? OFFSET ?",
                    [*params, page_size + 1, offset],
                )
            )
        more = len(rows) > page_size
        next_token = (
            self._token(
                table=table,
                filters=filter_identity,
                config_hash=config_hash,
                offset=offset + page_size,
            )
            if more
            else ""
        )
        return rows[:page_size], next_token

    def list_source(self, request: pb.ListSourceResourcesRequest) -> pb.ListSourceResourcesResponse:
        table = _source_table(request.type)
        fields = [
            pb.ScalarField(column=item.field_name, value=item.equal_to) for item in request.filters
        ]
        rows, token = self._list(
            table=table,
            fields=fields,
            page_size=request.page_size or 100,
            page_token=request.page_token,
        )
        reply = pb.ListSourceResourcesResponse(next_page_token=token)
        for row in rows:
            record = reply.resources.add(type=request.type)
            for name in sorted(row.keys()):
                if row[name] is not None:
                    _scalar(record.fields.add(), name, row[name])
        return reply

    def list_view(self, request: pb.ListResourcesRequest) -> pb.ListResourcesResponse:
        table = _view_name(request.view)
        fields = [
            pb.ScalarField(column=item.field_name, value=item.equal_to) for item in request.filters
        ]
        rows, token = self._list(
            table=table,
            fields=fields,
            page_size=request.page_size or 100,
            page_token=request.page_token,
        )
        reply = pb.ListResourcesResponse(next_page_token=token)
        for row in rows:
            record = reply.resources.add(view=request.view)
            for name in sorted(row.keys()):
                if row[name] is not None:
                    _scalar(record.fields.add(), name, row[name])
        return reply

    def view_schema(self, request: pb.GetViewSchemaRequest) -> pb.GetViewSchemaResponse:
        """Describe only the official View allowlist; never inspect client SQL."""
        names = (
            [_view_name(request.view)]
            if request.HasField("view")
            else sorted(
                _view_name(value.number)
                for value in pb.ViewType.DESCRIPTOR.values
                if value.number > 0
            )
        )
        response = pb.GetViewSchemaResponse()
        with closing(self._connect()) as db:
            db.execute("BEGIN")
            for name in names:
                columns = list(db.execute(f"PRAGMA table_xinfo({_quote(name)})"))
                if not columns:
                    raise LookupError(f"Configuration View not found: {name}")
                enum = pb.ViewType.Value("VIEW_" + name.removesuffix("_view").upper())
                schema = response.views.add(view=enum, name=name)
                keys = _logical_keys(name)
                fields = {str(column["name"]) for column in columns if column["hidden"] == 0}
                if not set(keys).issubset(fields):
                    raise ValueError(f"View logical key missing: {name}")
                schema.logical_key_fields.extend(keys)
                for column in columns:
                    if column["hidden"] != 0:
                        continue
                    schema.columns.add(
                        name=str(column["name"]),
                        sqlite_type=str(column["type"]),
                        nullable=not bool(column["notnull"]),
                        filterable=True,
                        sortable=str(column["name"]) in keys,
                    )
        return response
