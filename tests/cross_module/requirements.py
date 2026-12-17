"""真实 INT 分段的最小运行角色，供部署预检与测试共用。"""

REQUIRED_ROLES: dict[str, tuple[str, ...]] = {
    "XMOD-TC-001-01": (
        "configuration",
        "generator",
        "gateway_g2",
        "collector",
        "nats",
        "sink",
        "redis",
    ),
    "XMOD-TC-003-01": (
        "configuration",
        "generator",
        "gateway_g2",
        "collector",
        "nats",
        "sink",
        "kafka",
        "storage",
        "tdengine",
    ),
    "XMOD-TC-004-01": (
        "configuration",
        "generator",
        "gateway_g2",
        "gateway_g1",
        "commander",
        "dcems",
        "collector",
        "nats",
        "sink",
    ),
}

DATA_SEGMENTS = ("XMOD-TC-001-01", "XMOD-TC-003-01")


def segment_issues(roles: object, segments: object, selected: tuple[str, ...]) -> list[str]:
    """按指定分段检查角色与协议，不输出清单内容。"""
    errors = []
    for tc in selected:
        for role in REQUIRED_ROLES[tc]:
            if not isinstance(roles, dict) or not isinstance(roles.get(role), dict):
                errors.append(f"{tc}: missing {role}")
        segment = segments.get(tc) if isinstance(segments, dict) else None
        protocols = segment.get("protocols") if isinstance(segment, dict) else None
        for protocol in ("modbus", "ads", "iec104"):
            variant = protocols.get(protocol) if isinstance(protocols, dict) else None
            if not isinstance(variant, dict) or variant.get("protocol") != protocol:
                errors.append(f"{tc}: missing {protocol}")
    return errors
