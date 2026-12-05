"""Container resource measurements bound to an isolated Compose owner."""

from __future__ import annotations

import json
import re
import subprocess

from tests.e2e.conftest import docker_inspect

_CPU = re.compile(r"^([0-9]+(?:\.[0-9]+)?)%$")
_MEMORY = re.compile(r"^([0-9]+(?:\.[0-9]+)?)(B|KiB|MiB|GiB|TiB)$")
_FACTORS = {"B": 1 / 1024**2, "KiB": 1 / 1024, "MiB": 1, "GiB": 1024, "TiB": 1024**2}


def docker_resources(name: str, project: str) -> tuple[float, float]:
    """Return actual Docker CPU percent and memory use in MiB, never inferred."""
    docker_inspect(name, project)
    completed = subprocess.run(
        ["docker", "stats", "--no-stream", "--format", "{{json .}}", name],
        capture_output=True,
        check=True,
        text=True,
        timeout=20,
    )
    item = json.loads(completed.stdout.strip())
    cpu = _CPU.fullmatch(item["CPUPerc"].strip())
    memory = _MEMORY.fullmatch(item["MemUsage"].split("/", 1)[0].strip())
    assert cpu and memory, f"unrecognized Docker CPU or RSS result for {name}"
    return float(cpu.group(1)), float(memory.group(1)) * _FACTORS[memory.group(2)]
