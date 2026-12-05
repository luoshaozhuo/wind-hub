"""Core 测试按业务能力组织；层级通过 Marker 明确标识。"""

from __future__ import annotations

from pathlib import Path

import pytest

_SCOPE_MARKERS = {"unit", "module", "cross_module", "e2e"}

# 协议六类专项由 protocol/conftest 按文件名决定层级。
_PROTOCOL_SUITES = {
    "test_contract",
    "test_functional",
    "test_integration",
    "test_fault_injection",
    "test_concurrency",
    "test_stability",
    "test_config_contract",
}


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """未显式声明范围的 Core 测试使用 unit；协议专项由自身规则处理。"""
    root = Path(__file__).resolve().parent
    protocol = root / "protocol"
    for item in items:
        if not item.path.is_relative_to(root):
            continue
        existing = {marker.name for marker in item.iter_markers()}
        if _SCOPE_MARKERS & existing:
            continue
        if item.path.is_relative_to(protocol) and item.path.stem in _PROTOCOL_SUITES:
            continue
        item.add_marker(pytest.mark.unit)
