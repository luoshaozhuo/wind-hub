# wind-hub 测试体系设计 R3 独立复测报告

日期：2026-12-03 ｜ 执行：Claude Code（独立复测，第三轮）
任务：按 R2 报告 §9 逐项复测剩余 P1/P2；生产代码定向复测（Watchdog、CLI G1/G2）；测试体系准入（collect 对比、陈旧节点与 MISSING TC 修复清单）。

## 0. 基线与方法

| 项 | 值 |
|---|---|
| 复测基线 SHA | `b298c2f2500ba5b5c82526cf22b92c65b3d0b277`（预期 HEAD 一致，fetch 后远端同 SHA，工作树干净） |
| 整改增量 | 37 提交（faffd8d3c..b298c2f25）：**生产修复 2 个**（faffd8d3c fix(core) watchdog 非有限值校验、3ae00ce41 fix(cli) G1/G2 身份与工业网络守卫）+ 13 份设计文档升版（总体 v1_40、跨模块 v0_59、部署 v1_7、模块各 +1）+ testing.md 指向 v1_40 |
| 本复测修改 | 测试侧小修：解除 watchdog xfail 并补严格非有限值用例、新增 4 个 CLI G1/G2 定向测试、Commander 幂等 docstring 收敛 + 2 个同身份用例、修复裸 `timeout` 专题 marker 与 pytest-timeout 冲突（3 处）；生产代码零改动；D10/vendor 零触碰 |
| 方法 | R2 §9 逐项内容级复测（双 agent 独立核查设计文档）＋生产修复实测＋collect 差分对比＋修复清单固化 |

## 1. 裁决总表

| 裁决项 | R3 | R2 | 一句话依据 |
|---|---|---|---|
| DESIGN_SPEC_VALID | **FAIL** | FAIL | 全部 P1 已关闭；仅剩 6 项 P2 级措辞/登记/裁定残留（nodeid 列未按 9.12 标 MISSING、CFG-UC-005 与 9.3 封闭清单张力、testing.md 缺 3 个分析状态词等，§3） |
| USECASE_TRACEABILITY | **PASS** | PASS | ID 唯一（117 UC/135 TC）；二十项分母 v0_58→v0_59 逐字节保持；CFG-UC-008 命名张力消除；R2 映射证据如实挂接；CMD-TC-003 补同身份映射（§4） |
| PYTEST_COLLECTION | **PASS** | PASS | 2077 ≥ 2059（+24/−6，无函数丢失、无断言删减）；收集 0 错误；新发现并修复裸 timeout marker 致 ~30 节点不可执行的缺陷（§5） |
| PRODUCTION_FIX_RETEST | **PASS** | （无此项） | Watchdog 非有限值拒绝实证（32 绿、xfail 已解除、无 XPASS/假绿）；CLI G1/G2 三类拒绝 + 合法回归实证（24 绿）（§6） |
| TEST_MIGRATION_READY | **PASS** | PASS | 受管测试文件零丢失；修复清单（≈258 陈旧节点 + 20 MISSING TC）已建立且禁则明确（§7） |
| CI_MIGRATION_READY | **PASS** | PASS | testing.md→v1_40 同步保持；残余为 3 词表补遗（§8） |

D10 原始 **NOT PASS** 裁决保持不变（§9）。

## 2. R2 §9 剩余问题逐项复测

| # | R2 §9 项 | R3 状态 | 实证 |
|---|---|---|---|
| 1 | Gateway 性能实测原则（GW:344 阈值残留） | **FIXED** | industrial_gateway v1_63:344 已改"性能目标按实际测量、业务需求和安全余量确定，不强制在首轮测量前指定 CPU/RSS/时延阈值"；13 份设计"阈值冻结后才可判 PASS"类措辞全库零残留（仅存"先冻结"命中均为热切换/迁移前置等无关语境） |
| 2 | 性能/可靠性 UC 测试要素 | **FIXED** | 5 个性能 UC（COL-011/DG-010/SNK-006/STO-007/011）六要素齐（含测量时长、稳态采样窗口、统计方法）；27 个可靠性 UC 五要素齐（含故障注入持续时间配置与起止/检测/恢复时刻记录）；"按用例适用"豁免未删要素但缺适用性判定规则（P2 R2-1） |
| 3 | Commander 幂等语义三方矛盾 | **FIXED**（设计裁定 + 测试侧收敛） | 设计 v1_68:406 裁定幂等身份=(caller_id, request_id, 规范化内容指纹)、新 request_id=独立请求；实现 event_repository `UNIQUE(caller_id,request_id)`+指纹冲突拒绝、queued_executor 同指纹返回已受理；Gateway 测试一致。R2 点名的两处 RR02 docstring 与"同身份重试无映射"由本轮测试侧修复（docstring 收敛 + 2 个新用例实证幂等返回/异内容冲突） |
| 4 | Configuration 管理读/导出鉴权 | **FIXED** | v1_36:333 管理接口清单含 GetSourceResource/ListResources/ExportDatabase 等全量鉴权；新增 CFG-UC-009/CFG-TC-009-01 覆盖管理读+导出拒绝（残留轻微歧义 R4-1） |
| 5 | G1/G2 身份与工业网络约束 | **FIXED** | 四方一致（跨模块 v0_59:218 冻结、GW v1_63:405、Config v1_36:1769"schema 不加冗余角色列"、部署 v1_7:862）；补偿控制=CLI 部署守卫（3ae00ce41）并由本轮 4 测实证 |
| 6 | CLI/Gateway 谓词与接口一致性 | **FIXED** | CLI-TC-004 已改"以现有 status/info 查询，深入 Diagnose 由 Common RPC 独立验证"（与命令面/`common.proto` Diagnose RPC 一致）；GW-TC-012 已改"批量读写及变量状态接口…协议订阅只由工业协议接口验收"（与 industrial_gateway.proto 10 RPC 面一致）；DEP-TC-006 负面测试设计已立（12.1：Dockerfile COPY 契约即守卫，负向跑 `docker build -f deploy/Dockerfile deploy` 必失败），实现待补 |
| 7 | Mermaid/图表编号/交叉引用/模板 | **FIXED** | 13 文档 32 个 mermaid 块 init 全合规、图/表编号连续（Sink 图 14-5 已补）、围栏配对、GW:441 与 CFG:617 引用已改可解析（10.2/14 章、15.17 节） |
| 8 | UC/TC/nodeid 追溯完整性 | **PARTIAL** | ID 唯一 PASS、二十项分母零缩减（v0_58→v0_59 仅版本行变更）、CFG-UC-008 FIXED、R2 映射证据如实挂接 v0_59 §9.4；**nodeid 列措辞未按 9.12 标 MISSING**（P2） |

## 3. DESIGN_SPEC_VALID（FAIL — 仅剩 P2 残留）

框架性 P1 全部关闭（§2）。未满足条件（均为措辞/登记/裁定级，一轮小整改可清）：

1. **nodeid 列措辞（P2）**：11 张 UC/TC 表 5 种占位家族（"待 pytest 收集核实/待真实收集与断言核验/待真实收集和断言核验/待运行收集核实/待真实 collect 核验"），仅 CFG-TC-009-01 用了字面 `MISSING`；总体 9.12 要求"无可收集实现的设计 TC 必须明确记为 MISSING，不能以候选文件名代替实现"。R2 映射已证实 20 个 MISSING（15_module_tc_nodeid_map.md），设计表未同步；跨模块 §7.5 E2E 行的候选文件名字面与 9.12 冲突。
2. **CFG-UC-005 归属张力（P2）**：标 `module`/`reliability`（v1_36:358）vs 9.3 configuration_service 二级域封闭清单（schema/resources/runtime_config/lifecycle/security，无 reliability）；且 9.3 通用句"单模块性能和可靠性可放对应模块 performance/reliability/"与逐目录封闭清单**自身矛盾**，未裁定。
3. **testing.md 分析状态词表（P2）**：§4 仅含 `MEASURED`，缺总体 9.7 的 `TARGET_PASS`/`TARGET_FAIL`/`INVALID_MEASUREMENT`。
4. **DEP-TC-006 闭环缺口（P2）**：负面测试零实现；12.1 COPY 清单漏 README.md（Dockerfile:12 实有）；"deploy/src 拒绝"语义窄化为镜像内容核验。
5. **杂项 P2（R2-1/R4-1/R5-1/区间 ID/CLI 措辞）**：可靠性豁免"按用例适用"无判定规则且 9.4 未同步授权；CFG-UC-009 对 GetDatabaseInfo/CheckDatabase（业务健康查询）并入管理鉴权清单但对照预期含糊；Config v1_36:1769 引用 DEP-UC-004 负向验证而部署 DEP-UC-004 实为等价性用例（引用错位）；E2E-TC 区间展开 ID（001-02..08 等）无独立九要素定义行；CLI-TC-005/007 措辞与命令面非字面对应。

## 4. USECASE_TRACEABILITY（PASS）

- **ID 唯一**：117 UC + 135 TC 引用，定义行零重复（区间记法除外，见 §3.5）。
- **分母**：E2E-01..10 + CTRL-01..10 二十项在 v0_59 §7.1/7.2/9.2 逐字节保持（c0b50be31 对 v0_58 仅改版本号一行）；§9.3 8 文件补充追溯保留；冻结阈值（99%/120 s/180 s/7 s/30 s）"仅对原验收有效"语义保持。
- **映射**：R2 的 147 TC 映射（62 IMPLEMENTED/68 PARTIAL/20 MISSING）经 v0_59 §9.4 如实挂接（明文"历史快照、非最新证明"）；本轮新增 2 个同身份幂等 nodeid 补齐 CMD-TC-003 正向映射缺口；CFG-TC-009-01 为整改新增 TC（nodeid 实现待补，已标 MISSING 语义）。
- **生产语义一致性**：CMD-TC-003 三方矛盾已按设计裁定收敛（§2-3），测试 docstring 不再钉死旧 RR02 语义。

## 5. PYTEST_COLLECTION（PASS）

| 项 | R2 | R3 |
|---|---|---|
| 可收集 nodeid | 2059 | **2077**（0 错误） |
| 差分 | — | +24 / −6，测试函数丢失 **0** |

- 新增 24：watchdog 非有限值 18（构造+configure × nan/inf/-inf × 3 字段）、CLI G1/G2 4、Commander 同身份幂等 2。
- 移除 6：R2 xfail 参数集（nan/inf ×3 字段）被严格等价用例取代——断言扩展而非删减（覆盖 configure 入口与 -inf）。
- **准入过程新发现并修复（测试侧小修）**：DG 专题 marker `timeout` 与 pytest-timeout 同名 marker 冲突——裸标记触发 INTERNALERROR，凡带此标者**无法执行**（commander 自动打标 8 测 + st_26/st_47 显式 2 文件，≈30 节点，含 R2 映射为 IMPLEMENTED 的 CMD-TC 节点）。已修为 `pytest.mark.timeout(None)`（保留 `-m timeout` 选择、不施加时限），commander 195 + st 36 全绿。长期建议：专题词表避开插件保留名（设计侧）。
- **陈旧失败节点 ≈258 与 MISSING 20 修复清单**已建立：`16_repair_plan_r3.md`（A1 WideSchema 身份哈希 130、A2 SampleBatch 45+4 假绿、A3 夹具源删除 85〔A3 扩展含 test_persistence_service_health 2 红，本轮 commander 全量回归新证实〕、A4 SemanticBinding 2 文件、B 20 MISSING TC 落点、C 生产侧遗留、D 实施顺序）。**全程禁则**：不 skip/xfail 掩盖、不删断言、不恢复退役生产 API。

## 6. PRODUCTION_FIX_RETEST（PASS）

### Watchdog（faffd8d3c）
- 实测：`tests/core/application/test_watchdog_settings.py` **32 passed、0 xfail、0 XPASS**——构造与 `configure()` 均拒绝 NaN/Inf/-Inf（3 字段全覆盖）、拒绝 0/-0.1、接受正值并浮点归一。R2 的 xfail 已按任务要求解除，无假绿。
- 静态：mypy `watchdog.py` **Success**（新代码干净）；ruff format **不达标**——`configure()` 新增行超长未折行（faffd8d3c 引入的唯一新漂移，1 行机械修复，移交 ChatGPT）。

### CLI（3ae00ce41）
- 新增守卫实测（`tests/deploy/test_current_cli_contract.py` 4 测）：G1/G2 重复 Service ID → 拒绝；角色跨网（gateway-g1 挂 device_field）→ 拒绝；缺角色工业地址 → 拒绝；合法双角色+各自工业 IP/监听绑定 → 通过。
- 回归：同文件既有 20 测全绿（`--all` 服务选择、plan/validate、endpoint 漂移、loopback 拒绝、单服务选择性部署等），`tests/deploy/` 29 节点全绿。
- 静态：mypy `cli/main.py` 2 错（ValueType 族）与 ruff I001 经对照 823c24eba 旧文件行 185/191/导入块证实为**既有基线 UNRELATED**，非本次新增。

## 7. TEST_MIGRATION_READY（PASS）

- 受管测试文件零丢失（tests/ 334 tracked + R2 的 config_factory.py；本轮全部为文件内修改/追加，无新增/删除文件）；断言不减（watchdog xfail→严格、docstring 收敛均为语义澄清）。
- 修复清单完整可执行（`16_repair_plan_r3.md`）：簇因、现行契约口径、禁则、实施顺序（建议先抽 tests/support 语义身份工具再迁 A1/A4）齐备。

## 8. CI_MIGRATION_READY（PASS）

- testing.md 已指向 v1_40 第 9 章；目录/marker/结果词与 9.2-9.5 一致；R2 三处措辞偏差已修 2（§3 旧词 Integration、web/ 条件）。
- 残余：分析状态词表补 `TARGET_PASS`/`TARGET_FAIL`/`INVALID_MEASUREMENT`（§3.3）；专题 marker 词表与 pytest-timeout 保留名的冲突已由测试侧绕行，长期需词表级裁定。

## 9. D10 边界（保持不变）

`docs/audit/d10_independent_acceptance_20261202.md`、`docs/audit/d10_runs/`、`third_party/dc-ems` 相对 R2 提交零 diff（git diff 实证）。D10 **NOT PASS / READY_FOR_D11 不成立**、20 项分母、S-2/S-3、DCEMS license、部署/夹具缺口、E2E-07/10 与 soak 未执行状态全部原样；本轮设计复测与测试侧修复不解除任何 D10 生产验收阻塞。

## 10. 证据路径与结论

| 证据 | 路径 |
|---|---|
| 生产修复复测（命令+结果+静态归属） | `docs/audit/test_arch_design_retest_runs/17_production_fix_retest_r3.txt` |
| collect 差分（+24/−6 明细） | `18_collect_admission_r3.txt`；冻结清单 `19_nodeids_r3.txt`（2077） |
| 陈旧节点/MISSING TC 修复清单 | `16_repair_plan_r3.md` |
| R2 映射（被 v0_59 §9.4 挂接） | `13_e2e_xmod_tc_nodeid_map.md`、`15_module_tc_nodeid_map.md`、`11_nodeids_r2.txt` |
| 执行命令 | 环境 `python3 scripts/dev.py env`；收集 `python -m pytest --collect-only -q`；复测 `python -m pytest tests/core/application/test_watchdog_settings.py tests/deploy/ tests/commander/ tests/src/system/st/ …`（详见 17/18） |

**最终结论**：R2 §9 的全部 P1（Gateway 阈值残留、性能/可靠性要素、Commander 幂等矛盾、CFG 鉴权、G1/G2 约束）与多数 P2 已实证关闭；两个生产修复经定向实测通过（Watchdog 32 绿、CLI 24 绿、xfail 无残留）。**DESIGN_SPEC_VALID 仍 FAIL**，但阻断项已降级为 6 项 P2 措辞/登记/裁定残留（§3），按清单一轮小整改即可收敛。USECASE_TRACEABILITY、PYTEST_COLLECTION（2077≥2059）、PRODUCTION_FIX_RETEST、TEST_MIGRATION_READY、CI_MIGRATION_READY 均 **PASS**。准入过程新发现并修复裸 timeout marker 缺陷（解锁 ≈30 节点），并固化 ≈258 陈旧节点 + 20 MISSING TC 的修复清单（禁 skip/删断言/恢复旧 API）。D10 原始 NOT PASS 裁决保持不变。

复测基线 HEAD：`b298c2f2500ba5b5c82526cf22b92c65b3d0b277`；提交后 HEAD 见 git log（本报告、证据与测试侧修复同批提交）。
