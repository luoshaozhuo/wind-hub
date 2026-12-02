"""Static deployment contract checks; these do not replace real three-exit E2E."""

from __future__ import annotations

from pathlib import Path

import yaml


REPO_ROOT = Path(__file__).resolve().parents[2]
BUSINESS = {
    "collector-realtime",
    "collector-reliable",
    "sink",
    "storage",
    "commander",
    "gateway-g1",
    "gateway-g2",
    "data-generator",
}


def _compose() -> dict[str, object]:
    document = yaml.safe_load(
        (REPO_ROOT / "deploy" / "compose.yaml").read_text(encoding="utf-8")
    )
    assert isinstance(document, dict)
    return document


def test_full_chain_business_uses_one_image_and_configuration_endpoint() -> None:
    document = _compose()
    services = document["services"]
    assert isinstance(services, dict)
    assert BUSINESS <= services.keys()

    images: set[str] = set()
    for name in BUSINESS:
        service = services[name]
        assert isinstance(service, dict)
        images.add(service["image"])
        environment = service["environment"]
        assert isinstance(environment, dict)
        assert environment["CONFIGURATION_ENDPOINT"] == "configuration:50051"
        assert environment["SERVICE_ID"], name
    assert len(images) == 1
    assert "@sha256:" in next(iter(images)) or "${WINDHUB_IMAGE:" in next(iter(images))


def test_full_chain_gateway_network_roles_are_distinct() -> None:
    # 收敛契约（industrial_gateway 设计 v1_60 / 容器化部署 v1_3）：
    # Gateway1 承担 DCEMS 场站控制（plant_control），Gateway2 承担设备侧源协议
    # （device_field）；两者均接 windhub 管理 Bridge。
    services = _compose()["services"]
    g1 = services["gateway-g1"]["networks"]
    g2 = services["gateway-g2"]["networks"]
    assert set(g1) == {"windhub", "plant_control"}
    assert set(g2) == {"windhub", "device_field"}
    assert g1["plant_control"]["ipv4_address"]
    assert g2["device_field"]["ipv4_address"]


def test_configuration_is_separately_managed_and_not_a_business_service() -> None:
    services = _compose()["services"]
    assert "configuration" in services
    assert "configuration" not in BUSINESS
    assert "cli" in services
    assert "management" in services["cli"]["profiles"]
    assert services["configuration"]["command"][:2] == ["serve", "configuration"]
