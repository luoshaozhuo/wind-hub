# wind-hub 独立集中测试验收（INT / Deployment / 全量回归）

- 执行：Claude（独立测试执行、测试代码审查、验收报告；不开展新功能开发）
- 日期：2026-12-10
- 分支：`feat/frozen-design-implementation-20261207`
- 基线 HEAD：`38fadb9ace0240e54431d376d2ecb2f8806a6de9`（=origin 同步点，工作树干净）
- 验收对象：上轮验收（`e39e6f897`）之后的 83 提交交付（Deployment 共享模块抽取、INT-11 入口、
  Manifest 签发/OCI 候选构建工具与供给自动化文档等）+ 全仓回归
- 证据归档：`docs/audit/int_acceptance_20261210_evidence/`（10 份原始日志 + 命令/退出码清单）

```ini
FROZEN_DESIGN_UNCHANGED = PARTIAL
STATIC_CHECK = FAIL
TEST_COLLECTION = PASS
MODULE_REGRESSION = FAIL
DEPLOYMENT_REGRESSION = FAIL
INT_002 = PASS
INT_001_003 = BLOCKED
INT_11 = BLOCKED
MANIFEST_OCI_REVIEW = PASS
SYSTEM_P0_CLOSED = NO
READY_FOR_REAL_INT = NO
READY_FOR_FULL_E2E = NO
PRODUCTION_READY = NO
```

**裁决要点**：
1. **3 个新增缺陷（交 ChatGPT 集中整改）**：①`src/deployment/service.py` 引用 pb2 违反
   core 架构分区规则（`test_pb2_only_in_allowed_zones`）；②CLI `service compose` 对
   不安全动作的允许清单拒绝被 bootstrap YAML 加载抢先，违反“拒绝须先于加载配置”的
   安全顺序契约（10 参数全 FAIL，442328fee 重构引入）；③c8cfad725 给结构检查器加
   “module 必须有专属入口”规则未同步其单测（1 陈旧失败）。
2. **INT-002（Configuration→业务显式 Reload）真实执行 PASS**（2 nodeid，真实
   Configuration gRPC + collector_plan + RuntimeReloadManager，零 Mock）。
3. **INT-001/003/004/11 真实执行 BLOCKED**（fixture 级 fail-closed 实证：无
   `WIND_HUB_INT_MANIFEST`、OCI 自有镜像未构建部署、DCEMS Vendor 镜像/许可不可得）；
   INT-001/003 E/R 与 INT-11、Manifest 签发、OCI 构建工具**测试代码审查 PASS**，
   附 P3 覆盖缺口清单。
4. **Deployment 专项**：TOCTOU（预检期输入漂移/Hash 复查）、文件指纹（dev+ino+sha256
   输入快照两阶段比对）、本地 flock、Compose 项目隔离、独立配置契约、CLI 交互与退出码
   全部 PASS；仅上述 CLI 顺序契约回归 FAIL。
5. **既有基线债务 2 项 UNRELATED 维持**（OEM 地址漂移、Seed Schema 版本阻断）；
   sink 真实链路 2 测试在供给真实 NATS/Redis 后 16/16 全绿（环境供给问题非产品缺陷，
   但夹具不自供给、缺服务时 FAIL 而非 skip/BLOCKED，记 P2 测试面债）。
6. **交付面新增静态债**：ruff check +7、ruff format +12（均在交付触碰文件内），
   mypy 58/11 与基线持平。

---

## 1. Git 基线与冻结设计核验

### 1.1 基线核实

`git fetch origin` 后 `HEAD == origin/feat/frozen-design-implementation-20261207 ==
38fadb9ac`，`git status` 干净；上轮验收提交 `e39e6f897` 为 HEAD 祖先，交付窗口
`e39e6f897..HEAD` 共 83 提交。

### 1.2 冻结设计文件核验（FROZEN_DESIGN_UNCHANGED = PARTIAL 的依据）

现行 14 份冻结设计（总体 v2_7、跨模块测试设计 v2_21、12 份模块设计）在交付窗口内
**内容零修改**（`git diff e39e6f897..HEAD -- docs/design/` 逐文件核实）；本验收执行
期间亦零改动。窗口内设计目录存在一次**部署域设计整合事件**，单列披露：

| 变更 | 提交 | 性质 |
|---|---|---|
| 新增 `Deployment_软件设计_v1_0.md`（1130→1324 行） | e75de0ce4 创建、950244a2a/67610c4de/b49c8db29 等修订 | 容器化交付与共享 Deployment 应用合并为单一权威，声称“保留物理 Ubuntu 安装与发布契约、修复追溯矩阵” |
| 移除 `wind-hub_容器化部署系统设计_v2_14.md` | e75de0ce4 等 | 被上述 v1_0 整合取代 |
| 移除 `EnergyManager_软件设计_v2_22.md`、`wind-hub_跨模块测试设计_v2_20.md` | d88720a7d/ebd22c7bb | 已废止旧版本清理（现行 v2_23/v2_21 在窗口前已存在） |

除部署域外其余 13 份现行设计零修改，测试结论对冻结要求的符合性不受影响；
部署域测试与设计在同一窗口内共同演进（存在自证一致性风险），其整合的“契约保真”
声称**未经本验收独立审计**，请按冻结流程确认授权或补审。

## 2. 静态检查（STATIC_CHECK = FAIL 的依据）

| 门禁 | RC | 结果 | 归属 |
|---|---|---|---|
| Ruff check | 1 | 74 errors | 67 `src/energy_manager`（历史债，与基线一致）+ **7 新增** |
| Ruff format | 1 | 49 files | 37 历史债（35 energy_manager + commander/data_generator 各 1，与基线一致）+ **12 新增** |
| Mypy | 1 | 58 errors/11 files | 与既有基线持平 |
| Import-linter | 0 | 23 kept / 0 broken | PASS |
| Compileall | 0 | exit 0 | PASS |
| Proto 一致性 `generate_rpc.py --check` | 0 | exit 0、contracts/ 零 diff | PASS |

新增债明细（均在本交付触碰文件内，交 ChatGPT 顺手整改）：

- ruff check 7：`tests/cli/deployment/test_b8_deployment_preflight.py` E501×2、
  `tests/cli/deployment/test_current_cli_contract.py` I001×2、
  `tests/contracts/test_six_module_common_rpc.py` I001×1、
  `tests/support/prepare_{control_,}e2e_supply.py` SIM117×2
- ruff format 12：`src/deployment/service.py`、tests/cli×3、tests/contracts×1、
  tests/cross_module×5（attest_manifest/build_candidate/test_common_real/conftest/
  test_xmod_fault_recovery_real）、tests/support×2

## 3. 测试收集、结构与 TC 台账（TEST_COLLECTION = PASS）

| 项 | 证据 | 结论 |
|---|---|---|
| 全仓收集 | `pytest --collect-only -q` → 2821 collected，RC 0 | PASS |
| 测试结构 | `check_test_structure.py` → PASS（282 文件，规范化功能目录） | PASS |
| TC→nodeid 台账 | `test_tc_nodeid_ledger.py` + `test_module_tc_ledger.py` 全 PASS；`DESIGN_TC_GAPS` 为空（入口全登记，执行状态另行取证）；INT-11 新登记 27 nodeid 与 @parametrize(9 roles) 三方一致 | PASS |

注：结构检查器**自身单测** 1 失败（A3，见 §6），归模块回归记账，不影响上述三项门禁结论。

## 4. 模块与 Contracts 完整回归（MODULE_REGRESSION = FAIL 的依据）

分批串行执行（首轮并行互扰已排除，见证据清单注）：

| 范围 | 计数 | passed | failed | skip/xfail | 说明 |
|---|---|---|---|---|---|
| core+contracts+configuration_service+energy_manager | 996 | 992 | 2 | 1s+1x | 1 新增（A1）+1 UNRELATED（B1） |
| collector+commander+industrial_gateway+data_generator+cli | 742 | 732 | 10 | — | 10 全部为 A2（同缺陷 10 参数） |
| sink_service+storage_service+scripts | 982 | 864 | 2 | 116s | 1 新增（A3）+1 UNRELATED（B2）；sink 2 项供给真实服务后转绿（C1/C2） |
| cross_module | 52 | 6 | 0 | 46 BLOCKED | INT-002 2 项 + 反例 4 项 PASS；其余 fixture 级 BLOCKED |
| e2e | 49 | 0 | 0 | 49 BLOCKED | 探针实证 `WIND_HUB_D12_MANIFEST` fail-closed |

合计 2821 = 996+742+982+52+49，全部 nodeid 有归属。产品语义新增失败 3 项
（A1/A2/A3），既有 UNRELATED 2 项（B1/B2），环境阻断与既有登记不计入新增。

**防误判声明**：本报告不把收集成功、Kafka ACK 或协议 ACK 解释为端到端成功；
cross_module 的 46 项 errors 与 e2e 49 项均按 BLOCKED 保留正式分母，不以 skip/xfail
或 Mock 替代真实 INT/E2E 证据。

## 5. Deployment 专项回归（DEPLOYMENT_REGRESSION = FAIL 的依据）

| 专项 | 测试 | 结论 |
|---|---|---|
| 独立配置契约 | `test_shared_deployment_settings_require_no_cli_bootstrap`、`test_configuration_sqlite_seed_and_cli_endpoint_are_consistent`、`test_independent_configuration_database_is_read_only_seed` 等 | PASS |
| CLI 调用与退出码 | `test_cli_interactive` 5 项、`test_cli_preserves_deployment_exit_code`、`test_cli_maps_deployment_preflight_error`、`test_current_cli_contract` 其余 4 项 | PASS |
| TOCTOU | `test_guards_reject_input_drift_during_preflight`（预检期 compose 漂移拒绝）、`test_configuration_hash_recheck_rejects_midflight_changes`（真实 Configuration gRPC + Hash 漂移拒绝）、`test_caller_input_drift_before_deployment_lock_is_rejected` | PASS |
| 文件指纹 | 生产 `_fingerprints()`=（dev,ino,sha256）输入快照 + 锁前基线比对 + 部署后两阶段复查（`service.py:53-81,315-320`），测试双向覆盖 | PASS |
| 锁 | `test_local_flock_serializes_concurrent_deploys`（真实 fcntl.flock 独占；声明本地锁≠跨主机围栏） | PASS（P3：未调用 `_guarded_business_up`，锁与部署路径绑定仅靠约定） |
| Compose 安全 | `test_compose_project_isolation`、`test_plan_never_includes_configuration_or_external_services`、`test_up_rejects_invalid_selection`、`test_service_compose_rejects_nonbusiness_and_unsafe_actions` | **FAIL（A2）**，其余 PASS |
| 发布/镜像入口 | `test_deployment_scripts`、`test_image_entrypoint`、`test_docker_build_context`、`test_long_run_candidate_preflight` | 1 UNRELATED（B2），其余 PASS |
| B8 预检实证 | `test_b8_deployment_preflight` 7 项（真实 Compose 解析 + 真实 Configuration gRPC + 真实 Docker `--no-recreate`） | PASS |

**A2 缺陷机理（已复核 e39e6f897 对照）**：旧 CLI 在命令体内先做允许清单拒绝再加载
配置；442328fee“Typer 薄适配”重构后 `operate_service(action, service,
_deployment_settings(config))` 急切求值 `_deployment_settings`（bootstrap YAML 校验）
先于 `operate_service` 的允许清单检查，导致无/坏 bootstrap 时输出
“CLI bootstrap YAML does not exist or is a symlink”而非“only up/stop/start/ps/logs are
allowed / not managed”。不安全动作仍不会触达 Docker（fail-closed 残留成立），但违反
“拒绝须先于加载配置”的确定性契约，且错误信息随环境漂移。修复方向：允许清单拒绝
先于 settings 构造（命令体内联检查或 settings 惰性化）。

## 6. 失败 nodeid 全量清单与缺陷台账

### 新增缺陷（记录交 ChatGPT 集中整改，本验收不做修改）

| ID | nodeid / 位置 | 定性 | 证据 |
|---|---|---|---|
| A1 P1 | `tests/core/architecture/test_rpc_boundary.py::test_pb2_only_in_allowed_zones` | `src/deployment/service.py` 导入 common_pb2/configuration_pb2(_grpc) 但 deployment/ 不在 `_ALLOWED_PB2_PREFIXES`（规则：pb2 仅限配置/传输适配层与装配根）；串行稳定复现 | 批次1串行复跑 |
| A2 P1 | `tests/cli/deployment/test_current_cli_contract.py::test_service_compose_rejects_nonbusiness_and_unsafe_actions[up-configuration,stop-configuration,start-configuration,down-configuration,up-kafka,stop-redis,up-tdengine,up-cli,down-gateway-g1,restart-gateway-g2]` | CLI 安全顺序契约回归（§5 机理），10 参数同因 | 单测重跑 + `git show e39e6f897:src/cli/main.py` 对照 |
| A3 P2 | `tests/scripts/ci/test_test_structure.py::test_accepts_functional_owner_and_scope_markers` | c8cfad725 为 `check_test_structure` 增加“module has no dedicated test entrypoints”规则未同步该单测（临时目录缺 13 个 owner 入口被判违规）；生产检查器对真实树 PASS | `git show c8cfad725 --stat`（仅改检查器 1 文件） |

### 既有基线债务（UNRELATED，维持登记）

| ID | nodeid | 归属 |
|---|---|---|
| B1 | `tests/contracts/test_dcems_vendor_contract.py::test_oem_device_control_addresses_have_not_drifted` | OEM 地址漂移（多轮登记） |
| B2 | `tests/scripts/deployment/test_deployment_scripts.py::test_release_rejects_unpinned_image_without_docker` | Seed Schema 版本阻断（`align_standard_seed --verify` → “unsupported SQLite Schema version”，build_release 链路触发，多轮登记） |

### 环境阻断（产品无缺陷，真实服务供给后全绿）

| ID | nodeid | 处置 |
|---|---|---|
| C1 | `tests/sink_service/test_realtime_real_link.py::test_realtime_batch_lands_in_real_redis_through_real_nats` | 受管容器供给真实 NATS:2.10/Redis:7 后与 C2 合计 16/16 PASS |
| C2 | `tests/sink_service/test_p1_idempotence_and_redis_db.py::test_redis_db_index_selects_the_configured_logical_database` | 同上（F-4 db_index 真实落 DB3、DB0 无键实证） |

P2 测试面债：C1/C2 标注 `real_service`+`docker` 但夹具不自供给、外部服务缺失时以
ConnectionRefused FAILED 而非按测试规则 skip/BLOCKED，污染失败信号（交 ChatGPT）。

### P3 覆盖缺口（测试代码审查附带，不阻断）

1. `attest_manifest.main()` 文件安全路径（draft 拒符号链接、拒覆盖、O_EXCL+0600）
   无单测（`attest()` 主体 4 组单测齐全）。
2. `_configuration_hash` 负路径（ready=False、非法 hash）无单测（仅被 monkeypatch 绕过）。
3. `build_candidate.build()` 负路径（image_id 格式断言、revision 标签不符断言）无单测；
   git status 检查与 docker build 之间存在理论 TOCTOU 窗口（可接受，记录在案）。
4. `test_local_flock_serializes_concurrent_deploys` 不调用 `_guarded_business_up`，
   锁文件与部署路径的绑定仅靠约定。

## 7. INT 执行与独立审查

### 7.1 执行状态

| INT | 内容 | 状态 | 证据 |
|---|---|---|---|
| INT-002 | XMOD-TC-002 Configuration→业务显式 Reload | **PASS** | `test_configuration_mutation_activates_only_after_explicit_reload`、`test_restart_required_error_maps_to_restart_outcome` 显式重跑 6/6 绿（真实 Seed 私有副本 + ConfigurationRpcService + get_runtime_config + collector_plan + RuntimeReloadManager） |
| INT-001 | XMOD-TC-001 G2→Collector→NATS→Sink（含 E/R） | **BLOCKED** | 7 nodeid（3 协议 + mixed + 3 E/R）fixture 级 `BLOCKED: WIND_HUB_INT_MANIFEST is required`，零 Mock 退路 |
| INT-003 | XMOD-TC-003 Sink→Kafka→Storage→TDengine（含 E/R） | **BLOCKED** | 9 nodeid 同上（3 N + 6 E/R） |
| INT-004 | XMOD-TC-004 DCEMS↔G1↔Commander | **BLOCKED** | 3 nodeid 同上 + DCEMS Vendor 镜像/许可不可得（部署文档明示第三方现场提供）绝对阻断 |
| INT-11 | 九项 Common RPC 互操作 | **BLOCKED** | 27 nodeid（9 服务×3）同上 |

三重阻断：① `WIND_HUB_INT_MANIFEST` 未签发（fail-closed 实证）② wind-hub OCI 自有
镜像未构建部署、隔离堆栈未起 ③ Vendor DCEMS 不可得（限 004）。

### 7.2 INT-001/003 E/R 测试代码审查（PASS）

- 真实故障注入：`_fault_window` 仅 pause 真实运行容器（拒绝操作已停/已 pause 容器），
  故障窗 2-30s、恢复窗 5-300s 有界；真实 DG StartGeneration 于故障窗内产源。
- 防误判：真值=本代际 `_truth` 过滤（设备/点位/注入时刻）；匹配行必须同时满足全部
  观测出口（NATS + Redis 或 TDengine + Storage RPC，时/值/质量容差）；基线段
  `_observe_generation` 先行；证据显式记录 `kafka_ack_as_persistence: False`。
- 清理无泄漏：finally `_recover` + 未停即 StopGeneration，事后断言 Running 且非 Paused。
- 持久化对账：`reconcile_persisted` coverage_fraction ≥ 阈值（0-1 校验）。
- **E/R 分支实现度**：对照 v2_21 表 10-2/10-4，已覆盖代表性 E/R（001-NATS 失联→源驱动
  恢复；003-Kafka/Storage 故障→背压与重放）；“不合法质量不得编造 GOOD”“失效 pin 不得
  错误重放”等判据分支与各 TC 全分支矩阵**仍未实现**（上轮七项缺口之延续，REMAINING
  E/R BRANCHES=YES）。

### 7.3 INT-11 测试代码审查（PASS）

九方法 Descriptor 精确集合核验；GetServiceInfo/Status/Capabilities/Metrics/Events/
Diagnose/GetConfig/Watch/ReloadConfig 全走真实 gRPC + Bearer（entry 强制
`auth_required:true` 与 `WIND_HUB_INT_*` token_env）；`status.config_hash ==
config.config_hash == manifest.config_hash` 三重绑定；Watch 首帧 topic/sequence/
runtime_instance_id/Unpack 校验后 cancel；未授权 ReloadConfig 须 UNAUTHENTICATED/
PERMISSION_DENIED、非法 Watch topic 须 INVALID_ARGUMENT；ReloadConfig 仅在
`reload_authorized:true` 试运行且结果限 UNCHANGED/APPLIED、跑后 Hash 不变
（非变更试运行）；证据落 int_evidence_dir。入口存在即登记台账（27 nodeid），执行
状态独立取证未冒认。

### 7.4 Manifest 签发与 OCI 构建工具审查（MANIFEST_OCI_REVIEW = PASS）

- `attest_manifest.py`：只读签发（不启动服务/不写业务出口）；隔离绑定（run_id/project
  正则 + 后缀一致）；逐角色 docker_inspect 真实运行态 + image_id（sha256）+ 非外部角色
  `org.opencontainers.image.revision`==当前 git SHA；config_hash 走真实
  GetDatabaseInfo；占位符递归拒收；输出 O_EXCL+0600 拒覆盖。单测 4 组覆盖主路径与
  4 类拒收（非隔离/占位符/停容器/异源镜像）。
- `build_candidate.py`：脏树拒建（断言先于任何 docker build）、`WIND_HUB_SOURCE_SHA`
  构建参数 + 构建后 revision 标签==HEAD 复核、镜像 ID 格式断言、`windhub-int:{sha12}`
  标签（不触碰生产标签）。单测覆盖绑定与脏树拒收。
- 消费侧 `conftest.int_manifest`：manifest 为执行输入非推断部署；source_sha==HEAD、
  镜像 ID 与运行态 docker_inspect 双检、revision 标签复核、缺参与方即 BLOCKED。
- 供给自动化闭环：`tests/support/E2E_SUPPLY.txt` 五步工作流（构建候选→隔离堆栈→
  填草稿→一次性签发→env 执行）与 `manifest.example.json`（14 角色/3 段模板）齐备。
- 附 P3 缺口 4 项（§6）。

## 8. 测试前后容器管理

- 测试前：`docker ps -a` 为空（4 基础镜像 Kafka/NATS/Redis/TDengine 在位）。
- 测试中：仅按需创建受管容器 `accept-redis-16379`/`accept-nats-4222`（真实服务供给
  复测 C1/C2），未触碰任何持久业务数据卷。
- 测试后：`docker rm -f` 两容器，`docker ps -a` 归零（证据：commands_and_exit_codes.md）。

## 9. 结论

```ini
FROZEN_DESIGN_UNCHANGED = PARTIAL   # 13 份现行设计零修改；部署域 v2_14→v1_0 整合事件已披露待确认
STATIC_CHECK = FAIL                 # 新增 7 ruff check + 12 format（历史债 67/37、mypy 58/11 持平）
TEST_COLLECTION = PASS              # 2821 收集 / 结构 PASS / TC 台账 PASS（DESIGN_TC_GAPS 空）
MODULE_REGRESSION = FAIL            # 新增 A1/A2/A3；UNRELATED 2；环境阻断 2 供给后绿
DEPLOYMENT_REGRESSION = FAIL        # A2 CLI 安全顺序契约；TOCTOU/指纹/锁/隔离/配置契约全 PASS
INT_002 = PASS                      # 真实 Configuration 显式 Reload 2/2
INT_001_003 = BLOCKED               # 无 manifest/堆栈/自有镜像；E/R 审查 PASS、全分支矩阵未完
INT_11 = BLOCKED                    # 入口 27 nodeid + 审查 PASS；执行受环境阻断
MANIFEST_OCI_REVIEW = PASS          # 签发/构建工具与消费侧核验闭环，附 P3×4
SYSTEM_P0_CLOSED = NO               # B8 P0（Bootstrap 子集同集群静态不可证）仍开
READY_FOR_REAL_INT = NO             # 工具链/流程已备（本轮交付）；仍欠隔离堆栈部署+Manifest 签发+Vendor 许可
READY_FOR_FULL_E2E = NO             # E2E 49 项 D12 manifest fail-closed；INT 段未全部可执行
PRODUCTION_READY = NO
```

不将收集成功、Kafka ACK 或协议 ACK 解释为端到端成功；BLOCKED 项保留正式分母。
A1/A2/A3 及 P2/P3 测试面债移交 ChatGPT 集中整改后应以新的真实执行复验。
