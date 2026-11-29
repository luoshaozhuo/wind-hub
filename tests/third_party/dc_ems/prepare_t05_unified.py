"""Create a dedicated T05 control configuration, derived from the verified T04 root.

No vendor files or T04 runtime are modified. Controls remain unarmed until
the dedicated T05 server seed has been independently validated.
"""

from __future__ import annotations

import argparse
from copy import deepcopy
from pathlib import Path

from tests.third_party.dc_ems.prepare_t04_unified import (
    WTG01_DELIVERY_POINTS,
    WTG01_MAPPINGS,
    _read,
    _write,
)
from tests.third_party.dc_ems.prepare_t04_unified import (
    prepare as prepare_t04,
)

CONTROLS = ("active_power_setpoint", "reactive_power_setpoint")
COUNT = 10


def promote_ten_turbines(root: Path) -> Path:
    """Convert the isolated T04 topology to ten executable physical WTGs."""
    config = root / "configs"
    instances = config / "instances"
    services = config / "services"

    source_devices_path = instances / "device_dcems-source_v1.0.0.yaml"
    source_devices = _read(source_devices_path)
    for index in range(1, COUNT + 1):
        device_id = f"WTG{index:02d}"
        device = source_devices["devices"][device_id]
        device["model"] = {"id": "wtg_sim_physical", "version": "1.2.0"}
        device["name"] = f"T05 physical {device_id}"
    _write(source_devices_path, source_devices)

    scenario_path = instances / "scenarios_dcems-smoke_v1.0.0.yaml"
    scenarios = _read(scenario_path)
    scenario = scenarios["scenarios"][0]
    scenario["scenario_id"] = "t05-unified-ten"
    scenario["description"] = "T05 ten physical wind turbines with actual plant control"
    scenario["models"] = {}
    original_weather = scenario["weather"]["site-wtg01"]
    scenario["devices"] = []
    for index in range(1, COUNT + 1):
        device_id = f"WTG{index:02d}"
        weather_id = f"site-wtg{index:02d}"
        scenario["devices"].append(
            {"device_id": device_id, "weather_ref": weather_id, "controller_mode": "local"}
        )
        if index > 1:
            weather = deepcopy(original_weather)
            weather["wind"]["wind_seed"] = 42 + index
            # Keep every unit below cut-out/overspeed: WTG10 at mean 10.0 latched
            # a physical fault (running_status=0) and dropped out of AGC allocation.
            weather["wind"]["wind_speed_mean"] = 7.0 + index * 0.12
            scenario["weather"][weather_id] = weather
    point_ids = tuple(scenario["gateways"][0]["variable_mapping"])
    for gateway in scenario["gateways"]:
        gateway["variable_mapping"] = {point: point for point in point_ids}
    _write(scenario_path, scenarios)

    source_path = services / "service_gateway-dcems-source_v1.0.0.yaml"
    target_path = services / "service_gateway-dcems-target_v1.0.0.yaml"
    source = _read(source_path)
    target = _read(target_path)
    source_control = deepcopy(
        next(server["control"] for server in source["servers"] if server["device_id"] == "WTG01")
    )
    target_control = deepcopy(
        next(server["control"] for server in target["servers"] if server["device_id"] == "WTG01")
    )
    for server in source["servers"]:
        server["control"] = deepcopy(source_control)
        server["control"]["simulation"]["scenario_id"] = "t05-unified-ten"
    for server in target["servers"]:
        server["control"] = deepcopy(target_control)
    _write(source_path, source)
    _write(target_path, target)

    commander_path = services / "service_commander-dcems-t04_v1.0.0.yaml"
    commander = _read(commander_path)
    commander["simulation_targets"] = {
        f"WTG{index:02d}": {
            "gateway_id": f"dcems-source-{index:02d}",
            "endpoint": "127.0.0.1:52073",
            "token_env": "WIND_HUB_E2E_COMMANDER_GATEWAY_TOKEN",
        }
        for index in range(1, COUNT + 1)
    }
    _write(commander_path, commander)

    deliveries_path = instances / "deliveries_dcems-measurement_v1.0.0.yaml"
    deliveries = _read(deliveries_path)
    for index in range(1, COUNT + 1):
        device_id = f"WTG{index:02d}"
        delivery = deliveries["deliveries"][f"dcems_wtg{index:02d}"]
        delivery["source"]["points"] = list(WTG01_DELIVERY_POINTS)
        delivery["target_mappings"] = [
            {
                "source_device_id": device_id,
                "source_point_id": source_point,
                "variable_id": target_point,
                **({"conversion": "int01_to_bool"} if source_point == "fault_status" else {}),
            }
            for source_point, target_point in WTG01_MAPPINGS
        ]
    _write(deliveries_path, deliveries)

    # Rename the four T04-specific artifacts and their references in this
    # *new* isolated root, leaving the entire original T04 root untouched.
    renames = (
        (
            "services/service_commander-dcems-t04_v1.0.0.yaml",
            "services/service_commander-dcems-t05_v1.0.0.yaml",
        ),
        (
            "services/service_data-generator-dcems-t04_v1.0.0.yaml",
            "services/service_data-generator-dcems-t05_v1.0.0.yaml",
        ),
        (
            "services/service_cli-dcems-t04_v1.0.0.yaml",
            "services/service_cli-dcems-t05_v1.0.0.yaml",
        ),
        (
            "deployments/deployment_dcems-t04_v1.0.0.yaml",
            "deployments/deployment_dcems-t05_v1.0.0.yaml",
        ),
    )
    for file in config.rglob("*.yaml"):
        original = file.read_text(encoding="utf-8")
        revised = original.replace("dcems-t04", "dcems-t05")
        revised = revised.replace("t04-unified-ten", "t05-unified-ten")
        if revised != original:
            file.write_text(revised, encoding="utf-8")
    cli = root / "state" / "cli.yaml"
    cli.write_text(
        cli.read_text(encoding="utf-8").replace("dcems-t04", "dcems-t05"),
        encoding="utf-8",
    )
    for before, after in renames:
        old_path = config / before
        if not old_path.is_file():
            raise ValueError(f"missing staged T04 config: {before}")
        old_path.rename(config / after)
    return config


def prepare(root: Path, *, nats_url: str = "nats://127.0.0.1:14222") -> Path:
    """Stage T05 into a fresh dedicated root; never overwrite an existing run."""
    root = root.resolve()
    if root.name != "dcems-t05":
        raise ValueError("T05 root must be a dedicated dcems-t05 directory")
    prepare_t04(root, nats_url=nats_url)
    return promote_ten_turbines(root)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--nats-url", default="nats://127.0.0.1:14222")
    args = parser.parse_args()
    print(prepare(args.output, nats_url=args.nats_url))


if __name__ == "__main__":
    main()
