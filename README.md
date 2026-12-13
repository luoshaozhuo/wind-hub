# wind-hub

风光储场站的工业数据采集、实时/可靠分发、历史存储及设备控制系统。生产运行配置统一由 Configuration Service 的 SQLite 数据库管理，业务进程通过 gRPC 获取配置。

## 系统组成

| 模块 | 入口 | 职责 |
|---|---|---|
| Core | `src/core/` | 共享领域模型、协议与通用基础设施，不包含业务进程 |
| Contracts | `src/contracts/` | Protobuf 与跨进程 RPC/消息契约 |
| Configuration Service | `wind-hub-configuration-service` | SQLite 配置、运行 DTO、CRUD、数据库维护与 gRPC |
| Collector | `wind-hub-collector` | 工业数据采集与实时/可靠消息发布 |
| Sink Service | `wind-hub-sink-service` | 将采集数据分发至 Redis、G1/Modbus 和 Kafka |
| Storage Service | `wind-hub-storage-service` | Kafka 消费、TDengine 宽表持久化与查询 |
| Industrial Gateway | `wind-hub-gateway` | G1 工业输出/控制输入、G2 设备侧协议接入 |
| Commander | `wind-hub-commander` | 控制任务受理、Fencing、执行及反馈 |
| Data Generator | `wind-hub-data-generator` | 风机、光伏、储能及电网仿真数据与控制响应 |
| CLI | `wind-hub` | 操作业务 Compose 部署、配置及运维命令 |

所有第一方模块源码位于 `src/`；禁止将 `deploy/` 当作第二份业务源码树。模块进程间使用正式 Contracts，不能直接 import 对方业务进程包。第三方 DCEMS 保持不可变。

## 端到端数据与控制

```mermaid
flowchart LR
    DG["Data Generator"] --> G2["G2"]
    G2 --> COL["Collector"]
    COL --> NATS["NATS / JetStream"]
    NATS --> SINK["Sink"]
    SINK --> REDIS["Redis"]
    SINK --> G1["G1 / Modbus"]
    SINK --> KAFKA["Kafka"]
    KAFKA --> STORAGE["Storage"]
    STORAGE --> TD["TDengine"]
    G1 --> DCEMS["DCEMS"]
    DCEMS --> G1
    G1 --> CMD["Commander"]
    CMD --> G2
```

完整 E2E 以真实 Data Generator 为源，并分别验证 Redis、DCEMS/G1-Modbus、Kafka/Storage/TDengine 三出口及 DCEMS 控制后的 Generator 反馈。缺失真实 Vendor、协议网络或许可证时必须明确标记 `BLOCKED`；不得使用 Mock/Fake/Stub 冒充完整链路。

## 开发环境

后端仅支持 Python 3.12.x，推荐使用 Ubuntu/WSL 和 Poetry。仓库依赖由 `pyproject.toml`、`poetry.lock` 确定。

```bash
conda create -n wind-hub python=3.12
conda activate wind-hub
poetry install --with dev --all-extras
python3 scripts/dev.py env
```

本地私有运行参数可保存为根目录 `.env.local`，该文件必须保持未跟踪；它不负责解释器激活，也不得保存为正式业务配置。正式部署环境模板为 `deploy/env.example`，真实令牌和密码不得提交。

## 容器部署

唯一标准业务配置 Seed 为 `deploy/windhub_configuration.sqlite3`；Configuration 启动时仅在持久运行数据库不存在时从 Seed 初始化。业务模块只能从 Configuration gRPC 获取运行 DTO。部署入口统一使用 `deploy/compose.yaml`；`release/` 为部署产物，不是第二份源码或配置权威。

在真实部署前，必须验证场站网段、两个 macvlan 工业网络、第三方基础设施与 DCEMS 许可。Configuration 在独立 Compose Project 中先启动，随后启动业务进程；CLI 只管理业务 Project，不负责 Configuration 和 Vendor 生命周期。

```bash
cd deploy
cp env.example .env
# 先编辑 .env；创建并核验 windhub、device_field、plant_control 网络
docker compose --env-file .env -p windhub-config -f compose.yaml up -d --no-deps configuration
docker compose --env-file .env -p windhub-business -f compose.yaml up -d --no-deps \
  collector-realtime collector-reliable sink storage commander gateway-g1 gateway-g2 data-generator
docker compose --env-file .env -p windhub-cli -f compose.yaml run --rm --no-deps cli --help
```

上列命令是部署顺序示例，不代表默认 Seed 已启用全部 Service/Task 或现场网络已就绪。完整环境安装、网络、密钥、资源核验、备份与恢复参见 `deploy/USAGE.txt` 和 `docs/design/Deployment_软件设计_v1_0.md`。

标准 Seed 的只读验证：

```bash
python -m scripts.deployment.align_standard_seed --source deploy/windhub_configuration.sqlite3 --verify
```

Seed 修订只允许在隔离开发分支、经过事务性检查后执行；不得用默认样例覆盖已有运行数据库。

## 测试体系

正式测试规范以 `docs/design/wind-hub_总体逻辑架构设计_v2_7.md` 第 6 章为准，跨模块场景以 `docs/design/wind-hub_跨模块测试设计_v2_21.md` 为准。

测试按模块业务能力、`tests/cross_module/`、`tests/e2e/`、`tests/scripts/`、共享 Fixture 与 support 归属。每个 pytest 实例恰有一个范围 marker（`unit`、`module`、`cross_module`、`e2e`）及一个目标 marker（`functional`、`performance`、`reliability`）；协议、真实服务、硬件与环境要求为辅助标记。禁止 `tests/current_*/`、`tests/src/` 和按旧测试层级划分的目录。

```bash
python scripts/check_test_structure.py
python -m pytest tests --collect-only -q
python scripts/ci_gate.py fast --part backend-static
python scripts/ci_gate.py fast --part backend-tests --targets functional
```

性能、可靠性及完整真实 E2E 的资格测试依据对应环境及正式测试矩阵执行。未执行或环境缺失不得宣称 PASS；性能目标未经正式冻结时只报告有效测量值。

## 安全要求

Configuration 管理员权限与业务服务只读配置访问分离；各模块按设计要求使用 Bearer 鉴权。敏感凭据通过受控运行环境传入，不写入 Git、日志或测试证据。工业控制网络、Docker Socket 和第三方服务必须按部署设计隔离，不能直接暴露公网。

## 设计文件

模块、Common 公共接口、部署和测试设计统一位于 `docs/design/`；业务模块设计已递进至 `v2_3`；Common v1_0、软件设计模板 v1_10、总体架构 v2_3 和 EnergyManager v1_15 保留冻结版本。已删除 Contracts 独立设计书；公共接口由 Common 设计、模块专属接口由各模块第九章负责，线协议源码仍由 `src/contracts/*.proto` 统一管理。Common 八项是目标契约，现行 Proto 仅有六项公共 RPC，差异和未实施项目见 `docs/audit/design_contract_gap_20261205.csv`，不得将设计完成视为代码已实现。
