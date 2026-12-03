# wind-hub 测试体系设计独立复测报告

日期：2026-12-03 ｜ 执行：Claude Code（独立复测）
任务：对分支 `refactor/test-architecture-design-20261202` 的测试体系设计进行独立审查与复测。
本轮不迁移测试目录、不修改生产代码；仅提交本报告与原始证据，设计问题移交 ChatGPT。

## 0. 基线与方法

| 项 | 值 |
|---|---|
| 复测基线 SHA | `3aca8a28c289755880460ea6e3a479eea5e3be8d`（预期 HEAD 一致，fetch 后远端同 SHA） |
| 工作树 | 干净；分支相对 main 仅 13 份 `docs/design/` 文档版本更替（R053–R098） |
| 环境 | `python3 scripts/dev.py env` PASS（conda `wind-hub`，Python 3.11.16） |
| 未触碰 | `main`、`tests/`、`src/`、`third_party/dc-ems`、`docs/audit/d10_*`；无 PR/rebase/force push |
| 方法 | 文档通读（总体 v1_38、跨模块 v0_57 全文；10 份模块/部署设计按第 9 章判据逐 UC 审查）＋机械核验（pytest 收集、ID 提取、迁移映射、Mermaid/模板检查、deploy/src 文件系统核查）＋D10 报告边界比对 |

覆盖的 13 份文档：总体逻辑架构设计 v1_38、跨模块测试设计 v0_57、容器化部署系统设计 v1_5、CLI v1_65、Collector v1_55、Commander v1_66、Configuration_Service v1_34、Contracts v1_54、Core v1_53、Data_Generator v1_71、Sink_Service v1_89、Storage_Service v1_21、industrial_gateway v1_61。

## 1. 裁决总表

| 裁决项 | 结果 | 一句话依据 |
|---|---|---|
| DESIGN_SPEC_VALID | **FAIL** | 分类/目录/marker/验收框架自洽，但存在与 `ai_shared/rules/testing.md` 的分类权威冲突、实测原则与残留无依据目标矛盾、16 处 Mermaid 强制 init 缺失等模板违规（§2） |
| USECASE_TRACEABILITY | **FAIL** | ID 唯一性通过（86/86），但 73 个模块 UC 无 TC/nodeid 映射且九要素系统性缺失，多职责无 UC 承接（§3） |
| TEST_MIGRATION_READY | **PASS** | 334 个受管测试文件全部落入 9.9 迁移表、零遗漏零重复零错误归属，门禁方案可行；实施前置条件见 §4 |
| CI_MIGRATION_READY | **PASS** | 9.6/9.9 对 CI、marker、GitHub Actions、Fixture/Support、conftest、pyproject、ci_gate/ci_scope 均有明确迁移策略；同步前置条件见 §5 |
| DEPLOY_SRC_CLEAN | **PASS** | 本机不存在 `deploy/src/`，Git 零记录、零引用、零脚本使用；Docker 构建上下文唯一指向仓库根（§6） |
| D10_ACCEPTANCE_UNCHANGED | **PASS** | D10 `NOT PASS` 裁决与 20 项分母、S-2/S-3、DCEMS license、部署/夹具缺口、未执行容量与可靠性用例全部保留（§7） |

说明：本轮发现均为设计/文档侧问题与既有测试收集漂移，不含本分支引入的测试代码回归；按任务约定不做大规模修复，问题清单（§8）移交 ChatGPT。

## 2. DESIGN_SPEC_VALID（FAIL）

### 2.1 分类框架本身自洽（PASS 子项）

总体设计第 9 章的测试规范框架内部一致，可直接作为迁移依据：

- 9.2 二维 marker（范围 `unit/module/cross_module/e2e` × 目标 `functional/performance/reliability`）正交、唯一，辅助 marker 不承担分类职责；
- 9.3 冻结目录为封闭清单，`unit` 不单列目录、`contract/` 与 `contracts/` 不并存、禁止 `current_*`/`d10_*`/`tests/src/` 类临时目录；
- 9.4 ID 规则（`<MODULE>-UC-<NNN>`/`<MODULE>-TC-<NNN>-<NN>`、XMOD/E2E 前缀、E2E-01..10 与 CTRL-01..10 冻结场景不强制重编号）与 9.5 三分母（设计覆盖/执行覆盖/通过情况）定义清晰；
- 9.7 能力测量（MEASURED）与目标验收（TARGET_PASS/FAIL）二分正确，"不要求在首次基线测量前人为指定吞吐/CPU/RSS/P95/P99 或固定恢复秒数"符合任务第 6 项要求。

### 2.2 未满足条件（FAIL 依据）

1. **P1｜分类权威冲突**：设计 9.2/9.3 宣称"本章是测试分类、目录、追溯与验收制度的唯一权威"并退役 `component/contract/integration/system/soak/capacity` 分类，但治理规则 `ai_shared/rules/testing.md` §1/§2（routing 指定的测试规则入口）仍以 `tests/unit|component|contract|integration|system|reliability|performance|soak` 一级目录和同名层级 marker 为正式体系，两套目录/marker 分类直接矛盾且互不引用。迁移前须经 `rule-update` 同步 testing.md，否则 CI 迁移将违反治理入口。
2. **P1｜实测原则与残留无依据目标矛盾**（任务第 6 项）：
   - `Sink_Service_软件设计_v1_89.md:578`"记录 points、device records、builder、broker confirms，单实例 30×500×10 为目标"——与历史实测（RT/REL 硬顶 125 批/s≈6.25 万值/s、长测准入 300 批/s 失败、可持续 110–116 批/s）相悖，59a5df356 的"基于实测容量"整改未覆盖此句；
   - `Storage_Service_软件设计_v1_21.md:400`"单实例容量基准 30 台×500 点×10 Hz，不引入多实例 Storage"——无实测证据出处，与 20261124 长测准入记录存在张力；
   - `Data_Generator_软件设计_v1_71.md:341`"性能与可靠性须先冻结负载、时长、时限、资源阈值"与 9.4"首测前不要求人为指定阈值"直接冲突；
   - 多份模块文档（Sink/Storage/Collector/CLI/Core/Contracts 用例章前言）"阈值冻结后才可判 PASS"未衔接 9.7 的 MEASURED 状态——无冻结目标时能力测量无法闭环。
3. **P2｜Mermaid 强制 init 缺失 16 处**（违反各文档第 1.2 节"必须"条款）：CLI/Collector/Commander/Contracts/Core/Storage/industrial_gateway 各 1、Data_Generator 7、Sink_Service 1、总体设计 2（含自身图 4-1/6-1）。合规样板：Configuration_Service 6/6、跨模块 2/2、部署 2/2。
4. **P2｜图表编号/模板违规**：
   - Data_Generator 第 14 章 6 张图全部误编"图 10-x"且缺 10-1（:520–:1011）；
   - Sink_Service 第 14 章缺图 14-1/14-6、表 14-1；Storage_Service :422/:441 表误编"表 10-2/10-3"（应为 14-x）；
   - "表 1-2"重号：总体设计 :91/:150 与部署设计 :207/:266 均将 Mermaid 表与高亮配色表同编 1-2（跨模块 v0_57 的 1-2/1-3 是正确做法）；
   - 部署设计 :682 YAML 代码块闭合符为两反引号，正文被卷入代码块；目录（:151–163）漏第 12 章；CLI/Core/Contracts 目录漏收 UC 章节（第 13/12/13 章）；
   - 各模块文档正式 UC 表普遍无表题。
5. **P2｜交叉引用不准**：总体 9.1"各模块设计第 4 章定义业务用例和验收条件"与实际不符——CLI 为第 13 章、Contracts 为第 13 章、Core 为第 12 章、部署为第 12 章；`industrial_gateway_软件设计_v1_61.md:429`"协议细节见第 12 章"指向错误（第 12 章为故障与运行状态）。

### 2.3 任务第 10 项：Commander 的 G1/G2 角色协调性（PASS）

冻结语义（跨模块 v0_57:218/258/329、总体 :188/:205–214：G2=device_field 源/被动设备协议侧，G1=plant_control 的 Sink 工业输出+DCEMS 控制写入侧，控制链 DCEMS→G1→Commander→目标 Gateway(G2)→DG）在全部 13 份文档中一致、无颠倒：

- Commander :345/:346/:358–362（CMD-UC-001 来自 Gateway1、CMD-UC-002 目标 Gateway2 Task、图 5-1 控制链）逐条吻合；
- industrial_gateway :306/:403 与冻结语义逐字对应；Sink/Contracts（:834/:842）/Collector/DG 表述一致；Configuration 无角色表述。
- 次要措辞问题（不构成颠倒，列入 P2）：industrial_gateway :393"身份"vs 总体 :188"配置角色"；:399"以真实工业配置为准"缺"角色边界冻结不得更换"限定；部署图 4-2（:339–354）把 DCEMS→G1→Commander→目标 Gateway→DG 压缩为两跳，建议按总体图 4-1 补全；Collector :358"DG 工业源 Task"未指名 G2 源 Task。
- 建模缺口（P2）：Configuration DDL `serv_gateway`/`task_gateway`（Configuration :1074–1086/:1294–1304）无 G1/G2 角色字段，配置层无法拒绝"G1 角色 Task 配 device_field"类错误，削弱角色冻结的可校验性。

## 3. USECASE_TRACEABILITY（FAIL）

### 3.1 ID 唯一性（PASS）

86 个唯一 ID（73 UC + 13 TC）：CFG 6、CLI 5、CMD 6、COL 6、CORE 5、CTR 5、DEP 6、DG 6、GW 6、SNK 6、STO 7、XMOD 4、E2E-UC 5、E2E-TC 13。定义行（表行）零重复；E2E-TC 范围记法（01..05 等）展开后仍唯一；跨文档出现的重复均为引用/追溯行，合法。E2E-01..10 与 CTRL-01..10 冻结场景在跨模块 §7.1/7.2 各 10 行完整保留，并经 §9.2 映射到 10 个现有测试文件（test_scenario_matrix/three_exit/runtime_reload/full_chain_fault/deployment_modes/capacity/soak/control_matrix/control_safety/dcems_vendor_contract，均存在于 `tests/current_e2e/`）。

### 3.2 未满足条件（FAIL 依据）

1. **P1｜映射链断裂**：`<MODULE>-TC-*` 测试用例 ID 仅 E2E 域存在（13 个）；73 个模块 UC 无任何 TC 或 pytest nodeid 映射，且模块文档 UC 表不含测试映射列。"设计用例 ID → 测试用例 ID → pytest nodeid"链路只能对 20 项 E2E/CTRL 建到文件级（非 nodeid 级）；其余映射被设计显式推迟到迁移后版本化（跨模块 :336）。
2. **P1｜九要素系统性缺失**：按总体 9.4"正式用例至少明确 ID、需求/约束、前置与输入、执行事件、可观察行为、拒绝/异常分支、验收谓词、环境前置、范围与目标"，模块 UC 表普遍为 4 列简表：**全部 73 个 UC 缺"范围与目标"标注**（无法据 9.2 无歧义分配 marker），"执行事件/环境前置"普遍缺失，"拒绝/异常分支"多未列，验收谓词与观测合并且多数不可判定（如"边界和物理响应""真实客户端正确"）。九要素齐备度最高为部署 DEP-UC（唯一带范围/目标列）。
3. **P1｜职责无 UC 承接**（用例分母漏项，按模块）：
   - Contracts：Reload 契约、UpdateResources CAS/幂等、数据库传输不变量（header+SHA-256/中断不得 restored=true）、管理员 Bearer 鉴权、分页 token 拒绝五块零 UC；:871 契约验证覆盖清单 12 项中至少 7 项与 :877 UC 表脱节；
   - Core：Reload 串行化/四结果枚举、引导参数解析、Info/Status 组装（Docker Running≠READY）、SIGTERM 释放、数据质量校验零 UC；
   - CLI：数据库文件管理（db-info/check/export/restore）、业务操作命令族、Configuration 不可达降级、错误分类/返回码零 UC；
   - Commander：Reload 语义、容量上限拒绝、审计 Outbox 发布/补发零 UC；
   - industrial_gateway：模拟变量注入、FC15/FC16 多点独立转发、IEC104 Select 不重复下发、UNKNOWN/REJECTED 状态、测量/控制空间隔离不变量、gRPC 变量接口零 UC；
   - Configuration："只实现 Common、不注册业务 Reload、恢复不通知业务"负向契约无 UC；CFG-UC-006 越出单模块边界（业务侧断联行为应归 XMOD-UC-002）；
   - Collector：冷启动无配置不 READY、SIGTERM、ReadPoints/总召超时不冒充完成、指标诊断零 UC；
   - DG：电网/PPC 模型、模型状态与配置状态分离（场景切换不丢积分状态）、冷启动/Reload 生命周期零 UC；无性能 UC；
   - Storage：单实例多 Farm（serv_storage_farm）、Reload/RESTART_REQUIRED、分区撤销 fence、查询性能零 UC；
   - Sink：Reload 热切换、SIGTERM 在途 ACK 责任、14.3 输出策略/14.4 多 Durable 结算零 UC；
   - 部署：DCEMS 边界（授权缺失 BLOCKED、外部系统不启停）无 UC；12.1 构建上下文检查未映射入 DEP-UC-006 验收谓词。
4. **P2｜现有测试侧映射缺口**：`tests/current_e2e/` 的 test_storage_levels/operations/quality、test_business_fault、test_dcems_control、test_recovery、test_reconcile_unit、test_d10_matrix_contract 共 8 文件无 UC/TC 映射（§9.2 仅列 10 文件）；9 个文件因生产导入漂移无法收集（见 §4），其 ~93 个 def/parametrize 实例不在冻结清单内。
5. **P2｜性能/可靠性 UC 要素不全**：COL-UC-006 工况仅"30 台"（缺 500 点×10 Hz、60/600 s 窗口、监测量、统计方法）；SNK-UC-006、STO-UC-007 同类缺失；GW-UC-006、CMD-UC-005/006、CORE-UC-004、CFG-UC-006、DEP-UC-005 等可靠性向用例缺 9.4 故障模型五要素且未标 reliability。

### 3.3 任务第 5 项：三出口同源真实链路（PASS 子项）

跨模块 v0_57 §2/§3.1–3.2/§11 完整保留同一源激励三出口验收：FL-DCEMS/FL-REDIS/FL-TD 三条均要求"同一个真实源以及完整公共上游"，禁止分段拼接/旁路写入/三出口分别注入；§8.2 run_id 因果对账与 §8.3 反例测试（交换设备、反转无功、CDAB 字序、旁路直写、旧值伪新、ACK≠执行/入库等）齐备；FULL_CHAIN_PASS 要求七裁决项全 PASS 且"任何单独 INT 或单出口 PASS 均不能作为 FULL_CHAIN_PASS"。E2E-UC-001→tests/e2e/three_exit 映射明确。**未削弱**。

## 4. TEST_MIGRATION_READY（PASS）

证据：`docs/audit/test_arch_design_retest_runs/02_file_migration_map.txt`（文件级映射草案）。

- **零遗漏**：`git ls-files tests/` = 334 个受管文件（与 9.9 声称一致）+ `scripts/ads_symbol_export/tests/` 6 个；9.9 迁移表逐行覆盖全部目录，机械映射 195 个含收集 nodeid 的文件全部命中规则/条件行，未覆盖=0。
- **零重复/零错误归属**：各规则行互斥；条件行（current_e2e 逐条确认、src/component 按被测主体、tooling 测试与工具拆分、contract 按是否真实启动系统拆分）均有明确判定标准，与 9.3 冻结目录一一对应。
- **冻结清单已可生成**：`pytest --collect-only -q` @ 基线 = 1948 nodeid / 195 文件，已存档；9.8"迁移前后对比 nodeid/参数化案例、断言、验收阈值、CI 引用"的门禁方案可行。
- **未声称已迁移**：9.9 明确"此处定义路径归属规则，不声称已完成迁移"，与任务"不提前大规模迁移"一致。

实施前置条件（不构成本项 FAIL）：
1. 9 个文件当前无法收集（`tests/collector/component/test_acquisition_runtime.py`、`tests/core/application/test_watchdog_settings.py`、`tests/data_generator/integration/test_history_reader.py`、`tests/storage_service/{integration×3,unit×3}`，ImportError：`SharedConfigPaths`/`RuntimeSettings`/`load_storage_config` 已从生产 API 移除、`tests.data_generator.conftest` 相对导入断裂；静态合计 ~93 个测试实例）。9.9 的"无法收集的**环境相关**项目单列报告"条款未覆盖此类导入漂移，须先由 ChatGPT 裁定陈旧测试 vs 生产缺陷并修复或扩展单列条款，否则"冻结全部 nodeid"前置无法满足。
2. 逐文件归属与 nodeid 级映射在实施轮完成；`tests/industrial_gateway/test_modbus_codec.py`、`test_variable_leases.py` 等模块根散文件按"模块专属测试按设计用例业务能力归属"落位。

## 5. CI_MIGRATION_READY（PASS）

- 9.6 定义 CI 顺序（收集→二维 marker 唯一性校验→nodeid 与设计矩阵互检→必测缺失检测→按受影响模块选择），9.8 定义合并阻断式自动校验（文件丢失/参数化减少/必测缺失/断言删减/CI 路径失效）；
- 9.9 迁移复查清单覆盖 `pyproject.toml`、`scripts/ci_gate.py`、`scripts/ci_scope.py`、全部 GitHub Actions（现存 7 个 workflow，其中 ci-performance 等引用 `tests/src/performance|reliability`）、测试相对导入、文档引用、专用测试执行器与独立复测入口；
- Fixture/Support 边界（9.3：局部 fixture→模块 conftest、共享装配→fixtures/、断言/观测工具→support/、不得复制生产算法）与现状（tests/fixtures 41 文件、tests/support 25 文件）对应清晰；
- marker 迁移策略（9.2：旧 marker 迁移前保留可执行性并建立等价映射、不先删除）可执行。

同步前置条件：`ai_shared/rules/testing.md` 须随迁移经 `rule-update` 同步到二维 marker/冻结目录体系（§2.2-1）；`tests/conftest.py` 自动打标（现按 `_LEVEL_MARKERS` 旧层级）须重写到新二维 scheme（9.9 仅隐含于"顶层 conftest 整理"，建议显式列入）。

## 6. DEPLOY_SRC_CLEAN（PASS）

证据：`docs/audit/test_arch_design_retest_runs/05_deploy_src_check.txt`。

| 检查项 | 结果 |
|---|---|
| 本地文件系统 `deploy/src/` | **不存在**（deploy/ 实际内容：Dockerfile、compose.yaml、configuration.yaml、cli.yaml、env.example、windhub_configuration.sqlite3、build_release.py、USAGE.txt、__pycache__） |
| Git 跟踪 | 0 条；`git log --all -- deploy/src` 0 条历史 |
| 脚本生成/使用 | 无；全仓引用仅总体设计 :370 与部署设计 :867 两条禁止性条款 |
| 未提交修改/用户数据 | `git status deploy/` 干净（deploy/.env 已被 .gitignore） |
| Docker 构建上下文 | `deploy/Dockerfile:22/:37` 为 `COPY src/contracts`/`COPY src ./src`，必须以仓库根为上下文；compose.yaml 无 build 段；仓库无任何 `docker build` 入口（build_release.py 仅导出已固定镜像），不存在以 deploy/ 为上下文的构建路径 |

结论：无需清理，也不存在阻塞。按总体 9.10"不得在 Git 无记录时声称已完成清理"，本报告只陈述"本机不存在该目录"。根目录 `src/` 未触碰。建议补强：部署设计 12.1 可补一句显式禁令"禁止从 deploy/ 目录作为构建上下文"（现仅正向表述）。

## 7. D10_ACCEPTANCE_UNCHANGED（PASS）

- 分支未触碰 `docs/audit/d10_independent_acceptance_20261202.md` 与 `docs/audit/d10_runs/`；D10 裁决 **NOT PASS / READY_FOR_D11 不成立** 原样保留。
- 设计文档逐项保留 D10 验收边界（跨模块 §7.6、总体 9.4/9.7）：20 项分母（E2E-01..10+CTRL-01..10）不变（总体 :339"原定 20 项分母和历史门禁保持不变"、跨模块 :322/:402"不得以合并 TC 减少必测分母"）；S-2（Storage 映射重 pin）、S-3（Gateway Sink 引用键冲突）、DCEMS license 硬阻塞、部署等价环境与质量故障 fixture 缺口、E2E-07/E2E-10/soak 未执行全部在案；冻结阈值（99% 源覆盖、120 s/180 s 排空、7 s 注入/30 s 观察）在 E2E-TC-004-01/02 与 E2E-TC-005-02 中明确"仅对原验收保持有效、不得擅自变更"。
- 总体 9.4"已经正式冻结的既有验收阈值不得在 D10 复测时追溯修改"与 9.11"设计复测通过不解除 DCEMS license、Storage 重 pin 或 Gateway 引用语义等 D10 阻塞"成立；本轮设计复测结论不解除 D10 生产验收阻塞。

## 8. 问题清单（移交 ChatGPT；P1 须在测试迁移实施前修复）

**P1**
1. 同步 `ai_shared/rules/testing.md` 与设计 9.2/9.3 的目录/marker 分类（经 `rule-update`），消除双重权威（§2.2-1）。
2. 清除残留无依据容量目标：Sink :578、Storage :400 改为实测工况/能力曲线表述或引用实测出处；DG :341 及各文档"阈值冻结后才可判 PASS"衔接 9.7 MEASURED 状态（§2.2-2）。
3. 模块 UC 表按 9.4 九要素重写：补执行事件、拒绝/异常分支、环境前置、可判定验收谓词，**全部 73 个 UC 标注范围/目标 marker**（§3.2-2）。
4. 补齐职责 UC 缺口（§3.2-3 各模块清单），尤其：Contracts 五块核心契约、Core/Commander/Collector/Sink/Storage 的 Reload 链、Configuration"仅 Common 无业务 Reload"负向契约、Gateway FC15/16 与隔离不变量、DG 电网/PPC 与状态分离、部署 DCEMS 边界。
5. 建立 `<MODULE>-TC-*` 测试用例 ID 与 nodeid 级追溯矩阵（迁移清单版本化）；将 8 个未映射 current_e2e 文件纳入 UC 映射（§3.2-1/4）。
6. 裁定并处理 9 个收集错误文件（陈旧测试 vs 生产缺陷），使 `pytest --collect-only` 可冻结全量 nodeid（§4 前置条件 1）。

**P2**
7. 16 处 Mermaid 块补 `%%{init: {"<图类型>": {"useMaxWidth": true}}}%%` 首行（§2.2-3）。
8. 图/表编号修正：DG 图 14-x 重排、Sink 补 14-1/14-6/表 14-1、Storage 表 10-x→14-x、总体与部署"表 1-2"重号、部署 :682 YAML 围栏、部署目录补第 12 章、CLI/Core/Contracts 目录补 UC 章节（§2.2-4）。
9. 交叉引用修正：总体 9.1"第 4 章"表述、industrial_gateway :429"见第 12 章"（§2.2-5）。
10. G1/G2 措辞对齐：industrial_gateway :393/:399 补限定、部署图 4-2 控制链补全五环节、Collector :358 指名 G2 源 Task；评估 serv_gateway/task_gateway 增加角色字段或等效约束（§2.3）。
11. 各模块 UC 表补表题；Configuration :401 标点；Contracts :871 清单与 UC 表闭合（§3.2-3）。

## 9. 证据路径

| 证据 | 路径 |
|---|---|
| pytest 收集与 9 个错误明细 | `docs/audit/test_arch_design_retest_runs/01_collect_errors.txt` |
| 文件级迁移映射草案（nodeid 数→原始文件→规划归属） | `docs/audit/test_arch_design_retest_runs/02_file_migration_map.txt` |
| 全部 UC/TC ID 与定义位置、E2E/CTRL 冻结场景行 | `docs/audit/test_arch_design_retest_runs/03_design_test_ids.txt` |
| 13 文档 Mermaid init 逐块核查 | `docs/audit/test_arch_design_retest_runs/04_mermaid_init_check.txt` |
| deploy/src 专项核查 | `docs/audit/test_arch_design_retest_runs/05_deploy_src_check.txt` |
| D10 原始验收（未改动） | `docs/audit/d10_independent_acceptance_20261202.md`、`docs/audit/d10_runs/` |
| 收集 nodeid 全量清单（1948 行） | 生成于复测会话 `/tmp/collect_nodeids.txt`；迁移实施轮应按 9.9 重新冻结并入库 |

## 10. 最终结论

| 裁决项 | 结果 |
|---|---|
| DESIGN_SPEC_VALID | **FAIL** |
| USECASE_TRACEABILITY | **FAIL** |
| TEST_MIGRATION_READY | **PASS** |
| CI_MIGRATION_READY | **PASS** |
| DEPLOY_SRC_CLEAN | **PASS** |
| D10_ACCEPTANCE_UNCHANGED | **PASS** |

复测基线 HEAD：`3aca8a28c289755880460ea6e3a479eea5e3be8d`。测试体系设计的总体框架（二维 marker、冻结目录、ID 制度、三分母、实测二分、三出口同源验收）成立且 D10 边界保持不变；**不通过项集中在模块用例层的要素/映射完整性与若干文档规范缺陷**，按 §8 清单整改后可进入测试迁移实施轮。D10 生产验收阻塞不因本轮设计复测结论而解除。
