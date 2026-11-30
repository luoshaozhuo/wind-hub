"""Commander internal Bearer system test configuration with precise Deployment pin."""

from __future__ import annotations

from pathlib import Path
from uuid import uuid4

import yaml

from tests.commander.grpc_harness import IDENTITIES, Pki
from tests.support.fencing_authority import FencingAuthorityProcess

_SHIPPED = (
    Path(__file__).resolve().parents[2] / "configs" / "services" / "service_commander_v1.4.0.yaml"
)


def write_commander_service(
    root: Path,
    config_tree: Path,
    pki: Pki,
    *,
    grpc_port: int,
    recovery: dict[str, object] | None = None,
) -> Path:
    """Generate a Service configuration using the production Bearer caller model.

    ``recovery`` 是外部 fencing Authority 的连接设置；原生控制设备在启动边界
    必须持有外部隔离证明，因此含原生写的系统夹具必须提供该段。
    """
    root = root.resolve()
    tree = config_tree.resolve(strict=True)
    if not tree.is_relative_to(root):
        raise ValueError("Commander shared configuration must reside under the test root")
    devices = tree / "instances" / "device_system_v1.0.0.yaml"
    templates = tree / "templates"
    if not devices.is_file() or not templates.is_dir():
        raise ValueError("Commander shared instances/templates are unavailable")
    document = yaml.safe_load(_SHIPPED.read_text(encoding="utf-8"))
    if not isinstance(document, dict):
        raise ValueError("invalid shipped Commander service settings")
    # The archived v1.4.0 YAML is a legacy source fixture, not a valid
    # runtime Service. Select the current schema explicitly for this test root.
    document["schema_version"] = 3
    document["file_version"] = "1.4.0"
    document["config_sources"] = {"instances": {"devices": "system"}}
    document["grpc"] = {
        "listen_host": "127.0.0.1",
        "listen_port": grpc_port,
        "max_active_rpcs": 256,
    }
    document["security"] = {
        "callers": [
            {
                "caller_id": IDENTITIES["ops"][1],
                "token_env": "WIND_HUB_TEST_COMMANDER_OPS_TOKEN",
                "permissions": ["query", "control", "reload", "recover"],
            }
        ],
    }
    if recovery is not None:
        document["security"]["recovery"] = recovery
    state_dir = root / "state"
    state_dir.mkdir(parents=True, exist_ok=True)
    document["repository"]["sqlite_path"] = str(state_dir / "commander.sqlite3")
    document["repository"]["max_storage_bytes"] = 1073741824
    document["repository"]["reserved_storage_bytes"] = 67108864
    document["audit"]["nats_servers"] = ["nats://127.0.0.1:1"]
    document["audit"]["stream"] = f"CMD_E2E_{uuid4().hex[:12]}"
    document["audit"]["subject"] = f"commander.e2e.{uuid4().hex[:8]}"
    service_dir = tree / "services"
    service_dir.mkdir(parents=True, exist_ok=True)
    service_file = service_dir / "service_commander_v1.4.0.yaml"
    service_file.write_text(yaml.safe_dump(document, sort_keys=False), encoding="utf-8")
    deployment = tree / "deployments" / "deployment_commander-system_v1.0.0.yaml"
    deployment.parent.mkdir(parents=True, exist_ok=True)
    deployment.write_text(
        yaml.safe_dump(
            {
                "schema_version": 1,
                "file_version": "1.0.0",
                "deployment_id": "commander-system",
                "services": {"commander": {"config_id": "commander", "file_version": "1.4.0"}},
                "instances": {"device": {"system": {"file_version": "1.0.0"}}},
            },
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    return service_file


def start_commander_fencing(
    root: Path,
    pki: Pki,
    *,
    instance_id: str = "commander-system",
) -> tuple[FencingAuthorityProcess, dict[str, object]]:
    """为含原生控制设备的系统夹具启动外部 fencing Authority。

    启动边界要求原生写设备持有外部隔离证明；系统夹具用独立进程 HTTPS/mTLS
    模拟 Authority 提供该证明（隔离语义明确，不冒充真实物理隔离）。
    """
    authority = FencingAuthorityProcess(
        root / "fencing-authority",
        ca_cert=pki.tmp / "ca.crt",
        server_cert=pki.tmp / "authority.crt",
        server_key=pki.tmp / "authority.key",
    )
    recovery = {
        "url": authority.url,
        "instance_id": instance_id,
        "ca_cert": str(pki.tmp / "ca.crt"),
        "client_cert": str(pki.tmp / "ops.crt"),
        "client_key": str(pki.tmp / "ops.key"),
        "timeout_seconds": 5.0,
    }
    return authority, recovery


def commander_client_env(pki: Pki) -> dict[str, str]:
    """Provide the named Commander caller credential, never certificate paths."""
    return {
        "WIND_HUB_TEST_COMMANDER_OPS_TOKEN": "commander-system-" + "a" * 40,
        "WIND_HUB_COMMANDER_TOKEN": "commander-system-" + "a" * 40,
    }
