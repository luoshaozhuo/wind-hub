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
    services = _compose()["services"]
    source = services["gateway-g1"]["networks"]
    target = services["gateway-g2"]["networks"]
    assert set(source) == {"windhub", "device_field"}
    assert set(target) == {"windhub", "plant_control"}
    assert source["device_field"]["ipv4_address"]
    assert target["plant_control"]["ipv4_address"]


def test_configuration_is_separately_managed_and_not_a_business_service() -> None:
    services = _compose()["services"]
    assert "configuration" in services
    assert "configuration" not in BUSINESS
    assert "cli" in services
    assert "management" in services["cli"]["profiles"]
    assert services["configuration"]["command"][:2] == ["serve", "configuration"]
