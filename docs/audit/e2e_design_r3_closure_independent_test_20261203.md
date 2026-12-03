# wind-hub 代码整改独立测试与小范围修复报告（R3 收口）

日期：2026-12-03　执行：Claude（独立复测）　交付对象：ChatGPT（剩余生产开发与最终合并裁决）

## 1. 基线 SHA

| 项 | SHA |
|---|---|
| 测试前（任务指定待测 HEAD） | `9ca0c288f2589f67812ef27ac6470b8b8e226a20` |
| 分支 | `refactor/e2e-design-r3-closure-20261203` |
| main / merge-base | `5b551c0fbb51e11e55449e169e88795b9cdd4cff`（HEAD 领先 74 提交，main 无独有提交） |
| 测试后 | 本报告与修复所在提交（见文末交付清单；推送后回填最终 SHA） |

工作树测试前为 clean；所有复测均在上述源码上实际执行，未以历史结果替代。

## 2. 环境与实际命令

- 环境：`python3 scripts/dev.py env` = PASS（`~/miniconda3/envs/wind-hub`，Python 3.11.16，pytest/ruff/mypy/importlinter 就绪）。
- Docker daemon 29.2.1 可用；TDengine 3.3.5.0/3.3.6.13、Kafka 3.7/3.9、NATS 2.x、Redis 7 镜像在库（A4 实际使用真实 TDengine 容器栈）。
- 静态入口（与 `.github/workflows/ci-static.yml` 权威命令一致）：

```bash
python3 scripts/dev.py env
python -m ruff check src tests scripts
python -m ruff format --check src tests scripts
python -m mypy src
lint-imports            # import-linter 实际可执行入口（python -m lint_imports 不存在）
python -m pytest --collect-only -q
```

- 说明：GitHub CI（ci-fast/ci-pr）只做脚本编译与 scope 自检，**不执行 pytest**；产品测试执行以 `scripts/dev.py`/本地运行为准。`tests/cli/`、`tests/system/*` 等路径仍被 `scripts/ci_scope.py`/`ci_gate.py` 引用，与未迁移目录状态一致。

## 3. 静态检查结果

| 门禁 | HEAD 结果 | main 基线 | 判定 |
|---|---|---|---|
| ruff check | 165 错误 | 168 | **零新增**；分支净修 3（`watchdog.py` E501、`schema_resolver.py` F401、`test_missing_wide_table_real.py` 新增 E501 已由本轮修复消除） |
| ruff format --check | 91 文件不达标 | 93 | **零新增**（91 ⊆ main 93）；本轮修复分支引入的 17 个测试文件 + `test_batch_nats_real_link.py` 格式；`watchdog.py` 格式漂移已由分支修复 |
| mypy src | 118 错误 / 21 文件 | 120 / 22 | **零新增**；分支修掉 `src/cli/main.py` 2 处 ValueType（原 R3 记录的既有族） |
| lint-imports | 15 kept / 4 broken | 4 broken | **完全一致**（`runtime_config`/`cli.entrypoint`/`industrial_gateway.runtime_config`/`data_generator.runtime_config` 分层债，UNRELATED） |
| collect | 2086 nodeid，零收集错误 | 2077（R3 基线） | 见 §4 |

结论：本分支未引入任何新的静态问题；`ruff format`/`mypy` 状态严格优于 main。仓库整体仍非全绿（既有基线债在案），故本项判 **PASS_WITH_LIMITATIONS**。新增 Python 文件（本轮未新建文件）语法/导入/类型均经上述门禁覆盖；marker 注册（`pyproject.toml` scope/objective 词表，提交 9ca0c288f）完整，无重复/冲突注册（`timeout` 专题词与 pytest-timeout 同名风险仍在，见 §10）。

## 4. collect nodeid 差分（2077 → 2086，+11 / −2）

证据：`docs/audit/e2e_design_r3_closure_runs/05_nodeid_diff.txt`。

- **重命名 2**（断言语义对账通过，测试目标不变）：
  - `test_wide_schema.py::test_version_and_type_changes_produce_distinct_table_families` → `...semantic_identity_and_type_changes...`（版本概念退役，族区分断言逐条保留）；
  - `test_wide_export.py::test_atomic_grouped_csv_zip_with_versioned_columns_and_quality` → `...semantic_columns...`（列名断言由 `endswith("_v1_0_0")` 改为与 `schema.columns[0].column_name` 精确对账——等价且更强；CSV 注入/质量/陈旧值断言逐条保留，仅列下标随退役版本列位移）。
- **新增 9**：S-2 `test_semantic_repin.py` 3；S-3 `test_sink_gateway_task_identity.py` 3 + `test_shipped_gateway_target_seed.py` 1；`tests/scripts/deployment/test_docker_build_context.py` 1（DEP-TC-006-01）；`test_wide_schema.py` 语义身份族用例 1。
- 参数化实例与断言无减：断言 4062（main）→ 4083（HEAD，+21 全部来自新增用例）；测试函数 1417，实例 2086。

## 5. A1～A4 复测结果（证据 `07_cluster_retest.txt`）

### A1 WideSchema 语义身份 — PASS（136/136，17 文件）
- `point_table_version=` 全部清除；`tests/storage_service/` 全目录 grep 零残留退役参数。
- `point_table_id` 全部经 `tests/support/semantic_identity.py:synthetic_point_table_id`（sha256 合成身份，声明为单测合成）或 `point_table_identity` 计算，满足 `pt_[0-9a-f]{64}` 契约。
- 断言对账抽查（test_wide_schema / test_wide_export 全 diff）：测试目标保持；`test_wide_schema` 中 `endswith("_v1_2_0")` 改为 `startswith("p_")` 为弱化点（P3 观察，见 §10-3），族区分语义由重命名用例承担。

### A2 SampleBatch 身份哈希 — PASS（66/66）
- `test_sample_batch.py` 夹具改合成哈希（`_PT_ID`/`_DEV_ID`），节点数 66 不变。
- 4 个假绿实例（`test_batch_identity_fields_use_subject_validation[wind_farm_id|collector_id|task_id|device_id]`）现为真实负例：夹具身份合法后，`"bad token"` 必然命中目标字段的 subject 校验，不再因夹具自身非法而误绿。
- **扩展检查（任务 A2 "是否全部替换"）**：全库清点发现 16 个计划外文件仍在 SampleBatch/BatchBuilder 强制路径使用旧式版本 ID（collector 5 / sink 5 / storage 1 / tests/src 4 / datagen 1），共 142 个执行红节点（main 基线同红）。已按 A2 修复口径全部替换为合成语义身份并保持身份区分语义（如 `test_kafka_wide` 的"异身份拒收"负例用独立合成身份），修复后 142 节点全绿。

### A3 物理模型 / Commander 夹具 — PASS（111/111）
- `tests/src/unit/test_physical_models/conftest.py` 改指向 `tests/fixtures/physical_models/`，不再依赖退役 `deploy/config_roots/sim-a` 与根 `configs/`。
- **逐值等价实证**：`device_models/`、`point_tables/`、`scenarios_sim_v1.0.4.yaml`、`units_standard_v1.2.0.yaml` 与 `6b04ce24c^` 退役样例 `diff -r` 全部为空；天气块仍取自场景文件（与旧 conftest 同源），物理参数/场景/断言含义保持。
- `test_persistence_service_health.py` 用 `_FixedConfigManager`（构造器注入，不改运行时实例方法）替代 copytree 退役 `configs/`；`ServiceSettings` 参数逐项保留（含故障注入用 `accept_commit_timeout=0.3`）。

### A4 SemanticBinding（真实 TDengine）— PASS（24/24，约 90s）
- 两份集成测试全部使用现行 `configuration_pb.RuntimeDevice/RuntimePointTable` + `device_config_identity`/`point_table_identity` + `register_semantic_binding()`；`register_semantic_pins`/`point_table_versions` 零引用。
- 指纹冲突类用例已迁移到"注册绑定 vs 到达 schema 指纹不一致"现行语义（4 个 schema_conflict 用例）；设备身份、点表身份、写入覆盖、历史回读一致性均有断言。

## 6. S-2 / S-3 生产缺陷裁决

### S-2 Storage 语义身份重绑定
- **生产修复裁决（793c9e813，`src/storage_service/main.py`）= 正确**。`prepare()` 以 `replace(candidate_plan, revision=..., config_hash=...)` 归一化元数据后比较：仅 revision/hash 变化不再触发 `RestartRequired`（要点 4）；`current_storage_config` 产物（Kafka/TDengine/Farm/服务设置）或 data_root 的实质差异仍返回 `RESTART_REQUIRED`（要点 5）。`activate()` 仅追加不可变语义 pin，旧身份绑定永不替换；`RuntimeReloadManager` 的 UNCHANGED/APPLIED/RESTART_REQUIRED 映射与 `EffectiveConfiguration(source=initial, resource=initial)` 类型一致（原 `resource=plan` 与 prepare 返回类型不符，已随重写修正）。
- **测试覆盖裁决**：`tests/storage_service/unit/test_semantic_repin.py` 3 测全绿——要点 1（新身份登记）、2（历史身份可读且不变）、3（非法候选零部分绑定，含目录不落盘）成立；要点 6 的"不丢历史/不污染旧 Schema"由 repin 保留断言 + A4 回读用例共同支撑（"错误 ACK"维度无专门用例）。**要点 4/5 无任何单测覆盖**（全库 `RestartRequired` 零测试引用；决策逻辑内联在 `serve()` 入口）——判定为覆盖缺口移交（§10-1）。
- repin 用例另含跨农场拒绝与重复点表拒绝（`ValueError` 语义钉死）。

### S-3 Sink Gateway 目标身份
- **生产修复裁决（`src/configuration_service/mutations.py`）= 正确**：`_validate_cross_resource_contracts` 经 `task_gateway` 解析 `inst_sink_ext_gateway.gateway_id`，任务不存在/服务不存在/跨农场一律拒绝，与 Gateway 运行时同一身份语义；未引入双重身份兼容。
- **测试**：`test_sink_gateway_task_identity.py` 4 测全绿（真实 Task ID 接受；Service ID 冒充拒绝；跨农场拒绝；未知任务拒绝——建表/触发器与发行 Schema 同构）。
- **发行 Seed（`deploy/windhub_configuration.sqlite3`）= 发现并修复 1 条身份数据错误**：`inst_sink_ext_gateway` 行 `('gateway_view','gateway')` 以 serv_gateway 服务 ID 冒充 Task ID。经授权小修为 `'gateway:gw-g1-wtg'`（唯一合法任务：`task_gateway` 下 serv_gateway=`gateway`、device=WTG_SIM01、farm=simulation，与 `gateway_view` 所属 `task_delivery.gateway_meter_sim`（sink-west，simulation）的 target_mappings/农场交叉约束全部闭合；`inst_sink_ext_gateway` 的 target_type 触发器不受影响）。修复后 `test_shipped_gateway_target_seed.py` 与 `tests/current_configuration/` 等 21 用例全绿；校验未放松、未引入双身份。

## 7. 新增负面测试与模块回归

### DEP-TC-006-01 Docker 构建上下文负面测试 — PASS（1/1，真实 Docker 8s）
- 真实执行 `docker build -f deploy/Dockerfile deploy`（错误上下文=deploy/）；先探活 `docker info`，CLI/daemon 不可用时明示 BLOCKED skip，不以静态检查或 subprocess 模拟充数。
- 断言双重失败条件：构建确实失败 **且** 失败输出含 `pyproject.toml/poetry.lock/README.md/src/generate_rpc.py` 等根目录构建输入缺失证据——证明失败原因是错误上下文缺根输入，而非 Docker daemon 不可达。本轮 daemon 可用，属真实执行 PASS。

### 模块回归（全量单次运行 `python -m pytest -q --timeout=600` 为权威计数）

| 模块 | PASS | FAIL | skip | BLOCKED | NOT_RUN/xfail |
|---|---|---|---|---|---|
| Watchdog/Core（tests/core） | 481 | 3（既有架构债，UNRELATED） | 0 | 0 | 0 |
| CLI（tests/cli，空目录） | 0 | 0 | 0 | 0 | 0 个节点；CLI 契约测试在 tests/deploy（绿） |
| Commander | 197 | 0 | 0 | 0 | 0 |
| Configuration（+current_configuration） | 21 | 0 | 0 | 0 | 0 |
| Collector | 68 | 0 | 0 | 0 | 0 |
| Sink | 143 | 0 | 0 | 0 | 0 |
| Storage | 253 | 0 | 80 | 0 | D2 探针 opt-in（"enable isolated D2 probe explicitly"），默认不执行 |
| Data Generator | 96 | 0 | 0 | 0 | 0 |
| Industrial Gateway | 139 | 0 | 0 | 0 | 0 |
| Contracts（含 tests/contract） | 128 | 0 | 0 | 0 | 0 |
| tooling/deploy/scripts | 151 | 0 | 0 | 0 | 0 |
| tests/src（未迁移） | 262 | 0 | 0 | 0 | 0 |
| current_e2e | 16 | 0 | 0 | 48 | 见 §8 |
| **合计（2086）** | **1955** | **3** | **80** | **48** | **xfail 0** |

- 修复前 HEAD 同批 145 红（全部在 main 基线同红，UNRELATED 既有）；其中 142 个为 A2 同类陈旧夹具/夹具缺陷，属本轮授权整改范围，已全部修复；3 个 core 架构断言失败不在授权范围（§10-2）。
- 本轮修复 16 个测试文件 + 1 个格式修复，生产代码零改动（生产改动均为 ChatGPT 已提交的 5 个文件）。
- asyncio "Task was destroyed" 清理告警（collector/commander 偶发）记录为测试卫生 P2（§10-6），不影响判定。

## 8. 完整 E2E 可执行性（NO_MOCK_FULL_CHAIN）

**判定：BLOCKED（48 节点），不得判 PASS。**

- `tests/current_e2e/` 的 `live_e2e` 夹具要求 `WIND_HUB_D12_MANIFEST` 指向隔离、核验过的实栈 manifest（`pytest.fail("BLOCKED: ...")` 语义钉死）。本机无该 manifest：完整链路需要真实 DG→G2→Collector→NATS/JetStream→Sink、Sink 三出口（Redis、G1/Modbus→DCEMS、Kafka→Storage→TDengine）与 DCEMS Vendor→G1→Commander→G2→DG 控制反馈，含真实 DCEMS vendor 镜像与许可证、工业网络条件——均不可得。
- 实跑证据：16 个离线契约/对账单测 PASS；48 个依赖实栈的 E2E/CTRL 用例（含 `E2E-01~10`、`CTRL-01~10` 场景参数化）全部 BLOCKED，未以 Mock/注入替代。
- 夹具与 manifest 核查（任务 §7）：`conftest.py` 本轮强化（提交 daf46357f）——`services` 必含 `collector-realtime/collector-reliable/sink/storage` 双真实采集通道、每个第一方进程 `State.Running` 与 OCI `sha256` digest 一致、DCEMS vendor 镜像 digest 未变且运行中、NATS/Kafka/Redis/TDengine 基础进程运行中、无占位符、密钥只允许环境变量——与 NO_MOCK_FULL_CHAIN 的进程/镜像/来源证据要求一致。`manifest.example.json` 为带占位符模板（不可直接执行），声明双 Collector 通道与各自 token_env。

## 9. 测试体系一致性

- **范围 × 目标 marker**（`07` 外独立审计）：2086 节点中范围 marker（unit/module/cross_module/e2e）恰 1 个=1086、0 个=1000、多于 1 个=0；目标 marker（functional/performance/reliability）恰 1 个=360、0 个=1726；旧分类 marker（component/contract/integration/system/soak/capacity）在用 888。符合"迁移前旧分类暂时保留"的现行状态，但距离 v1_41 §9 全量迁移仍远——判定为**迁移债**，不属于本轮授权的大规模改造。
- **20 个 MISSING TC**（`16_repair_plan_r3.md` 表 B）：**全部仍未实施**。15 个落点目录（tests/cli/configuration|deployment|diagnostics|lifecycle、tests/collector/performance、tests/core/lifecycle、tests/configuration_service/runtime_config、tests/contracts/compatibility_constraints、tests/data_generator/models|lifecycle、tests/e2e、tests/cross_module、tests/storage_service/lifecycle、tests/sink_service/redis）全部不存在；未凭候选文件名判任何 TC 为 IMPLEMENTED。本轮新增 9 测属 S-2/S-3/DEP-TC-006 整改，不顶替上述 TC。
- **陈旧测试/目录迁移状态**：`tests/current_e2e`（64）、`tests/current_configuration`（16）、`tests/src`（262）、`tests/contract`（3，与 tests/contracts 并存）为未迁移遗留（设计禁止 `current_*`/`tests/src/`/重复 contract 目录，现存仅为迁移前事实）；`tests/cli/` 源文件已被移除仅剩陈旧 `__pycache__`（CLI 用例现居 tests/deploy/test_current_cli_contract.py 等）；`tests/system/*` 仅剩空目录；`tests/web_admin`/`tests/web_server` 无 .py（第一方 Web 测试 0）。本轮未做大目录迁移（超出授权）。
- **CI/pytest 配置**：`pyproject.toml` `testpaths=["tests"]`、marker 词表注册完整；CI 无 pytest 步骤（已记录）；`scripts/ci_scope.py`/`ci_gate.py` 的测试路径映射与现状一致，tooling 117 测全绿。

## 10. 未修复问题与建议（移交 ChatGPT）

1. **S-2 要点 4/5 无单测覆盖（P1 建议）**：`serve()` 内联的 Reload 重启决策（`replace(...)!=plan` 表达式）不可单测。建议抽取纯函数（如 `_reload_requires_restart(candidate, current) -> bool`）并补 RESTART_REQUIRED/语义级 APPLIED 双向用例；`RuntimeReloadManager` 亦无通用单测。
2. **core 架构 3 失败（既有，UNRELATED，需架构裁定）**：`test_core_layers` 断言 `core/infrastructure/config/generic_yaml.py` 存在（该文件已随统一配置设计退役，断言疑过时）；`test_rpc_boundary` pb2 边界 26 项越界（`runtime_config` 族，与 lint-imports 4 broken 同源融合债）。属"生产架构/断言过时"裁定范围，本轮未动。
3. **残留旧式字面量（P3，非强制字段）**：`tests/collector/component/test_acquisition_runtime.py`（26 处 `device_farm-a_v1.0.0` → DevicePlan/FakePublisher 自由标签）、`tests/storage_service/unit/test_wide_*.py` 的 `WideHistoryFilter` 标签、`test_output_policy.py`、`test_wide_ingestion.py:377`（"device_wtg_v2.0.0" 为区分性用例数据）及 `tests/core/domain/test_point.py:151`（`"  "` 为非法输入负例，不可替换）。均不进 SampleBatch/语义身份强制路径、非假绿；建议后续统一为合成身份。另 `test_wide_schema.py` 列名断言 `startswith("p_")` 建议增强为 digest 格式对账（原 `endswith("_v1_2_0")` 的身份编码检查弱化）。
4. **lint-imports 4 BROKEN**：`core.application.runtime_reload → core.infrastructure.runtime_config`、`cli.entrypoint → collector.main/commander.main`、`industrial_gateway.application.runtime_config → infrastructure.*`、`data_generator.application.runtime_config → contracts.*`。既有分层债。
5. **静态既有债**：ruff check 165 / ruff format 91 / mypy 118（全为 main 基线族；fast 门禁只跑 ruff check，全绿需专项清理）。
6. **测试卫生 P2**：collector/commander 偶发 "Task was destroyed but it is pending"（`CollectorPublisher._run`/`AuditDelivery._run` 清理不完备）；`timeout` 专题 marker 与 pytest-timeout 保留名同名（现以 `timeout(None)` 规避，长期应改 `timeout_semantics` 并同步 DG 表 13-1）。
7. **20 MISSING TC + 目录迁移 + marker 全量迁移**：大规模工程，独立立项。

## 11. 证据路径

- `docs/audit/e2e_design_r3_closure_runs/01_ruff_check.txt` ～ `04_lint_imports.txt`：静态原始输出
- `05_nodeid_diff.txt`：2077→2086 差分
- `06_failure_classification.txt`：修复前 145 红分类与 main 基线对照
- `07_cluster_retest.txt`：A1/A2/A3/A4/S-2/S-3/DEP-TC-006-01 实跑汇总
- `08_full_suite.txt`：全量 2086 权威运行输出
- Seed 修复前备份：`/tmp/windhub_configuration.sqlite3.bak`（本机）

## 最终裁决标签

| 标签 | 裁决 | 依据 |
|---|---|---|
| STATIC_GATES | **PASS_WITH_LIMITATIONS** | 五项检查与 CI 权威命令一致执行；相对 main 零新增、净修复 3 处；仓库整体非全绿为既有基线债（§3） |
| A1_A4_RETEST | **PASS** | 136+66+111+24=337 节点全绿；退役参数/ID 零残留；逐值等价与断言对账完成（§5） |
| PRODUCTION_S2_S3 | **PASS_WITH_LIMITATIONS** | S-2/S-3 生产修复裁决均正确；S-3 Seed 单条数据修复并验证闭包；S-2 要点 4/5 缺单测覆盖（§6、§10-1） |
| TEST_REGRESSION | **PASS_WITH_LIMITATIONS** | 2086 节点 1955 绿；142 个授权范围红全部修复；3 红为 UNRELATED 既有架构债；80 skip=D2 opt-in；xfail 0（§7） |
| TEST_ARCHITECTURE | **PASS_WITH_LIMITATIONS** | 一致性核验完成并如实入账：marker 迁移债 1000/1726、20 MISSING TC 全部未实施、current_*/tests/src/ 等未迁移（§9） |
| NO_MOCK_FULL_CHAIN | **BLOCKED** | 48 节点缺 D12 实栈 manifest/DCEMS 许可/工业网络，按真实情况阻断，未用 Mock 替代（§8） |
| D10_ACCEPTANCE_UNCHANGED | **PASS** | E2E-01~10/CTRL-01~10 冻结场景与阈值文件零改动（git diff 实证），矩阵契约测试绿（§8） |
| READY_FOR_NEXT_PHASE | **PASS_WITH_LIMITATIONS** | 本轮独立核验与授权修复完成、证据齐备；遗留项已列明移交 ChatGPT 继续生产开发与合并裁决 |
