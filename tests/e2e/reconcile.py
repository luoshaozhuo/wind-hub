"""One-to-one physical sample reconciliation; never count one row repeatedly.

Source time, physical point identity, quality and numeric value must agree.
Suitable for reliable Kafka->TDengine and recovery coverage accounting.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from datetime import datetime
from typing import Any


def reconcile_persisted(
    source: Sequence[dict[str, Any]],
    persisted: Sequence[dict[str, Any]],
    *,
    max_time_error_seconds: float,
    relative_value_error: float,
) -> dict[str, Any]:
    if not 0 <= max_time_error_seconds <= 1:
        raise ValueError("physical Storage time tolerance must be <= 1 second")
    if not 0 <= relative_value_error <= 0.1:
        raise ValueError("relative numeric tolerance must be <= 10 percent")
    if not source:
        raise ValueError("source truth set must not be empty")

    keys = ("device_id", "point_id", "quality")
    for sample in (*source, *persisted):
        assert all(isinstance(sample[k], str) and sample[k] for k in keys)
        assert isinstance(sample["time"], datetime) and sample["time"].tzinfo is not None
        assert isinstance(sample["value"], int | float) and math.isfinite(sample["value"])

    truth = sorted(source, key=lambda item: item["time"])
    seen_rows: set[tuple[Any, ...]] = set()
    indexed: list[dict[str, Any]] = []
    duplicates = 0
    for row in persisted:
        identity = (*[row[k] for k in keys], row["time"], row["value"])
        if identity in seen_rows:
            duplicates += 1
            continue
        seen_rows.add(identity)
        indexed.append(row)

    unused = set(range(len(indexed)))
    matched = 0
    unmatched: list[dict[str, Any]] = []
    for truth_row in truth:
        candidates = [
            (abs((indexed[pos]["time"] - truth_row["time"]).total_seconds()), pos)
            for pos in unused
            if all(indexed[pos][key] == truth_row[key] for key in keys)
            and abs((indexed[pos]["time"] - truth_row["time"]).total_seconds())
            <= max_time_error_seconds
            and math.isclose(
                indexed[pos]["value"],
                truth_row["value"],
                rel_tol=relative_value_error,
                abs_tol=0.001,
            )
        ]
        if not candidates:
            unmatched.append(truth_row)
            continue
        _, selected = min(candidates)
        unused.remove(selected)
        matched += 1

    def nearest(item: dict[str, Any]) -> dict[str, Any] | None:
        same = (
            row
            for row in indexed
            if row["device_id"] == item["device_id"] and row["point_id"] == item["point_id"]
        )
        row = min(same, key=lambda r: abs(r["time"] - item["time"]), default=None)
        if row is None:
            return None
        return {
            "time": row["time"].isoformat(),
            "delta_ms": (row["time"] - item["time"]).total_seconds() * 1000,
            "quality": row["quality"],
            "value": row["value"],
        }

    assert matched + len(unmatched) == len(truth)
    return {
        "truth_count": len(truth),
        "persisted_count": len(indexed),
        "matched": matched,
        "missing": len(unmatched),
        "unmatched_persisted": len(unused),
        "duplicate_persisted": duplicates,
        "coverage_fraction": matched / len(truth),
        "missing_examples": [
            {
                "device_id": item["device_id"],
                "point_id": item["point_id"],
                "source_time": item["time"].isoformat(),
                "nearest_observation": nearest(item),
                "value": item["value"],
                "quality": item["quality"],
            }
            for item in unmatched[:20]
        ],
    }
