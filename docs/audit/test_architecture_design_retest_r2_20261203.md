# wind-hub 测试体系设计 R2 独立复测报告

日期：2026-12-03 ｜ 执行：Claude Code（独立复测，第二轮）
任务：按首次报告（`test_architecture_design_retest_20261203.md`）§8 十一项问题逐项复测；修复 9 个 pytest 收集错误；重建 UC/TC→nodeid 精确映射并标记 MISSING；核验 334 受管测试文件与 D10 边界。

## 0. 基线与方法

| 项 | 值 |
|---|---|
| 复测基线 SHA | `06e78ab22d835d95e50a3f3a9182f21e72e79eb2`（预期 HEAD 一致，fetch 后远端同 SHA，工作树干净） |
| 整改增量 | 65 个文档/规则提交（17a26b0bc..06e78ab22）：13 份设计文档升版（总体 v1_39、跨模块 v0_58、部署 v1_6、模块各 +1）+ `ai_shared/rules/testing.md` 重写；**未含任何测试代码修改** |
| 本复测修改 | 测试侧小范围修复 9 个收集错误文件（+新增 `tests/storage_service/config_factory.py`），见 §5；生产代码零改动；`docs/audit/d10_*`、`third_party/dc-ems` 零触碰（git diff 实证） |
| 方法 | R1 十一项逐项内容级复测（非文件存在性检查）＋三组独立模块 UC 审查＋三组独立 TC→nodeid 映射（逐函数体核实）＋机械核查（Mermaid/图表编号/收集清单/文件计数）＋9 收集错误裁定与测试侧修复 |

## 1. 裁决总表

| 裁决项 | R2 结果 | R1 | 一句话依据 |
|---|---|---|---|
| DESIGN_SPEC_VALID | **FAIL** | FAIL | 十一项中 8 项 FIXED/3 项 PARTIAL；残留 GW:344 阈值措辞复发、性能六要素与可靠性"故障持续时间"要素深度缺口、Sink 图 14-5、GW:441 悬空引用、CMD-TC-003 幂等语义设计矛盾（§3） |
| USECASE_TRACEABILITY | **PASS** | FAIL | 251 个 ID 唯一无重复；147 个 TC 全部建立经实证的 nodeid 映射或如实标 MISSING（62 实现/68 部分/20 缺失），零虚构（§4） |
| PYTEST_COLLECTION | **PASS** | （并入迁移项） | 2059 nodeid 全量收集 0 错误；9 个收集错误全部裁定测试过时并按现行契约修复；7/9 文件测试全绿、2/9 存更深迁移债（§5） |
| TEST_MIGRATION_READY | **PASS** | PASS | 334 受管测试文件零丢失零减少，迁移归属表经复核仍全覆盖；断言不减（唯一退役断言有契约依据）（§6） |
| CI_MIGRATION_READY | **PASS** | PASS | R1 前置条件 testing.md 同步已完成；迁移策略维持完整（§7） |
| D10_ACCEPTANCE_UNCHANGED | **PASS** | PASS | D10 `NOT PASS`、20 项分母、冻结阈值、S-2/S-3/license/夹具缺口全部原样保持（§8） |

## 2. R1 §8 十一项逐项复测（明细见证据 14_r1_issue_by_issue.md）

| # | R1 问题 | R2 状态 |
|---|---|---|
| 1 | testing.md 双权威冲突 | **FIXED**（17a26b0bc 重写，v1_39 第 9 章为唯一规范源；残留：§3 旧词"Integration"、web/ 条件未复述） |
| 2 | 无依据容量目标与"阈值冻结才 PASS" | **FIXED 除 1 处**（Sink:587/Storage:410/DG:341 均改实测口径并衔接 MEASURED；**industrial_gateway:344"须先冻结…资源阈值"残留**，与总体 9.7 及本文 :363 自相矛盾；Sink:587"。。"笔误） |
| 3 | UC 九要素/范围目标标注 | **FIXED（结构）/PARTIAL（内容）**（全表 9/10 列、marker 全标注；性能六要素缺测量时长/采样窗口/统计方法，可靠性"故障持续时间"全集缺失） |
| 4 | 职责 UC 缺口 | **大部分 FIXED**（约 30 项点名缺口关闭 26 项；未关：CFG 管理读/导出鉴权、CFG 侧 G1/G2 角色建模、CLI 降级正向、CLI 业务 RPC 命令族、GW 隔离负向断言直名、ClaimTargets） |
| 5 | TC 追溯与 8 文件映射 | **FIXED**（v0_58 §9.3 补 8 文件 TC；本轮 nodeid 实证映射见 §4 与证据 13/15） |
| 6 | 9 个收集错误 | **FIXED**（裁定 9/9 测试过时、0 生产缺陷；测试侧修复后 2059/0 错误；细节 §5） |
| 7 | Mermaid init 16 处 | **FIXED**（13 文档全合规） |
| 8 | 图表编号/围栏/目录 | **FIXED 除 1 处**（表 1-2 重号、DG 图 14-x、Storage 表 14-x、部署围栏/目录、CLI/Core/Contracts 目录均修；**Sink 图 14-5 缺号**） |
| 9 | 交叉引用 | **PARTIAL**（总体 9.1 已修；GW:441"见本文件工业协议相关章节"仍悬空；CFG:617 指代含糊） |
| 10 | G1/G2 措辞/角色建模 | **PARTIAL**（GW:405/:411、部署图 4-2 五环节、Collector 指名 G2 均修；**Configuration schema 角色字段零建模**，仅 GW:405 一处披露） |
| 11 | 表题/标点/清单闭合 | **PARTIAL**（正式 UC/TC 表题齐、CFG:401 标点已修；非正式表仍普遍无表题；Contracts:873 清单五项跨文档归属未落注） |

## 3. DESIGN_SPEC_VALID（FAIL）

### 3.1 通过面

- testing.md 与总体 v1_39 第 9 章**已一致**：唯一规范源指向、模块/场景目录清单、二维 marker（unit/module/cross_module/e2e × functional/performance/reliability）、旧 marker 迁移前保留、MEASURED 语义、禁止无实测阈值——逐条比对无矛盾（仅 3 处措辞级偏差：§3 旧词"Integration"、web/ 条件、专项分析状态词表浓缩）。
- 跨模块/E2E 分母与三出口同源验收**未降级**（§8 详述）；13 文档 Mermaid/表 1-2/围栏等模板违规清零（除 §3.2 两项）。
- 模块 UC 表九要素**结构**齐备：全部 UC 有执行事件/拒绝分支/环境前置/范围与目标列，marker 取值合法（三组独立审查一致确认）。

### 3.2 未满足条件（FAIL 依据，按严重度）

1. **P1｜阈值措辞残留复发**：`industrial_gateway_软件设计_v1_62.md:344`"性能与可靠性须先冻结负载、时长、时限、资源阈值"——总体 9.4/9.7 明文"首测前不要求人为指定阈值"，整改轮 harmonize 系列提交漏掉该文件（实证核对原文）。
2. **P1｜UC 专项要素系统性缺口**：性能六要素中"测量时长/采样窗口/统计方法"在 COL-UC-011、SNK-UC-006、STO-UC-007/011、DG-UC-010 全缺或仅部分（正确写法存在于跨模块 E2E-TC-004 行，未回填模块表）；可靠性五要素中"故障持续时间"在**全部**可靠性 UC 缺失（CMD-005/006/007/009、GW-006/010、CFG-005、SNK-005/007/008/009、STO-006/010、DG-005/006/009、DEP-005/007、CORE-004、CLI-008、COL-006/008、CTR-008）。
3. **P1｜设计语义矛盾（R2 新发现）**：CMD-TC-003 设计要求"同 request_id 幂等返回已有结果"（Commander :406），但 `test_event_repository.py::test_each_submission_creates_fresh_request_per_rr02` 与 `test_queued_executor.py::test_repeated_submission_executes_twice_per_rr02` 钉死 RR02 相反语义（每次提交=新请求并再次执行），而 Gateway 侧 `test_simulation_controller.py` 实现同 ID 幂等+异内容冲突——三处契约不一致，须 ChatGPT 裁定后改设计或改测试。
4. **P2｜CLI-TC-004 谓词与实现面不符**：设计含 `diagnose` 观测，CLI 现命令面无该子命令（映射组实证）；GW-TC-012"并发订阅"谓词与现 gRPC 面不匹配；DEP-TC-006"deploy 作构建上下文/ deploy/src 重复源码拒绝"**生产守卫与测试双缺**（设计 9.10/12.1 的检查要求无对应实现）。
5. **P2｜文档残留**：Sink_Service_软件设计_v1_90.md 图 14-5 缺号；industrial_gateway:441 悬空交叉引用；CFG:617 指代含糊；Configuration schema（serv_gateway/task_gateway）G1/G2 角色零建模；非正式表普遍无表题；CFG-UC-008 标 `cross_module` 却用 CFG- 前缀（与 9.4 XMOD 字面张力，全库唯一一例）；CFG-UC-005 标 `reliability` 与 9.3 configuration_service 二级域封闭清单张力。
6. **P2｜要素合并**："可观察行为+验收谓词"合并单列（九要素要求分列）；UC 表 nodeid 列占位"待真实收集核实"未用 9.12 规定词 `MISSING`。

## 4. USECASE_TRACEABILITY（PASS）

### 4.1 ID 与编号唯一性（PASS）

251 个唯一 ID（116 UC + 135 TC 含范围展开）；定义行零重复（重复出现均为 UC→TC 映射行，合法）；`<MODULE>-UC/TC` 格式全合规；XMOD/E2E 前缀按 9.4 使用（唯一张力：CFG-UC-008 见 §3.2-5）。E2E-01..10/CTRL-01..10 冻结场景 ID 在 v0_58 §7.1/7.2 逐行保持（与 v0_57 逐字一致）。

### 4.2 TC→nodeid 精确映射（明细见证据 13/15）

| 域 | TC | IMPLEMENTED | PARTIAL | MISSING |
|---|---|---|---|---|
| CMD/CFG/GW | 29 | 15 | 13 | 1 |
| CLI/COL/CORE/CTR | 40 | 7 | 24 | 9 |
| DG/SNK/STO/DEP | 38 | 4 | 28 | 6 |
| E2E（范围展开 36） | 36 | 36 | 0 | 0 |
| XMOD | 4 | 0 | 3 | 4（整链） |
| **合计** | **147** | **62** | **68** | **20** |

- 映射 nodeid 全部逐字来自冻结清单（3 组各自机械比对代表项 + 抽查实证），**零虚构**；一测多 TC 已注明且未重复计数。
- **MISSING 20 项**（无任何测试实现，按 9.12 明记）：CLI-TC-001/003/004/008；COL-TC-011；CORE-TC-007；CFG-TC-003；CTR-TC-003/004/009；DG-TC-008/009；SNK-TC-002/003；STO-TC-009；DEP-TC-007；XMOD-TC-001..004（独立整链）。其中 CLI-TC-001/003、CFG/CTR-TC-004、STO-TC-009、DEP-TC-007 在范围外（tests/current_*、e2e 域）有近似实现，不能重复计数顶替，已在证据中标注"范围外疑似"。
- **BROKEN 台账**（存在、可收集、执行红）≈258 节点：WideSchema 漂移 130（STO）、test_sample_batch 45（身份哈希契约漂移，含 4 假绿）、test_physical_models 夹具 83（deploy/config_roots/sim-a 已删）、SemanticBinding 迁移债 2 文件。均属 main 基线既有陈旧测试债，列入移交（§9）。
- E2E 域实现最完整：20 项冻结场景各有独立参数化 nodeid（`[E2E-01]`..`[CTRL-10]`），另有 test_d10_matrix_contract.py 守卫断言。

## 5. PYTEST_COLLECTION（PASS）

### 5.1 收集结果

| 项 | R1 基线 | R2 |
|---|---|---|
| 可收集 nodeid | 1948 | **2059**（0 错误） |
| 收集错误文件 | 9（~93 静态实例） | **0** |
| 含收集 nodeid 文件 | 195 | 204 |

### 5.2 9 个收集错误裁定与修复（全部裁定**测试过时**，无生产缺陷）

退役事实（git 实证 6b04ce24c/c8419d17d 统一配置收敛）：`SharedConfigPaths/SharedDocumentLoader/build_shared_snapshot`、`RuntimeSettings`、`load_storage_config` 与根 `configs/` YAML 发行树按设计退役；现行契约=`core.domain` 直构、`WatchdogUseCase` 时序参数、`StorageConfig.model_validate`（config_adapter 同源）。**禁止恢复旧 API**，全部按现行契约改写：

| 文件 | 裁定 | 修复 |
|---|---|---|
| collector/component/test_acquisition_runtime.py | 过时 | 夹具改 core.domain 直构 Device/PointTable；worker/errors/failures 键随生产改为 (device_id, task_id) 元组（4 处断言） |
| core/application/test_watchdog_settings.py | 过时 | 重写为 WatchdogUseCase 构造/configure 时序契约（覆盖 3 参数）；旧默认值契约随类退役记录在案；NaN/Inf 拒绝断言以带解除条件 xfail 保留 |
| data_generator/integration/test_history_reader.py | 过时 | 退役 demo.csv 内容逐值内嵌（record_id 0001..0003、5.5/6.0/7.5 全部断言保留） |
| storage_service×6（unit 3+integration 3） | 过时 | 新增 tests/storage_service/config_factory.py 按现行模型构造 base（参数逐值继承退役 service_storage-main_v2.0.0.yaml，batch_wait_ms 因模型收紧取现行上限 5000）；WideSchema.build 迁移现行签名（point_table_id=pt_<64hex> 语义哈希） |

执行结果：80 passed + 6 xfailed（watchdog 非有限值，见下）+ test_kafka_real 真实 Kafka 栈 1 passed；ruff/format 全绿。
**剩余**：test_backend_multitable_real.py、test_missing_wide_table_real.py 收集正常，但存在更深 `register_semantic_pins→SemanticBinding(pb.RuntimeDevice/PointTable)` 契约迁移债（涉及内容哈希身份构造），超"小范围修复"边界，列入移交。

### 5.3 报告 ChatGPT 的生产侧问题

1. **WatchdogUseCase 时序校验回归（P2）**：旧 RuntimeSettings 拒绝 NaN/Inf，现行构造/configure 仅 `<= 0` 检查，非有限值可通过（NaN 比较静默失效）。建议恢复 `math.isfinite` 校验；解除后 xfail 用例自动转绿。
2. （非本轮引入，附带观察）WideSchema/SampleBatch 的 `pt_/dev_[0-9a-f]{64}` 内容哈希身份契约使约 258 个既有节点失效——契约本身与统一身份设计一致，陈旧侧在测试与夹具，但迁移量大（§9）。

## 6. TEST_MIGRATION_READY（PASS）

- **334 个 tests/ 受管文件零丢失**（`git ls-files tests/` = 334，与 v1_39 9.9 声称一致）；本复测 9 文件修改 + 1 文件新增（config_factory.py，测试侧夹具工厂），0 删除；`scripts/ads_symbol_export/tests/` 6 文件在案。
- R1 文件级迁移映射（02_file_migration_map.txt）经复核**仍全覆盖**（tests/ 目录结构未变）；nodeid 冻结清单已按 9.9/9.12 重新生成归档（11_nodeids_r2.txt，2059 行 + 12_file_counts_r2.txt）。
- **断言不减**：9 文件全部测试函数与参数化保留；watchdog 旧"默认值 5.0/1.0"断言是唯一退役项——其契约（RuntimeSettings 默认值）已随生产类按设计退役，现行契约无代码级默认值，改写为构造/校验契约并记录（其余断言语义全部保留或扩展：时序参数 2→3、拒绝集含 connect_timeout）。
- 迁移门禁（9.8）可行性不变；实施轮仍须逐文件归属与逐 nodeid 对比（9.9 自注范围）。

## 7. CI_MIGRATION_READY（PASS）

R1 前置条件——testing.md 与设计分类同步——**已解除**（17a26b0bc）。9.6/9.9 迁移策略维持完整（pyproject/ci_gate/ci_scope/全部 Actions/fixtures/support/conftest/执行器）。残余实施项：tests/conftest.py 自动打标从旧层级迁到二维 scheme（9.9 隐含，建议下轮显式列入）；9 个文件修复后 ci 引用无需变更（路径未动）。

## 8. D10_ACCEPTANCE_UNCHANGED（PASS）

- `docs/audit/d10_independent_acceptance_20261202.md` 与 `docs/audit/d10_runs/` 相对 R1 报告提交零 diff；D10 **NOT PASS / READY_FOR_D11 不成立** 原样保持；`third_party/dc-ems` 零提交。
- v0_58 §7.6/§9.1 逐字保留：S-2（Storage 重 pin）、S-3（Gateway Sink 引用键冲突）、DCEMS license 硬阻塞、部署环境与质量故障 fixture 缺口、E2E-07/10 与 soak 未执行；20 项分母"不得以合并 TC 减少"；冻结阈值（99% 源覆盖、120 s/180 s 排空、7 s 注入/30 s 观察）标注"仅对原验收保持有效、不得擅自变更"。本轮设计复测与测试侧修复不解除任何 D10 生产验收阻塞。

## 9. 剩余工作与移交清单

**ChatGPT（设计/生产侧）**：① GW:344 阈值措辞改 MEASURED 口径；② CMD-TC-003 幂等语义三方矛盾裁定（设计 :406 vs RR02 两测 vs Gateway 幂等实现）；③ 性能六要素/可靠性"故障持续时间"回填全部模块 UC；④ CFG 管理读/导出鉴权 UC、Configuration schema G1/G2 角色建模；⑤ CLI diagnose 与 GW-TC-012 并发订阅的设计-实现差异裁定；⑥ DEP-TC-006 构建上下文/deploy/src 拒绝守卫补生产实现；⑦ WatchdogUseCase 非有限值校验恢复；⑧ Sink 图 14-5、GW:441、CFG:617、表题补遗、CFG-UC-008/005 归属裁定、nodeid 列改字面 MISSING。

**测试侧（后续实施轮）**：① 陈旧测试簇迁移——WideSchema 漂移 17 文件/~30 调用点、test_sample_batch 45、test_physical_models 夹具源 83、SemanticBinding 2 文件（合计 ≈258 节点，均需按 pt_/dev_ 内容哈希身份与 SemanticBinding 新契约重写夹具，非机械替换）；② MISSING 20 TC 的测试实现（其中 XMOD 整链 4 项须建 tests/cross_module/ 四目录）；③ tests/conftest.py 二维 marker 自动打标；④ 测试目录迁移实施（本任务范围外）。

## 10. 证据路径与最终结论

| 证据 | 路径 |
|---|---|
| R1 十一项逐项复测 | `docs/audit/test_arch_design_retest_runs/14_r1_issue_by_issue.md` |
| 重新冻结 nodeid（2059）与文件计数 | `11_nodeids_r2.txt`、`12_file_counts_r2.txt` |
| E2E/XMOD TC→nodeid 映射 | `13_e2e_xmod_tc_nodeid_map.md` |
| 模块 TC→nodeid 映射（三组合并，含 MISSING/BROKEN） | `15_module_tc_nodeid_map.md` |
| R1 基线证据（保留） | `01..05_*.txt`（收集错误历史、迁移映射、ID、Mermaid、deploy/src） |
| 测试侧修复 | 工作树 9 文件 + `tests/storage_service/config_factory.py`（随本次提交） |

**最终结论**：R1 十一项中 8 项 FIXED、3 项 PARTIAL；设计框架（二维分类、冻结目录、ID 制度、实测二分、三出口同源、D10 边界）稳固，testing.md 双权威问题已消解，9 个收集错误清零并建立 147 TC 的实证追溯矩阵。**DESIGN_SPEC_VALID 仍 FAIL**，阻断项收敛为：GW:344 阈值残留、UC 专项要素深度缺口、CMD-TC-003 幂等语义矛盾三项 P1 及少量 P2 文档/裁定项；按 §9 清单完成一轮小整改后可望收敛。USECASE_TRACEABILITY 由 FAIL 转 **PASS**（映射链完整、MISSING 如实标注）；PYTEST_COLLECTION/TEST_MIGRATION_READY/CI_MIGRATION_READY/D10_ACCEPTANCE_UNCHANGED 均 **PASS**。D10 生产验收阻塞不因本轮结论解除。

复测基线 HEAD：`06e78ab22d835d95e50a3f3a9182f21e72e79eb2`；提交后 HEAD 见 git log（本报告与证据、测试侧修复同批提交）。
