"""在专用仿真引擎清理明确列出的测试项目，输出本机资源配置。"""

import argparse
import json
import re
import subprocess


def docker(*args: str) -> str:
    return subprocess.check_output(["docker", *args], text=True).strip()


def resources(memory: int, cpus: int, profile: str) -> dict[str, int]:
    limit, cores = {"baseline": (768, 2), "functional": (2048, 4), "comparison": (4096, 4)}[profile]
    if memory < limit * 8 * 1024**2 or cpus < cores * 2:
        raise ValueError("insufficient engine resources for selected profile")
    return {
        "AR150_TD_MIB": limit,
        "AR150_TD_CPUS": cores,
        "AR150_GUARD_MIB": 690 if limit == 768 else limit * 9 // 10,
    }


def inventory(projects: list[str], networks: list[str]) -> dict[str, list[str]]:
    if not projects or any(
        not re.fullmatch(r"(?:ar\d{2,}|dc-ems|wind-hub-r5)[a-z0-9_-]*", p) for p in projects
    ):
        raise ValueError("invalid simulation project")
    if any(
        n != "plant_control"
        and not any(n.startswith(p + "-") and re.fullmatch(r"[a-z0-9_-]+", n) for p in projects)
        for n in networks
    ):
        raise ValueError("unscoped network")
    result = {}
    for kind in ("container", "network", "volume"):
        names = set()
        for project in projects:
            names.update(
                docker(
                    kind,
                    "ls",
                    *(["-a"] if kind == "container" else []),
                    "--format",
                    "{{.Names}}" if kind == "container" else "{{.Name}}",
                    "--filter",
                    f"label=com.docker.compose.project={project}",
                ).splitlines()
            )
        if kind == "network":
            names.update(
                set(networks).intersection(
                    docker("network", "ls", "--format", "{{.Name}}").splitlines()
                )
            )
        result[kind] = sorted(names)
    for network in result["network"]:
        endpoints = (
            json.loads(docker("network", "inspect", "--format", "{{json .Containers}}", network))
            or {}
        )
        if any(e["Name"] not in result["container"] for e in endpoints.values()):
            raise ValueError(f"unlisted endpoints on {network}")
    return result


def clean(projects: list[str], networks: list[str], apply: bool) -> None:
    plan = inventory(projects, networks)
    print(json.dumps(plan), flush=True)
    if apply:
        for kind, names in plan.items():
            if names:
                if kind == "container":
                    docker("container", "stop", "--timeout", "30", *names)
                docker(kind, "rm", *(["-v"] if kind == "container" else []), *names)
        if any(inventory(projects, networks).values()):
            raise RuntimeError("test resources remain")


def create_plant() -> str:
    """按原厂固定名称新建专用网络，禁止接管同名旧网络。"""
    if "plant_control" in docker("network", "ls", "--format", "{{.Name}}").splitlines():
        raise ValueError("plant_control already exists")
    identity = docker(
        "network",
        "create",
        "--internal",
        "--subnet",
        "192.168.50.0/24",
        "--label",
        "windhub.test=dc-ems",
        "plant_control",
    )
    if (
        not re.fullmatch("[0-9a-f]{64}", identity)
        or docker("network", "inspect", "--format", "{{.Name}} {{.Internal}}", identity)
        != "plant_control true"
    ):
        raise RuntimeError("plant network not isolated")
    return identity


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--project", action="append")
    mode.add_argument("--create-plant", action="store_true")
    parser.add_argument("--network", action="append", default=[])
    parser.add_argument("--apply", action="store_true")
    mode.add_argument("--profile", choices=("functional", "baseline", "comparison"))
    args = parser.parse_args()
    if args.profile:
        mem, cpu = map(int, docker("info", "--format", "{{.MemTotal}} {{.NCPU}}").split())
        for key, value in resources(mem, cpu, args.profile).items():
            print(f"{key}={value}")
    elif args.project:
        clean(args.project, args.network, args.apply)
    else:
        print(create_plant())
