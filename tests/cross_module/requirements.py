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
