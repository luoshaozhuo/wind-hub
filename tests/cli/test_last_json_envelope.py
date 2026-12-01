"""D6-R4 CLI JSON response parsing under log and PTY interference."""

from __future__ import annotations

import pytest

from tests.cli.e2e_util import last_json


def test_last_json_reads_multiline_and_embedded_objects() -> None:
    stdout = (
        "wind-hub> operation starting\n"
        '{"ok": true, "details": {"old": 1}}\n'
        "INFO: unrelated progress\n"
        "wind-hub> {\n"
        '  "ok": true,\n'
        '  "details": {"latest": {"ready": true}},\n'
        '  "items": [{"value": 7}]\n'
        "}\n"
        "wind-hub> "
    )
    result = last_json(stdout)
    assert result == {
        "ok": True,
        "details": {"latest": {"ready": True}},
        "items": [{"value": 7}],
    }


def test_last_json_rejects_truncated_latest_envelope() -> None:
    with pytest.raises(AssertionError, match="truncated"):
        last_json('{"ok": true}\nINFO\n{"ok": false, "broken": ')


def test_last_json_rejects_absent_complete_response() -> None:
    with pytest.raises(AssertionError, match="no complete"):
        last_json('noise\n{"bad": 3')


def test_last_json_prefers_the_last_complete_response() -> None:
    """多个完整响应：取最后一个，不回退到先前响应。"""
    stdout = (
        '{"schema_version": 1, "command": "first"}\n'
        "INFO: between responses\n"
        '{"schema_version": 1, "command": "second"}'
    )
    assert last_json(stdout)["command"] == "second"


def test_last_json_rejects_truncated_envelope_after_pty_prompt() -> None:
    """PTY 提示符后的截断尾部（同一行）不得误判为先前响应成功。"""
    with pytest.raises(AssertionError, match="truncated"):
        last_json('{"ok": true}\nwind-hub> {"ok": false, "broken": ')


def test_last_json_rejects_truncated_outer_hiding_complete_nested() -> None:
    """截断的外层对象内含完整嵌套对象：嵌套片段不得被当作最终响应。"""
    with pytest.raises(AssertionError, match="truncated"):
        last_json('{"ok": 1}\n{"outer": {"inner": 2}, "cut": ')


def test_last_json_rejects_truncated_multiline_tail() -> None:
    """多行 JSON 的截断尾部（含嵌套未闭合）同样必须拒绝。"""
    stdout = '{"ok": true}\n{\n  "ok": false,\n  "details": {\n    "x": 1\n'
    with pytest.raises(AssertionError, match="truncated"):
        last_json(stdout)


def test_last_json_survives_log_interference_with_braces() -> None:
    """日志干扰（含大括号噪声、提示符）不影响完整响应解析。"""
    stdout = (
        "INFO: startup complete\n"
        "DEBUG: cache {hit} ratio {100%}\n"
        '{"ok": true, "details": {"ready": true}}\n'
        "WARN: closing\n"
        "wind-hub> "
    )
    assert last_json(stdout) == {"ok": True, "details": {"ready": True}}
