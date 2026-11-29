# wind-hub DCEMS 最终回归、合并范围收口及准入复测（2026-11-29）

> 独立验收 T03～T05 当前 SHA；小范围测试修复；形成合并裁决。
> **不创建 PR、不合并 main、不 rebase / force push。**

## 1. Git 基线

| 项目 | 值 |
|---|---|
| 分支 | `feat/dcems-gateway-smoke-20261126` |
| **目标 / 测试 SHA** | **`726946f95f17830303d2476136b7cba0486d8658`** |
| 本地 HEAD（测试时） | `726946f9…` = 远端 origin/feat（fetch 后一致） |
| origin/main | `141ac2b78b83d2fbf49da71147358e7393d165cd` |
| 本报告提交 | 见文末 §11（其后仅 docs/测试修复/证据） |

`git fetch` 后本地与远端任务分支 SHA 与目标一致；工作树仅含本轮测试侧修复与证据（见 §2）。

## 2. 静态检查与代码审查 — **PASS**

| 门禁 | 结果 |
|---|---|
| `ruff check src tests` | PASS |
| `ruff format --check src tests` | PASS |
| `mypy src` | PASS（483 files） |
| `lint-imports` | PASS（22 kept） |
| `bash -n run_t04_final_regression.sh` / `run_t04_unified.sh` | PASS |
| 范围/PFR/config 单元 pytest | **24 passed** |

### 本轮修改文件与调用关系

| 文件 | 修改 | 调用方 |
|---|---|---|
| `tests/third_party/dc_ems/audit_merge_scope.py` | ruff format；分类逻辑（ownership 分类、`independent_release_gates_required` 去重）保持 | `python -m …audit_merge_scope`、`test_audit_merge_scope.py` |
| `tests/third_party/dc_ems/run_t04_final_regression.sh` | ① 预检拒绝已有 `dcems-t04_database` 卷；② `--up` 后就绪门（10 表+业务行+≥500 帧+HTTPS）；③ live 与 F1F2F3 之间 `--down/--up` 重启（`DCEMS_WTG_ALLOW_REUSE=1` 仅限同根复用） | 本轮 T04 编排 |
| `tests/third_party/dc_ems/test_audit_merge_scope.py` | 新增 ownership 分类断言（既有，本轮 PASS） | 单元门禁 |

### 审查结论

- **启动/失败清理/状态退出**：`trap cleanup EXIT` 记录 `exit-status.txt`；`--down` 仅按 Compose 项目标签清理，不误伤其他环境。
- **skip 误报 PASS**：T04 final 对 live/F1F2F3 日志 grep `N skipped`，命中即 fail；T03/T05 编排同样拒绝 skip。
- **资源清理误伤**：仅删除带 `com.docker.compose.project` 精确标签的卷/容器；共享 NATS `14222` 保留。
- **合并范围分类遗漏**：`classify_paths` 覆盖 shared/unrelated/tests/docs/third_party；exit 2 = 待批准，非程序故障。
- **旧接口/冗余兼容**：未发现本轮新增的过时接口；T04 脚本修复均为测试编排层。

## 3. T04 当前 SHA 真实回归 — **PASS**

```text
export DCEMS_T04_ROOT=$PWD/run/dcems-t04 DCEMS_T04_LIVE=1 DCEMS_ALLOW_LOCAL_SMOKE=1
bash tests/third_party/dc_ems/run_t04_final_regression.sh --run
→ exit 0
```

| 项 | 结果 |
|---|---|
| 就绪门 | `READY tables=10 rows=10 frames≥500 http=200`（between 重启后再次就绪） |
| `test_t04_unified_live.py` | **13 passed**（十机九测点、FC03/FC04、450 kW、125 kvar、鉴权/越限、断连恢复） |
| F1/F2/F3 | **2 passed**（同栈 live 后残留状态会污染 F3；脚本已加中间重启；全新栈单独复跑亦 2 passed） |
| skip | 无（grep 拒绝） |
| 清理 | containers/volumes/ports 释放 |

证据：`dcems_final_regression_20261129_evidence/t04/final/`（含 `tested-sha.txt=726946f9…`）

**`T04_REGRESSION=PASS`**

## 4. T03 独立回归 — **PASS**

全新隔离根 `run/dcems-t03-final` + 专用 NATS `14223`（已建 `COMMAND_AUDIT`）+ 15 个互异 token；未复用旧根/旧日志。

| 套件 | 结果 |
|---|---|
| `test_wtg_dcems_server_live.py` | **6 passed**（有功/无功到 DG、断连可观测可恢复、错密码拒绝、缺 token、越限拒绝） |
| `test_wtg_control_chain_live.py` + `test_wtg_physical_response_live.py` | **4 passed**（FC16 SI 单位、物理反馈非 ACK、物理出力跟踪） |
| skip | 无 |
| 授权/Schema | GenLicense 172 字符；business schema READY；HTTPS 200 |

证据：`…/evidence/t03/final/`（`scope-status=T03_REGRESSION_CURRENT_SHA_PASS`）

**`T03_REGRESSION=PASS`**（独立执行，非 T04 推断）

## 5. T05 全量回归

| 门禁 | 结果 | 数据 |
|---|---|---|
| **T05_AGC** | **PASS** | target **900 kW**，plant **960.90 kW**（±150），10×FC16@41557，10 Commander |
| **T05_AVC** | **PASS** | target **200 kvar**，plant **200.0 kvar**，10×FC16；P-5 仍 OPEN |
| **T05_D 可靠性** | **PASS** | stale 隔离 + gateway 断连恢复 **2 passed** |
| **T05_D 物理故障** | **PASS** | 切出跳闸 + Generation 恢复 **1 passed** |
| **PFR_TARGET_POWER_E2E** | **PASS** | Proface 证明校验通过；模式传播；**plant 898.75 kW**（950±150）；10×CONFIRMED+DG+FC16；模式退出 |
| skip | 无 | 编排拒绝 skip |

T05-A `plant_live` 在 `mode∈{agc,avc}` 下按设计 skip（只读基线），不计入本轮 AGC/AVC 门禁。

证据：`…/evidence/t05/final/`（pytest 日志、`pfr-scope-status`）+ `…/evidence/t05/key/`（`factory-agc/avc/pfr.json`；运行时 `state/` 大文件不入库）

## 6. 频率→目标功能边界

### A. 外部目标功率调频

- 路径：工业协议 kW → `FactoryPoints.emsFreDst` → `FreActPowerFun` → 十机物理响应。
- 证据：`run/t05-pfr-proof/industrial-target-proof.json`（531.25/623.5 真实跃迁，PFR disabled）+ 本轮 E2E plant **898.75 kW**。
- **`PFR_TARGET_POWER_E2E = PASS`**

### B. 电网频率闭环（Hz→kW）

源码/JAR 证据（只读，见 `evidence/frequency/`）：

1. 发布 JAR 全部 class 中 `grid_frequency` / `gridFrequency` **0 命中**。
2. `FreActPowerFun.class` 字符串仅含 `emsFreDst`、`emsDeltapValue`、`emsGridDispatchAct`、`bFreCtrlEnableFlag`、`emsIsFreMod` 与斜率/限幅参数 — **无 Hz 输入**。
3. `docs/design/DCEMS_跨系统测试设计_v1_6.md` §F：`emsFreDst` 为 kW 目标，**不能与 `grid_frequency` 等同**；未发现 `FreActPowerFun` 直接消费电网频率。
4. `tests/third_party/dc_ems/README.txt`：`emsFreDst = 一次调频目标功率（kW），不是 Hz 频率`。

| 裁决项 | 结论 |
|---|---|
| `PFR_TARGET_POWER_E2E` | **PASS** |
| `FREQUENCY_TO_TARGET` | **NOT_VERIFIED**（无 Hz→死区/下垂→kW 生产实现，无 E2E） |
| `FREQUENCY_CONTROL_OWNERSHIP` | **VERIFIED**：原厂 DCEMS 契约 = 接收外部调频功率目标（`emsFreDst`/`emsDeltapValue`）；Hz→kW 属**上游调频控制器**独立责任 |

不得以人工写入 kW 目标声称 B 已通过。

## 7. main 合并范围审查

```text
git fetch origin main
python -m tests.third_party.dc_ems.audit_merge_scope \
  --main origin/main --branch HEAD --output run/dcems-final-merge-scope.json
→ exit 2  BLOCKED_SCOPE_APPROVAL: 87 out-of-scope files
git merge-tree origin/main HEAD → exit 0  tree 66e164ef88012bc5f1e9f6c489176b7151ee296d
```

### 非 DCEMS 分类（87）

| 类别 | 数量 | DCEMS 运行必要？ | 独立验收报告 | 覆盖当前 SHA？ | 其他专题 | 可单独提取 DCEMS？ |
|---|---|---|---|---|---|---|
| **unrelated_production**（Sink/Storage/Kafka 模板） | 12（high_risk 全部） | 否（T03–T05 用 wind-hub Sink/Collector 进程，非这些历史 diff 的发布门禁） | Sink：`sink_fu01_fu02_capacity_retest_20261128.md`；Storage/Kafka：**无同级终验** | 否（历史 diff ≠ 本 SHA 测试） | **需要** sink/storage/kafka 独立发布批准 | 是（路径清晰） |
| **shared_production**（Core/CLI/Configuration/DG/IndustrialGateway） | 10 | **部分是**（T03–T05 依赖这些包的当前行为） | 部分（Modbus/CLI 有 DCEMS 专题；无通用 Core 终验） | **本轮 live 间接覆盖当前树** | 建议确认共享层 | 否（与 DCEMS 交织，提取风险高） |
| **other_tests** | 22 | 否 | 各自专题 | 否 | 可选 | 是 |
| **other_docs**（审计报告/证据） | 42 | 否 | n/a | n/a | 否 | 是 |
| **third_party**（`gen-license.sh`） | 1 | 发布工具链 | T03 授权已验 | 本轮已用 | 否 | 需单独确认 |

独立发布门禁要求：`['kafka_config', 'sink', 'storage']`。

### 两方案风险对比（均不执行）

| | **方案一：整分支 Squash 入 main** | **方案二：仅提取 DCEMS 已验收变更** |
|---|---|---|
| 内容 | 分支相对 main 全部 620 文件（DCEMS + 87 非 DCEMS） | 仅 `tests/third_party/dc_ems/**`、`docs/audit/dcems_*`、`docs/design/DCEMS_*` |
| 优点 | 一次收口、历史连续、与 merge-tree 无冲突一致 | 范围可控；不把未终验的 Sink/Storage/Kafka 带入 main |
| 风险 | **87 非 DCEMS 中 12 high_risk 无本 SHA 终验**；Storage/Kafka 无同级报告；回归面大 | 提取冲突/遗漏；shared_production 与 DCEMS 交织可能漏依赖；需重跑门禁确认 |
| 前置 | ChatGPT 逐项批准 87 文件（或分批） | 生成精确 path list + 针对提取树重跑静态/关键 live |
| 建议 | **不推荐**直至 87 项批准 | **推荐为可控路径**，但须由 ChatGPT 裁定 path 清单 |

**`MAIN_MERGE_CONFLICT = PASS`**（无文本冲突）  
**`MAIN_CHANGE_SCOPE = BLOCKED`**（87 非 DCEMS 待批准；exit 2 属预期，非测试故障）

## 8. 最终验收裁决

| 门禁 | 裁决 |
|---|---|
| STATIC_GATES | **PASS** |
| T03_REGRESSION | **PASS** |
| T04_REGRESSION | **PASS** |
| T05_AGC | **PASS**（960.90 / 900 kW） |
| T05_AVC | **PASS**（200.0 kvar） |
| PFR_TARGET_POWER_E2E | **PASS**（898.75 kW） |
| FREQUENCY_TO_TARGET | **NOT_VERIFIED** |
| FREQUENCY_CONTROL_OWNERSHIP | **VERIFIED**（外部 kW 目标；Hz→kW = 上游控制器） |
| T05_D_RECOVERY | **PASS** |
| RESOURCE_CLEANUP | **PASS** |
| VENDOR_IMMUTABILITY | **PASS** |
| MAIN_MERGE_CONFLICT | **PASS** |
| MAIN_CHANGE_SCOPE | **BLOCKED** |
| **DCEMS_SCOPED_READY** | **YES** |
| **FULL_BRANCH_READY_TO_MERGE** | **NO** |

### P-5 / P-6

| ID | 状态 | 限制 |
|---|---|---|
| **P-5** | **OPEN（厂商）** | `EmsDispatcher.java:286` 将 `emsGridDispatchAct` 写入 `emsAvcFeedback`；AVC 反馈点语义待第三方修复；不改厂商源码 |
| **P-6** | **OPEN（厂商）** | 历史遗留，沿用；不影响本轮 AGC/AVC/PFR 数值门禁 |
| 频率→目标算法 | NOT_VERIFIED | 见 §6；非本轮 DCEMS 阻断项（契约归上游） |

## 9. 交付

| 项 | 位置 |
|---|---|
| 本报告 | `docs/audit/dcems_final_regression_20261129.md` |
| 脱敏证据 | `docs/audit/dcems_final_regression_20261129_evidence/`（static/t03/t04/t05/merge/frequency/regression） |
| 测试 SHA | `726946f95f17830303d2476136b7cba0486d8658` |
| 本地/远端 | 测试时一致；本报告提交后本地 ahead（见 §11） |

## 10. 修复清单（测试侧，已随本报告提交）

1. `audit_merge_scope.py` — format；ownership 分类与门禁去重（不隐式批准）。
2. `run_t04_final_regression.sh` — 卷预检、业务就绪门、live/F1F2F3 间栈重启（ALLOW_REUSE 限同根）。
3. 编排包装脚本（`run/dcems-final-t03|t04|t05*.sh`）— 仅本机运行用，不入库亦可；关键逻辑已沉入仓库脚本。

**未修改** `third_party/dc-ems` 源码/JAR/镜像；未降低断言；未删测试；无 unjustified skip/xfail。

## 11. 提交与 push

- 尝试 `git push origin feat/dcems-gateway-smoke-20261126`：**预期失败（本机无 GitHub 凭据）**
- **本地 HEAD**：`git rev-parse feat/dcems-gateway-smoke-20261126`（测试起点 `726946f9` + 本报告 commit）
- **远端 origin/feat**：`726946f95f17830303d2476136b7cba0486d8658`
- 请在有凭据终端手动 push。**不执行 main 合并。**

## 12. 给 ChatGPT 的最终返回

1. **测试 SHA**：`726946f95f17830303d2476136b7cba0486d8658`
2. **最终 HEAD**：以 `git rev-parse` 为准（= 测试 SHA + 本报告 commit）
3. **PASS**：STATIC、T03、T04、T05_AGC、T05_AVC、PFR_TARGET_POWER_E2E、T05_D、RESOURCE_CLEANUP、VENDOR_IMMUTABILITY、MAIN_MERGE_CONFLICT、FREQUENCY_CONTROL_OWNERSHIP
4. **BLOCKED / NOT_VERIFIED**：MAIN_CHANGE_SCOPE（87 文件）、FREQUENCY_TO_TARGET
5. **未关闭缺陷**：P-5、P-6（厂商）
6. **合并范围清单**：`evidence/merge/merge-scope.json`（87 非 DCEMS；gates=sink/storage/kafka_config）
7. **裁决**：`DCEMS_SCOPED_READY=YES`；`FULL_BRANCH_READY_TO_MERGE=NO`
8. **方案建议**：优先「仅提取 DCEMS 路径」（方案二），整分支合入需先批准 87 项（方案一）
