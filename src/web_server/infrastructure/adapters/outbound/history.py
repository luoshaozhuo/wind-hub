"""读取 Storage 样本时逐页核对风场、点位和数据层级。"""

import base64
from typing import Any

from web_server.domain.exceptions import Reason, require
from web_server.infrastructure.adapters.outbound.rpc import call


def scalar(value: Any) -> Any:
    field = value.WhichOneof("value")
    if not field:
        return None
    if field == "payload_bytes":
        return value.payload_bytes.hex()
    return display_value(getattr(value, field))


def display_value(result: Any) -> Any:
    if isinstance(result, dict):
        require(set(result) == {"base64"}, Reason.INVALID_RECEIPT)
        return base64.b64decode(result["base64"], validate=True).hex()
    if isinstance(result, int) and abs(result) > 2**53 - 1:
        return str(result)
    return result


def samples(
    target: dict[str, Any], selection: dict[str, Any], limit: int = 50000
) -> tuple[list[Any], bool]:
    from storage_service import unpack_quality_bitmap

    token = ""
    seen: set[str] = set()
    rows = []
    while True:
        result = call(
            target, "QuerySamples", {"filter": selection, "page_size": 500, "page_token": token}
        )
        for group in result.groups:
            require(
                group.wind_farm_id == selection["wind_farm_id"]
                and group.device_id in selection["device_ids"]
                and group.data_level == 3
                and all(
                    getattr(group, k) == selection[k]
                    for k in ("point_table_id", "schema_fingerprint")
                    if k in selection
                ),
                Reason.INVALID_RECEIPT,
            )
            for record in group.rows:
                quality = unpack_quality_bitmap(record.quality, len(group.columns))
                for col, value, flag in zip(group.columns, record.values, quality, strict=True):
                    ident = col.point_id
                    require(ident in selection["point_ids"], Reason.INVALID_RECEIPT)
                    rows.append(
                        [
                            group.device_id,
                            ident,
                            col.unit,
                            record.sample_time.ToJsonString(),
                            scalar(value),
                            flag.name,
                            group.schema_fingerprint,
                            col.physical_name,
                        ]
                    )
                    require(len(rows) <= limit, Reason.TOO_LARGE, "样本过多，请缩短窗口")
        token = result.next_page_token
        if not token:
            return rows, result.complete
        require(
            token not in seen and not result.complete and len(seen) < 500, Reason.INVALID_RECEIPT
        )
        seen.add(token)
