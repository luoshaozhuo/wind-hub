"""全仓 RPC 边界与命名约束。
证明：
- generated protobuf（``*_pb2`` / ``*_pb2_grpc``）只出现在允许的边界区域；
- application/domain 不直接引用 protobuf 生成物；
- 旧 ``application.usecase`` 容器与旧 ``*UseCase`` 类名在全仓生产代码无残留。
扫描基于源码文本与前缀白名单，不绑定精确文件数量。
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

pytestmark = pytest.mark.module

REPO_ROOT = Path(__file__).resolve().parents[3]
SRC_ROOT = REPO_ROOT / "src"

# generated protobuf 允许出现的前缀（相对 src/）：
# grpc inbound/outbound adapter、core rpc codec 与生成物自身、
# cli 出站 RPC client 边界、sink_service 的 gRPC
# inbound server 与 gRPC 下行 sink adapter。
_ALLOWED_PB2_PREFIXES = (
    # Generated contracts and transport codecs.
    "contracts/",
    "core/infrastructure/",
    # Shared Configuration DTO-to-domain adapter; never Core Domain itself.
    "core/configuration/",
    # Top-level process composition roots own wire server registration.
    "collector/main.py",
    "commander/main.py",
    "sink_service/main.py",
    "storage_service/main.py",
    "industrial_gateway/main.py",
    "data_generator/main.py",
    "configuration_service/infrastructure/",
    "configuration_service/main.py",
    # Deployment shares an outbound Configuration RPC adapter, never a wire-facing domain.
    "deployment/infrastructure/",
    # DTO translation and all actual transport adapters are infrastructure.
    "collector/infrastructure/",
    "commander/infrastructure/",
    "sink_service/infrastructure/",
    "storage_service/infrastructure/",
    "industrial_gateway/infrastructure/",
    "data_generator/infrastructure/",
    "energy_manager/infrastructure/",
    "energy_manager/bootstrap.py",
    "energy_manager/main.py",
    # EE 注册根、传输和快照适配器。Web 仅有三个明确的传输/编解码入口。
    "energy_evaluator/main.py",
    "energy_evaluator/infrastructure/adapters/",
    "energy_evaluator/infrastructure/service.py",
    "energy_evaluator/infrastructure/ingestion.py",
    "energy_evaluator/infrastructure/replay.py",
    "web_server/infrastructure/adapters/outbound/config_codec.py",
    "web_server/infrastructure/adapters/outbound/rpc.py",
    "web_server/infrastructure/adapters/inbound/stream.py",
    # CLI is an RPC client, never a cross-imported business process.
    "cli/",
)

# application/domain 一律不感知 wire 形态。
_NO_PB2_PREFIXES = (
    "energy_manager/application/",
    "energy_manager/domain/",
    "energy_evaluator/application/",
    "energy_evaluator/domain/",
    "web_server/application/",
    "web_server/domain/",
    "collector/application/",
    "collector/domain/",
    "commander/application/",
    "commander/domain/",
    "industrial_gateway/application/",
    "industrial_gateway/domain/",
    "data_generator/application/",
    "data_generator/domain/",
    "sink_service/application/",
    "sink_service/domain/",
    "storage_service/application/",
    "storage_service/domain/",
)

_LEGACY_USECASE_NAMES = (
    "QueryUseCase",
    "TaskUseCase",
    "CommandUseCase",
    "ReadUseCase",
    "DiagnosticUseCase",
)


def _source_files() -> list[Path]:
    return [
        path
        for path in SRC_ROOT.rglob("*.py")
        if "__pycache__" not in path.parts and "_pb2" not in path.name
    ]


def _relative(path: Path) -> str:
    return path.relative_to(SRC_ROOT).as_posix()


def test_pb2_only_in_allowed_zones() -> None:
    """引用 pb2 只允许在配置/传输适配层和进程装配根，不得进入业务层。"""
    offenders = [
        _relative(path)
        for path in _source_files()
        if "_pb2" in path.read_text(encoding="utf-8")
        and not _relative(path).startswith(_ALLOWED_PB2_PREFIXES)
    ]
    assert offenders == []


def test_application_and_domain_free_of_pb2() -> None:
    """application/domain 源码不出现 pb2 引用（包括注释与字符串）。"""
    offenders = [
        _relative(path)
        for path in _source_files()
        if _relative(path).startswith(_NO_PB2_PREFIXES)
        and "_pb2" in path.read_text(encoding="utf-8")
    ]
    assert offenders == []


def test_no_application_usecase_imports() -> None:
    """旧 application.usecase 容器路径在全仓生产代码无残留。"""
    offenders = [
        _relative(path)
        for path in _source_files()
        if "application.usecase" in path.read_text(encoding="utf-8")
    ]
    assert offenders == []


def test_no_legacy_usecase_class_names() -> None:
    """泛化 *UseCase 旧类名在全仓生产代码无残留。"""
    offenders = [
        (_relative(path), name)
        for path in _source_files()
        for name in _LEGACY_USECASE_NAMES
        # 词边界匹配：DiffConfigUseCase 等带语义前缀的用例名不算旧名残留。
        if re.search(rf"(?<![A-Za-z0-9_]){name}(?![A-Za-z0-9_])", path.read_text(encoding="utf-8"))
    ]
    assert offenders == []


def test_business_logic_does_not_operate_on_wire_messages() -> None:
    """即使从配置或辅助模块间接得到消息，计算层也不得自行操作其传输方法。"""
    import ast

    methods = {
        "HasField",
        "WhichOneof",
        "SerializeToString",
        "FromString",
        "CopyFrom",
        "ClearField",
        "FromMilliseconds",
        "ToMilliseconds",
        "Unpack",
    }
    violations = []
    for path in (
        "energy_evaluator/domain/services/continuous.py",
        "energy_evaluator/domain/services/tracking.py",
        "energy_evaluator/domain/services/events.py",
        "energy_evaluator/infrastructure/persistence/tasks.py",
        "web_server/infrastructure/adapters/inbound/energy.py",
        "web_server/infrastructure/adapters/inbound/policies.py",
        "commander/application/config_manager.py",
        "storage_service/application/runtime_config.py",
    ):
        for node in ast.walk(ast.parse((SRC_ROOT / path).read_text(encoding="utf-8"))):
            if isinstance(node, ast.Attribute) and node.attr in methods:
                violations.append((path, node.lineno, node.attr))
    assert not violations


def test_business_dependency_direction() -> None:
    """检查本模块反向依赖、领域技术依赖及嵌套导入的私有符号。"""
    import ast

    errors: list[str] = []
    for path in _source_files():
        module, *parts = path.relative_to(SRC_ROOT).parts
        if not parts or module == "contracts":
            continue
        layer = parts[0]
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not isinstance(node, ast.ImportFrom | ast.Import):
                continue
            if isinstance(node, ast.ImportFrom):
                base = node.module or ""
                if node.level:
                    base = ".".join([module, *parts[: -node.level], base]).rstrip(".")
                targets = [base, *(f"{base}.{alias.name}" for alias in node.names)]
            else:
                targets = [alias.name for alias in node.names]
            for target in targets:
                root, _, rest = target.partition(".")
                wrong = layer == "domain" and root in {
                    "grpc",
                    "aiokafka",
                    "fastapi",
                    "sqlite3",
                    "starlette",
                    "redis",
                    "google",
                }
                if root == module and layer in {"application", "domain"}:
                    wrong |= rest.split(".")[0] in (
                        {"application", "infrastructure"}
                        if layer == "domain"
                        else {"infrastructure"}
                    )
                if (
                    root != module
                    and (SRC_ROOT / root).is_dir()
                    and rest.split(".")[-1].startswith("_")
                ):
                    wrong = True
                if layer in {"domain", "application"} and root == "contracts" and "_pb2" in rest:
                    wrong = True
                if wrong:
                    errors.append(f"{_relative(path)}:{node.lineno} -> {target}")
    assert not errors


def test_service_import_cycles() -> None:
    """含延迟导入的模块图必须能按依赖排序。"""
    import ast
    from graphlib import TopologicalSorter

    for module in ("web_server", "energy_evaluator", "deployment", "configuration_service"):
        files = {
            ".".join(p.relative_to(SRC_ROOT).with_suffix("").parts): p
            for p in (SRC_ROOT / module).rglob("*.py")
        }
        graph: dict[str, set[str]] = {}
        for name, path in files.items():
            edges = graph.setdefault(name, set())
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.ImportFrom):
                    base = node.module or ""
                    if node.level:
                        base = ".".join([*name.split(".")[: -node.level], base]).rstrip(".")
                    edges.update(
                        k
                        for k in [base, *(f"{base}.{alias.name}" for alias in node.names)]
                        if k in files
                    )
                if isinstance(node, ast.Import):
                    edges.update(a.name for a in node.names if a.name in files)
        tuple(TopologicalSorter(graph).static_order())


def test_adapter_data_flow_boundaries() -> None:
    """防止计算时间回读、配置分支穿透和审批写库回流。"""
    import ast

    forbidden = {
        "energy_evaluator/infrastructure/ingestion.py": (".detail.summary.window",),
        "energy_evaluator/infrastructure/replay.py": (".detail.summary.window",),
        "commander/application/config_manager.py": (".config.commander",),
        "storage_service/application/runtime_config.py": (".config.storage",),
        "web_server/infrastructure/adapters/outbound/config_codec.py": (
            ".execute",
            ".executemany",
            ".executescript",
        ),
    }
    violations = []
    for relative, suffixes in forbidden.items():
        tree = ast.parse((SRC_ROOT / relative).read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Attribute) and ast.unparse(node).endswith(suffixes):
                violations.append((relative, node.lineno, ast.unparse(node)))
    assert not violations


def test_component_entry_points() -> None:
    """开发视图列出的运行职责应当可定位到实际实现。"""
    for module, prefix in (("web_server", "Web_Server"), ("energy_evaluator", "EnergyEvaluator")):
        (design,) = (REPO_ROOT / "docs/design").glob(f"{prefix}_软件设计_v*.md")
        view = design.read_text(encoding="utf-8").split("\n## 5.4 ", 1)[1].split("\n#", 1)[0]
        paths = re.findall(r"\| `([^\x60]+\.py)` \|", view)
        assert paths and len(paths) == len(set(paths))
        for path in paths:
            assert (SRC_ROOT / module / path).is_file(), path
