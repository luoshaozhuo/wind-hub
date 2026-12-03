"""测试专用的合成语义身份（不替代真实 Protobuf 身份计算）。

纯单元测试可为虚构 PointTable/Device 指派稳定、合法的内容哈希形态；
真实集成测试仍必须通过生产 point_table_identity/device_config_identity
计算实际配置内容的身份，不可调用本函数伪造真实来源。
"""

from __future__ import annotations

import hashlib


def synthetic_point_table_id(label: str) -> str:
    """为独立单元测试的虚构点表生成稳定合法身份。"""
    if not label:
        raise ValueError("point table label required")
    return "pt_" + hashlib.sha256(label.encode("utf-8")).hexdigest()


def synthetic_device_config_id(label: str) -> str:
    """为独立单元测试的虚构设备配置生成稳定合法身份。"""
    if not label:
        raise ValueError("device config label required")
    return "dev_" + hashlib.sha256(label.encode("utf-8")).hexdigest()
