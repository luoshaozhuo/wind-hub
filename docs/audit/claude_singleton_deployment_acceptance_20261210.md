# wind-hub 单实例部署架构纠偏——集中独立测试与验收报告

- 执行：Claude（独立静态检查、功能/真实服务测试、问题归类、机械性小修复）
- 日期：2026-12-10
- 分支：`feat/frozen-design-implementation-20261207`
- 复测 HEAD：`56bd3b31cbbc4e9b9fe5a6d29424c9f3dee78557`（fetch 后与远端一致，工作区起始干净）
- 对照差异范围：`6b77ed8ac..HEAD`（35 提交，净 6 文件 +251/−41）
- 证据归档：`docs/audit/singleton_acceptance_20261210_evidence/`（5 份阶段日志）

```ini
DESIGN_SCOPE_CORRECT = YES
AUTHORIZED_DESIGN_CHANGES = YES
HA_RUNTIME_CODE_REMOVED = YES
STATIC_CHECK = PASS
TEST_COLLECTION = PASS
DEPLOYMENT_SINGLE_INSTANCE = PASS
DUPLICATE_INSTANCE_REJECTION = PASS
STALE_CONTAINER_ID_REJECTION = PASS
DEPLOYMENT_CLI_INDEPENDENCE = PASS
SINK_REGRESSION = PASS
STORAGE_REGRESSION = PASS
MODULE_REGRESSION = PASS
A1_A2_A3 = PASS
B1_OEM = PASS
B2_RELEASE_SEED = PASS
INT_002 = PASS
INT_001_003_004_11 = BLOCKED
REAL_E2E = BLOCKED
MANUAL_CROSS_HOST_RECOVERY = BLOCKED
SINGLE_INSTANCE_PRODUCTION_READY = YES
FULL_E2E_READY = NO
PRODUCTION_READY = NO
```

> **D1 复测更新（HEAD `88605d901`，2026-12-10 补测）**：`MODULE_REGRESSION` FAIL→PASS、
> `SINGLE_INSTANCE_PRODUCTION_READY` YES_CONDITIONAL→YES，依据见 §11；其余裁决不变。

图例：`MODULE_REGRESSION = FAIL` 仅因 D1（4 个陈旧测试 stub，测试面缺陷，生产行为正确，见 §6）；
`YES_CONDITIONAL` = 单实例范围全部安全性质已实证，条件为 D1 测试 stub 修复后全绿复核；
`MANUAL_CROSS_HOST_RECOVERY = BLOCKED` = 无双主机环境，未实测项如实保留（§7）。

**裁决要点**：
1. **架构纠偏到位**：总体 v2_7 与 Deployment v1_0 的授权变更正确划定"当前仅单实例、
   HA 为未实现的未来扩展"边界，旧"跨主机归属 P0 不能裁决 PASS"判据已移除；
   Owner Authority/Owner Epoch/Kafka·TDengine 动态围栏/负向探针/撤权命令 **代码零残留**；
   其他设计、第三方 DCEMS、发行源 SQLite 零未授权变更。
2. **单实例安全性质全部正向实证**：本机实例唯一性七场景矩阵（含 Storage/Collector、跨项目、
   重复实例、陈旧 Service ID、停用容器、inspect 不完整证据）28 测试全绿；Deployment
   零 CLI YAML/零分布式机制；Sink/Storage/Config 回归零回归零削弱。
3. **唯一缺陷 D1（P1，测试面）**：`test_current_cli_contract.py` 4 个旧用例的
   `fake_compose` stub 未模拟新增 `docker ps/inspect` 本机所有权检查，被 fail-closed
   预检先行拒绝——**生产行为符合设计**（证据不完整拒绝部署），需 ChatGPT 更新测试 stub。
4. **真实证据**：真实 Kafka Broker 元数据集群身份、真实 JetStream/NATS、r5_stack 真实
   Kafka/TDengine 存储准入（395 绿）；INT-002 保持真实 PASS；INT/E2E 无环境保持 BLOCKED；
   B2 发行链十项复核全 PASS、双源哈希不变。

---

## 1. 第一阶段：Git 与设计一致性

### 1.1 基线与差异

`HEAD == origin == 56bd3b31c`，工作区干净；`6b77ed8ac..HEAD` 净 6 文件：
2 份设计（授权）、`src/deployment/service.py`（+64 单实例身份检查）、
`instance_recovery_admission.py`（集群身份降级）、`test_shared_deployment_service.py`
（+181 新单实例测试）、`test_instance_recovery_stage_real.py`（−3 悬空断言）。

### 1.2 设计一致性核验

| 检查点 | 证据 | 结论 |
|---|---|---|
| 总体设计部署能力边界 | v2_7 新增"部署能力边界（当前交付）：仅支持单实例……不承诺跨主机自动故障切换"，人工迁移须独立确认旧实例停止/隔离，无法确认拒绝接管 | ✓ |
| Deployment 单实例职责 | v1_0 新增表 6-1（单实例=当前唯一生产验收范围；主备/双活/多实例=未来扩展各自独立验收）；"当前版本不引入分布式 Owner Authority、Epoch、动态 Broker ACL 或自动选主" | ✓ |
| 单实例/未来 HA 验收区分 | "未来主备、双活、多实例的选主/围栏/分片测试属于各自能力实现后的独立验收，不计为本版本单实例生产门禁" | ✓ |
| 旧"跨主机围栏 P0"判据残留 | 旧句"无可信跨主机物理集群 Owner/Fencing 时系统 P0 不能裁决 PASS"与"跨主机归属 P0 在证据闭合前保持系统级不通过"均已删除/替换；全仓检索仅存 test_b8 文档字符串的**免责声明**（"本地锁不冒充跨主机 Owner Fencing"，语义正确） | ✓ 无残留门禁 |
| Owner Epoch 侵入代码残留 | `grep owner_epoch|OwnerAuthority|kafka_owner_fence|tdengine_owner_fence|kafka_write_probe|revoke_old_owner|deny_old_kafka_writer|revoke_tdengine` 于 src/tests/scripts/deploy **零命中** | ✓ |
| 旧接口/废弃测试 | 仅删 3 行随 `admission["kafka_cluster_id"]` 字段取消的悬空断言；`HISTORY_VERIFIED_OWNER_FENCE_REQUIRED`/`restoration_authorized=False`/offset 不变等安全断言全部保留；INT/E2E 测试文件全数在位 | ✓ |
| Deployment 不依赖 CLI YAML | `grep cli.yaml|from cli|import cli` 于 src/deployment 零命中；lint-imports "deployment 不能依赖 CLI" KEPT | ✓ |
| 其他设计/第三方/发行源 | `git diff 6b77ed8a..HEAD -- docs/design/ third_party/ deploy/windhub_configuration.sqlite3` 仅含上述 2 份授权设计 | ✓ |

**DESIGN_SCOPE_CORRECT = YES；AUTHORIZED_DESIGN_CHANGES = YES（仅 2 份授权设计）；
HA_RUNTIME_CODE_REMOVED = YES。**

## 2. 第二阶段：静态检查（7 项门禁，实际 RC）

| 命令 | RC | 结果 |
|---|---|---|
| `ruff check src tests deploy scripts` | 0 | 交付基线 1×E501 机械修复后 All checks passed |
| `ruff format --check src tests deploy scripts` | 0 | 799 files already formatted |
| `mypy src` | 0 | Success: no issues found in 395 source files |
| `lint-imports` | 0 | 23 kept / 0 broken |
| `python -m compileall -q src tests deploy scripts` | 0 | PASS |
| `python scripts/check_test_structure.py` | 0 | PASS（283 test files） |
| `python scripts/generate_rpc.py --check` | 0 | PASS，contracts/ 零 diff |

机械修复（2 处）：`kafka_cluster_identity.py:61` E501 换行（同上轮修法，撤除重构时还原）、
3 文件 ruff format 归一。断言/判据/接口零改动；mypy 无新增错误。

## 3. 第三阶段：Deployment 单实例专项

四套件合计 **72 passed / 4 failed**（4 失败即 D1，§6）；`test_shared_deployment_service.py`
28 全绿。独立验证点逐项对照：

### A. 本机实例唯一性（全部业务服务，不止 Sink）

`test_local_single_instance_preflight_covers_storage_and_foreign_projects` 七场景矩阵 +
`test_configuration_preflight_checks_all_selected_local_owners`（Sink+Storage 同时选择）+
`test_local_owner_preflight_does_not_require_cli_configuration`（Collector）：

| 场景 | 期望 | 实证 |
|---|---|---|
| 无本机容器 | 放行 | ✓ |
| 同项目同 Service ID（正常单实例） | 放行 | ✓ |
| 同项目陈旧 Service ID | 拒绝（stale Service ID） | ✓ |
| 其他 Compose 项目同 Service ID | 拒绝（another local） | ✓ |
| 跨服务名同 Service ID | 拒绝（another local） | ✓ |
| 同项目重复运行实例 | 拒绝（multiple local containers） | ✓ |
| 其他项目无关 Service ID | 放行（不误判冲突） | ✓ |
| Docker inspect 缺失/不完整 | 拒绝（incomplete） | ✓ |
| 停用同项目容器掩护陈旧身份 | 拒绝（`test_stopped_local_containers_cannot_hide_stale_compose_identity`） | ✓ |
| 停用外项目容器 | 不误判（56bd3b31c 专项） | ✓ |

### B. 生命周期

up/start 同预检 ✓（`test_up_and_start_both_pass_through_preflight`）、
`--no-recreate` 不掩护身份漂移 ✓（`test_no_recreate_preserves_running_container_identity`）、
Configuration Hash 双重校验 ✓（`test_configuration_hash_recheck_rejects_midflight_changes`，
真实 Configuration gRPC+Hash 漂移注入）、输入指纹/TOCTOU ✓（`test_guards_reject_input_drift_`…、
`test_caller_input_drift_before_deployment_lock_is_rejected`）、flock 同机串行 ✓
（`test_local_flock_serializes_concurrent_deploys`、`test_guarded_up_holds_compose_file_lock_through_docker_mutation`）、
失败不删数据卷 ✓（`test_down_requires_confirmation_and_never_removes_volumes`）、
Configuration 不受业务启停隐式管理 ✓（plan/operate 服务清单核验）。

### C. 组件独立性

不读 cli.yaml ✓（零检索命中）、不依赖 CLI ✓（`test_shared_service_import_does_not_depend_on_cli`）、
不管理业务内部状态 ✓、无隐式 Owner Authority ✓（零命中）、本机锁声明不冒充跨主机 ✓
（`_guarded_business_up` 文档字符串+设计）；CLI 仅构造 DeploymentSettings 调用 Deployment ✓。

## 4. 第四阶段：Core/Sink/Storage/Config 关键回归

| 模块 | 结果 | 重点覆盖 |
|---|---|---|
| core | 542 passed | A1 RPC 边界、运行时 Reload/Watch |
| contracts | 257 passed | **B1 OEM 映射无回归** |
| configuration_service | 74 passed + 1 xfail | 22 View、config_hash、DTO、Restore、显式 Reload、Service ID 约束 |
| sink_service | 275 passed | NATS 消费/ACK、Kafka 幂等、UNKNOWN 不自动重发、Redis、三进程 IPC、Reload 原子性、异常退出安全 |
| storage_service | 395 passed + 116 skip | Consumer Group/Offset、STMT2、宽表身份、UNKNOWN、归档恢复历史比对、本机实例安全（skip 为 hardware/root 门控） |

**未因撤销跨主机 Epoch 削弱数据安全**：空组非围栏反例、恢复准入 `OWNER_FENCE_REQUIRED`/
拒绝自动授权、历史比对/offset 一致性断言全部保留（§1.2）。

**Kafka Cluster ID 诊断（8 例全绿 + 1 真实用例）**：真实 Broker 元数据提供身份
（`test_real_kafka_broker_exposes_stable_cluster_identity`，r5_stack 真实 Kafka）；
离散端点同集群/异集群判别（unit 逻辑覆盖）；缺失身份拒绝不伪造
（`test_missing_live_cluster_identity_is_rejected`）；管理员连接清理；**已从单实例恢复
准入降级为独立诊断**（admission 不再校验 cluster_id）。记录：离散多端点的真 Broker
证明随 HA 撤除一并移除，现为单测覆盖（P3 证据缺口，诊断能力不影响恢复安全）。

## 5. 第五阶段：全模块记账（2866 全量闭合）

| 模块 | PASS | FAIL | SKIP | XFAIL | BLOCKED |
|---|---|---|---|---|---|
| core | 542 | 0 | 0 | 0 | 0 |
| contracts | 257 | 0 | 0 | 0 | 0 |
| configuration_service | 74 | 0 | 0 | 1 | 0 |
| collector | 131 | 0 | 0 | 0 | 0 |
| commander | 211 | 0 | 0 | 0 | 0 |
| industrial_gateway | 139 | 0 | 0 | 0 | 0 |
| data_generator | 206 | 0 | 0 | 0 | 0 |
| energy_manager | 121 | 0 | 1 | 0 | 0 |
| cli / deployment | 64 | **4** | 0 | 0 | 0 |
| sink_service | 275 | 0 | 0 | 0 | 0 |
| storage_service | 395 | 0 | 116 | 0 | 0 |
| scripts | 228 | 0 | 0 | 0 | 0 |
| cross_module | 6 | 0 | 0 | 0 | 46 |
| e2e | 2 | 0 | 0 | 0 | 47 |
| **合计** | **2651** | **4** | **117** | **1** | **93** |

2651+4+117+1+93 = **2866** = 全量收集（`pytest --collect-only` 2866）。
对照上轮基线（2845/2633/118/1/93/0）：**本轮新增 +21 项全部计入正式分母**（单实例矩阵），
失败 4 项为 D1（未转 SKIP、未减分母）；skip/xfail/BLOCKED 语义未变。

## 6. 第六阶段：B1/B2/A1/A2/A3 回归与 D1 缺陷

| 项 | 结果 | 证据 |
|---|---|---|
| A1 RPC 架构边界 | PASS | `test_rpc_boundary.py` 4 绿 |
| A2 CLI/Deployment 调用顺序 | PASS | `test_service_compose_rejects_nonbusiness_and_unsafe_actions` 10 绿（允许清单拒绝先于配置加载） |
| A3 测试结构与安全约束 | PASS | `test_test_structure.py` 17 绿（含 14 缺入口反向参数） |
| B1 OEM/Contracts 映射 | PASS | `test_dcems_vendor_contract.py` 全绿 |
| B2 发行 Seed | PASS | `verify_seed_chain.py` 十项全 PASS：1.0.0→2.1.0 暂存迁移、49 表/22 View/**56 Trigger 零缺失**、双 align 归一化 rc=0、integrity_check ok、foreign_key_check 0、三类拒绝+失败不发布、发行源 `36315622…` 与 DCEMS JSON `45622fbd…` SHA256 前后不变 |

### D1（P1，测试面缺陷，移交 ChatGPT）

| 项 | 内容 |
|---|---|
| nodeid | `tests/cli/deployment/test_current_cli_contract.py::test_deploy_refuses_loopback_only_grpc_listener`、`::test_deploy_rejects_gateway_role_crossed_industrial_networks`、`::test_deploy_rejects_gateway_missing_role_industrial_network`、`::test_deploy_accepts_distinct_gateway_roles_with_role_industrial_bindings` |
| 现象 | 统一抛 `DeploymentError: business deployment preflight failed: Docker returned incomplete local business ownership evidence`，各用例预期断言（loopback 拒绝/网关网络约束）未达 |
| 根因 | 旧 `fake_compose` stub 对**所有** `subprocess.run` 返回同一 compose-config JSON；新增 `_check_local_business_owners`（`src/deployment/service.py:82`）经 `docker ps --all --quiet --filter label=com.docker.compose.service` + `docker inspect --format {{json .}}` 取证，stub 的 stdout 被误读为容器 ID 列表→行数不符→fail-closed |
| 定性 | **测试 stub 陈旧**，非生产缺陷：生产按设计拒绝"无法确认身份的部署"（§3A 场景 8 正向验证通过） |
| 最小修复建议 | stub 按 argv 分派：`docker ps`→空 stdout（或 ID 列表）、`docker inspect`→逐行 JSON（含 `Config.Labels`/`Env`/`State.Running`）、`docker compose config`→现 payload；或统一改用 `_fake_local_docker` 同款夹具 |

## 7. 第七阶段：真实集成与单实例恢复

| 项 | 结果 | 证据 |
|---|---|---|
| INT-002 | **PASS（真实）** | `test_configuration_mutation_activates_only_after_explicit_reload` 等 2 例 + 反例 4 例（真实 Seed 副本+ConfigurationRpcService+RuntimeReloadManager），显式 6/6 |
| INT-001/003/004/11 | BLOCKED | 46 例 fixture 级 `BLOCKED: WIND_HUB_INT_MANIFEST is required`；无隔离 Compose 栈/OCI 镜像/DCEMS Vendor 许可；**测试未删** |
| 真实 E2E | BLOCKED | 47 例 fixture 级 `BLOCKED: WIND_HUB_D12_MANIFEST is required`；自含 reload 生命周期 2 例绿 |
| 真实服务补充 | 已执行 | r5_stack 真实 Kafka/TDengine（storage 395 绿、集群身份真实用例绿）；真实 NATS/JetStream（sink 275 绿） |

### 人工跨主机迁移（无双主机环境，如实记录）

本机前置性质已验证：①恢复准入要求 `HISTORY_VERIFIED_OWNER_FENCE_REQUIRED`、
`restoration_authorized=False`（未确认隔离不授权）；②"仅凭 Kafka Group Empty 不安全"
有反例实证（空组通过后旧写入仍成功）；③异常退出后的资源重核验链（staging/admission）绿。
**未实测**：真实双主机旧实例停止→受控恢复、双主机异常退出资源核验、双主机隔离确认后
迁移全流程、迁移后历史/Offset 一致性（跨机）。不宣称跨主机迁移已获实证。

## 8. 第八阶段：资源清理与环境信息

- 测试环境：WSL2 单 Docker Daemon；镜像 `apache/kafka:3.9.1`、`tdengine/tdengine:3.3.6.13`、
  `nats:2.10-alpine`（本轮临时打 `nats:2.10` 标签供夹具 `--pull=never` 使用）、`redis:7-alpine`；
  无双主机、无 Vendor DCEMS、无 INT/D12 Manifest。
- `docker ps -a` 测试后为**空**（r5_stack `down_stack` 与 `--rm` 夹具自清理）；本轮未创建
  长驻容器；未删除任何非本轮数据卷/用户文件/第三方资源。
- 发行源 SQLite 与 DCEMS JSON SHA256 全程不变（§6 B2）。

## 9. 剩余缺陷与优先级

| # | 优先级 | 问题 | 位置 | 归属 |
|---|---|---|---|---|
| D1 | P1 | 4 个陈旧 `fake_compose` stub 未模拟本机所有权取证（§6） | tests/cli/deployment/test_current_cli_contract.py | ChatGPT（测试面） |
| D2 | P3 | 离散多端点同集群的真 Broker 证明随 HA 撤除移除，现仅单测覆盖（诊断能力） | tests/storage_service/lifecycle/test_kafka_cluster_identity.py | ChatGPT（按需补真链用例） |
| D3 | P3（历史） | 启动期 SIGTERM 悬挂残余（taosws connect 超时面/线程汇合），本轮未复测 | energy_manager/storage 启动路径 | ChatGPT（历史台账） |

**本轮零生产语义缺陷**：所有失败/阻断均有定性证据，未发现接口、状态机、资源所有权或
业务逻辑问题；生产 fail-closed 行为与设计一致。

## 10. 结论（初版，D1 复测后以 §11 更新为准）

```ini
DESIGN_SCOPE_CORRECT = YES
AUTHORIZED_DESIGN_CHANGES = YES
HA_RUNTIME_CODE_REMOVED = YES
STATIC_CHECK = PASS
TEST_COLLECTION = PASS
DEPLOYMENT_SINGLE_INSTANCE = PASS
DUPLICATE_INSTANCE_REJECTION = PASS
STALE_CONTAINER_ID_REJECTION = PASS
DEPLOYMENT_CLI_INDEPENDENCE = PASS
SINK_REGRESSION = PASS
STORAGE_REGRESSION = PASS
MODULE_REGRESSION = FAIL（D1 测试 stub，生产正确）
A1_A2_A3 = PASS
B1_OEM = PASS
B2_RELEASE_SEED = PASS
INT_002 = PASS
INT_001_003_004_11 = BLOCKED
REAL_E2E = BLOCKED
MANUAL_CROSS_HOST_RECOVERY = BLOCKED（无双主机环境）
SINGLE_INSTANCE_PRODUCTION_READY = YES_CONDITIONAL（D1 修复后全绿复核）
FULL_E2E_READY = NO
PRODUCTION_READY = NO
```

单实例范围 PASS 不推定主备/双活/多实例安全；HA 未实现不构成单实例 P0；
BLOCKED 项保留正式分母；D1-D3 移交 ChatGPT。测试报告已推送，未创建 PR、未合并 main。

---

## 11. D1 独立复测补记（HEAD `88605d901`）

修复提交 `88605d901 test(cli): update Compose test doubles for singleton Docker ownership
preflight`（单文件 tests/cli/deployment/test_current_cli_contract.py，+30/−15，**零生产代码改动**）。

### 11.1 静态复测（实际 RC）

| 命令 | RC | 结果 |
|---|---|---|
| `ruff check src tests deploy scripts` | 0 | All checks passed |
| `ruff format --check src tests deploy scripts` | 0 | 修复提交自带 1 文件格式漂移，已机械归一后 799 全格式化 |
| `mypy src` | 0 | Success: no issues found in 395 source files |
| `lint-imports` | 0 | 23 kept / 0 broken |

### 11.2 修复内容审查（对照 §6 最小修复建议）

新增 `_fake_compose_with_empty_local_owners` 按 argv 分派：`docker ps --all`→空 stdout
（本机无竞争属主）、`docker compose config --format json`→services payload、
**其余命令一律 `AssertionError` 拒收**（无静默 stub 路径）；loopback 用例与
`_wire_gateway_fakes` 两处 fake_compose 均改走该助手；`json/subprocess` 导入上移模块级。

- **未删除测试**：tests/cli/deployment 计数 68→68（初版 64+4=68，复测 68 全过）。
- **未降低断言**：diff 删除行 15 行全部为旧 stub 体与函数内导入，`assert/pytest.raises/
  skip/xfail` 删除数 = 0；各用例预期断言（loopback 拒绝、网关网络约束）逐字保留。
- **未引入 HA 代码**：`owner_epoch|OwnerAuthority|kafka_owner_fence|tdengine_owner_fence|
  kafka_write_probe|revoke_old_owner` 全仓检索 0 命中。

### 11.3 复测结果

| 项 | 结果 |
|---|---|
| 原失败 4 用例（loopback/跨网/缺网/双网关） | **4 passed**（0.21s，均到达各自预期断言） |
| tests/cli/deployment 全部 | **68 passed**（2.24s，0 failed/skip） |
| 生产 fail-closed 逻辑 | 无回归（incomplete/stale/duplicate 拒绝矩阵 28 绿在 68 内） |
| 单实例唯一性 | 无回归（七场景矩阵 + 停用容器语义在 68 内） |
| CLI/Deployment 解耦 | 无回归（无 CLI 耦合/无需 CLI 配置用例在 68 内；生产代码零改动） |

其余 11 个模块测试自 `dbc0ffcc0` 以来零文件变更，第四/五阶段结果继续有效。

### 11.4 裁决更新

```ini
MODULE_REGRESSION = PASS（D1 关闭，12 模块全绿）
SINGLE_INSTANCE_PRODUCTION_READY = YES
```

INT-002=PASS 维持；`INT_001_003_004_11 = BLOCKED`、`REAL_E2E = BLOCKED`、
`MANUAL_CROSS_HOST_RECOVERY = BLOCKED`（无双主机环境）**原状态保留**，不伪造测试结果。
D2/D3（P3）仍开放。未创建 PR、未合并 main、未修改冻结设计。
