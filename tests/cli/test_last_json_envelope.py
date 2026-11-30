"""D6-R4 CLI JSON response parsing under log and PTY interference."""

from __future__ import annotations

import pytest

from tests.cli.e2e_util import last_json


def test_last_json_reads_multiline_and_embedded_objects() -> None:
    stdout = (
        "wind-hub> operation starting\\n"
        '{"ok": true, "details": {"old": 1}}\\n'
        "INFO: unrelated progress\\n"
        "wind-hub> {\\n"
        '  "ok": true,\\n'
        '  "details": {"latest": {"ready": true}},\\n'
        '  "items": [{"value": 7}]\\n'
        "}\\n"
        "wind-hub> "
    )
    result = last_json(stdout)
    assert result == {
        "ok": True, "details": {"latest": {"ready": True}},
        "items": [{"value": 7}],
    }


def test_last_json_rejects_truncated_latest_envelope() -> None:
    with pytest.raises(AssertionError, match="truncated"):
        last_json('{"ok": true}\\nINFO\\n{"ok": false, "broken": ')


def test_last_json_rejects_absent_complete_response() -> None:
    with pytest.raises(AssertionError, match="no complete"):
        last_json('noise\\n{"bad": 3')
