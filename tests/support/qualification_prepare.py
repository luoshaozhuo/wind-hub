"""离线准备隔离厂商工程和标准工况。仅写新目录，不启动容器、不生成凭据或签发记录。"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import secrets
import tempfile
from pathlib import Path
from typing import Any

import yaml

from tests.support.qualification_stack import ROOT, world_for
from tests.support.qualification_vendor import project_scope
from tests.support.standard_cases import control, scenarios

PROFILES = (
    ("int", "control"),
    ("d12", "three_exit"),
    ("d12", "control_matrix"),
    ("d12", "capacity"),
)
FLEET = {
    "generator",
    "storage",
    "gateway_g1",
    "gateway_g2",
    "collector",
    "sink",
    "kafka",
    "redis",
    "tdengine",
    "nats",
    "dcems-server",
}
SOAK = {"collector", "sink", "storage", "gateway_g2"}


def _save(path: Path, value: Any) -> None:
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, ensure_ascii=False, allow_nan=False)


def prepare_vendor(root: Path) -> dict[str, str]:
    """复用原厂 Compose 的镜像和配置引用，只输出测试目录和独占网络定义。"""
    from tests.support.functional_preflight import check_vendor_mount

    template = ROOT / "third_party/dc-ems/runtime/containerized/compose.yaml"
    variables = {}
    for index, (suite, profile) in enumerate(PROFILES):
        scope, subnet = project_scope(suite, profile)
        key = f"WIND_HUB_{suite.upper()}_{scope}"
        project = f"windhub-{suite}-vendor-{secrets.token_hex(10)}"
        folder = root / project
        folder.mkdir(mode=0o700)
        catalog = folder / "data.json"
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            world = world_for(Path(tmp), profile, 30, plant=subnet)
            catalog.write_bytes((world / "data.json").read_bytes())
            if profile != "capacity":
                check_vendor_mount(world, catalog, matrix=profile == "control_matrix")
        spec = yaml.safe_load(template.read_text())
        spec["name"] = project
        spec["networks"]["plant_control"] = {
            "internal": True,
            "ipam": {"config": [{"subnet": subnet + ".0/24"}]},
        }
        server = spec["services"]["dc-ems-server"]
        port = 18443 + index
        server["ports"] = [f"127.0.0.1:{port}:${{SERVER_PORT:-443}}"]
        (mount,) = [
            v
            for v in server["volumes"]
            if isinstance(v, dict) and v["target"] == "/opt/dc-ems/data.json"
        ]
        mount["source"] = "./data.json"
        if not mount["read_only"] or not all(
            s["pull_policy"] == "never" and "build" not in s for s in spec["services"].values()
        ):
            raise ValueError("unsafe vendor compose")
        _save(folder / "compose.json", spec)
        variables[key + "VENDOR_PROJECT"] = project
        variables[key + "DCEMS_URL"] = f"https://127.0.0.1:{port}"
    return variables


def validate_limits(limits: dict[str, Any]) -> None:
    """仅验证外部批准值的完整性，不根据跑分填充阈值。"""
    for profile, count, roles in (
        ("capacity", "30", FLEET),
        ("capacity", "100", FLEET),
        ("soak", "30", SOAK),
    ):
        bounds = limits[profile][count]
        if set(bounds) != roles:
            raise ValueError(f"incomplete {profile}/{count} roles")
        for role in roles:
            for name in ("max_cpu_percent", "max_rss_mib"):
                value = bounds[role][name]
                if type(value) not in (float, int) or not math.isfinite(value) or value <= 0:
                    raise ValueError(f"invalid {profile}/{count}/{role}/{name}")
    fraction = limits["min_persisted_fraction"]
    lag = limits["max_partition_lag"]
    if (
        type(fraction) not in (int, float)
        or not 0 < fraction <= 1
        or type(lag) is not int
        or lag < 0
    ):
        raise ValueError("invalid persistence or lag limit")


def expand(section: str, raw: dict[str, Any]) -> dict[str, Any]:
    """按正式测试同一生成器展开工况。预览不覆盖运行时原始绑定。"""
    from tests.e2e.test_control_matrix import _validate_phases

    prefix, start, end = {
        "scenarios": ("E2E", 1, 6),
        "control_cases": ("CTRL", 1, 6),
        "control_safety": ("CTRL", 7, 9),
    }[section]
    result: dict[str, Any] = {}
    for i in range(start, end + 1):
        key = f"{prefix}-{i:02}"
        row = raw[key]
        if not isinstance(row, dict) or not row:
            raise ValueError("empty " + key)
        if section == "scenarios":
            runs = (
                scenarios(key, row)
                if i in (2, 3, 5)
                else [{**row, "steps": [row["input_updates"]]}]
            )
            for case in runs:
                if (
                    not case["scenario_id"]
                    or not case["source"]["device_id"]
                    or not case["source"]["point_id"]
                    or not case["endpoints"]
                    or (i <= 4 and not all(case["steps"]))
                ):
                    raise ValueError("invalid " + key)
            result[key] = runs
        elif section == "control_cases":
            case = control(key, row) if i > 1 else row
            if case["id"] != key or case.get("qualification_mode", "FORMAL") != "FORMAL":
                raise ValueError("formal case required " + key)
            _validate_phases(case)
            result[key] = case
        else:
            required = {
                7: {
                    "commands",
                    "feedback",
                    "expected_lower",
                    "expected_upper",
                    "feedback_timeout_s",
                },
                8: {
                    "point",
                    "value",
                    "vendor_register",
                    "outage_hold_seconds",
                    "stale_expiration_seconds",
                },
                9: {"point", "value"},
            }
            if not required[i] <= row.keys():
                raise ValueError("incomplete " + key)
            if i == 7:
                first, second = row["commands"]
                if (
                    first["point"] != "ctrlActPow"
                    or second["point"] != first["point"]
                    or first["value"] == second["value"]
                ):
                    raise ValueError("invalid concurrent control")
            if i == 8 and (
                type(row["vendor_register"]) is not int
                or not 0 <= row["vendor_register"] <= 65535
                or min(row["outage_hold_seconds"], row["stale_expiration_seconds"]) <= 0
            ):
                raise ValueError("invalid outage")
            result[key] = row
    return result


def prepare_inputs(root: Path, bindings: dict[str, Any]) -> dict[str, str]:
    """输出实际夹具读取的三份原始绑定、展开预览和批准的资源界限。"""
    from tests.e2e.test_deployment_modes import _check_projects

    draft = bindings["deployment_modes"]
    if draft["isolated"] is not True:
        raise ValueError("isolated deployment required")
    _check_projects(draft["run_id"], draft["deployment_modes"])
    validate_limits(bindings["fleet_limits"])
    sections = ("scenarios", "control_cases", "control_safety")
    _save(root / "preview.json", {s: expand(s, bindings[s]) for s in sections})
    variables = {}
    for name in (*sections, "fleet_limits", "deployment_modes"):
        file = root / (name + ".json")
        _save(file, bindings[name])
        suffix = name.upper() + ("_DRAFT" if name == "deployment_modes" else "")
        variables["WIND_HUB_D12_" + suffix] = str(file.resolve())
    return variables


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--bindings", type=Path)
    args = parser.parse_args()
    root = args.output.resolve()
    if root.is_relative_to(ROOT):
        parser.error("external directory required")
    root.mkdir(mode=0o700)
    if args.bindings:
        variables = prepare_inputs(root, json.loads(args.bindings.read_bytes()))
    else:
        variables = prepare_vendor(root)
    _save(root / "variables.json", variables)
    _save(
        root / "digests.json",
        {
            str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob("*.json"))
        },
    )


if __name__ == "__main__":
    main()
