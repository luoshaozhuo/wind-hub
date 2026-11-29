# wind-hub DCEMS 最终集中验收与合并准入审查报告（2026-11-29）

> 范围：T05-C/D + 既有 T03～T05-B 最终独立回归；不合并 main。
> 角色：Claude 独立审查/测试/小范围修复；最终合并裁决交 ChatGPT。

## 1. Git 基线

| 项目 | 值 |
|---|---|
| 分支 | `feat/dcems-gateway-smoke-20261126` |
| 参考起始 HEAD | `92ed5af90e613bb0912f131ebfd27c33930c9134` |
| **测试执行 HEAD** | **`7cd9ce285ce45a397b44e38f398dd99939e1de1a`** |
| 报告提交 | `e2a3ca96` 起仅 docs/证据（见 §12）；**最终 HEAD 以 push 前 `git rev-parse HEAD` 为准** |
| 远端分支（fetch 后，push 前） | `92ed5af9`；本地 ahead 若干 docs/style commit（见 §12） |
| main HEAD | `141ac2b78b83d2fbf49da71147358e7393d165cd` |
| 相对 main | behind **1** / ahead **348** |
| main 独有 | `141ac2b7` ADS Symbol Export |

## 2. 代码审查

### 2.1 新增四文件

| 文件 | 结论 |
|---|---|
| `t05_pfr_preflight.py` | **通过**。区分 mode 绑定 / 真实 `emsFreDst` 工业生产者；伪造同名 `edgeaddrset` 不得闭合（单测覆盖）；退出码 2=BLOCKED。 |
| `test_t05_pfr_preflight.py` | **通过**。含假阳性防护：缺 type2、伪造 Factory 地址、契约文件只读。 |
| `test_t05_reliability_live.py` | **通过**。Delivery STOP→STALE→站控停发→恢复；Gateway 断连→其余九机 GOOD/CURRENT、DCEMS com f→t；均有 `finally` 恢复。 |
| `test_t05_physical_fault_live.py` | **通过**。WTG03 超风速注入→Gateway/DCEMS 故障→Generation 重建恢复；`finally` 重建十机；其余九机隔离断言。 |

### 2.2 审查清单（任务 §二）

| # | 项 | 结果 |
|---|---|---|
| 1 | PFR 缺真实输入正确阻断 | **是**——预检 BLOCKED，exit 2 |
| 2 | 单机故障注入后始终恢复 | **是**——物理测试 `finally` 重建 Generation |
| 3 | 测量过期后不发布新站控 | **是**——`t05-station-ready.json` 时间戳冻结 + 站控点 STALE |
| 4 | Gateway 断连不影响其余九机 | **是**——`_check_other_nine` 断言 |
| 5 | 物理跳闸后 Generation 重建恢复十机 | **是**——十机 fault 清除 |
| 6 | 进程/连接/租约/测试数据泄漏 | **本轮结束已核查**：无 t05 容器、无 probe/station 进程、端口释放 |
| 7 | P-5/P-6 仍按第三方缺陷保留 | **是**——P-5 `EmsDispatcher.java:286` 仍在；未修改 |
| 8 | 假阳性控制成功断言 | **无**——AGC/AVC 强制 10×Commander+DG+FC16+物理对账 |

### 2.3 T05-B Fixture F1～F8 复核

均仍在 `prepare_t05_dcems_seed.py` / `prepare_t05_unified.py`：

| ID | 状态 |
|---|---|
| F1 workMode coe=32 | 保留 |
| F2/F6 有功/无功比例死区 | 保留 |
| F3 isSample=false | 保留 |
| F4 minBlade plus=-0.5 | 保留 |
| F5 降风速防 WTG10 超速 | 保留 |
| F7 iCtrlReaLogicPoint=1 | 保留 |
| F8 cacheFile.json SetStatus=0 | 保留（AGC/AVC prepare 均写出） |

本轮小修复：`test_t05_reliability_live.py` 未用 `Path` 导入 + 三文件 ruff format（commit `7cd9ce28`）。

## 3. 静态及单元测试

| 门禁 | 结果 | 证据 |
|---|---|---|
| `ruff check src tests` | **PASS** | `static/ruff-check.txt` |
| `ruff format --check src tests` | **PASS**（1141 files） | `static/ruff-format.txt` |
| `mypy src` | **PASS**（483 files） | `static/mypy-src.txt` |
| `lint-imports` | **PASS**（22 kept） | `static/import-linter.txt` |
| `bash -n run_t05_unified.sh` | **PASS** | `static/bash-n.txt` |
| T05 单元/配置五件套 | **23 passed, 2 skipped** | `config/pytest-unit.txt` |

## 4. PFR 输入契约核验

### 4.1 原始 DCEMS 点（`third_party/dc-ems/app/server/data.json`）

| 变量 | 存在位置 | 协议生产者 | 结论 |
|---|---|---|---|
| `emsFreDst` | **emsPoint 内部**（调频目标 kW） | **无** edgeaddrset、无 device 映射 | **无真实输入** |
| `emsDeltapValue` | emsPoint 内部 | **无** | 可选外部源未证实 |
| `emsIsFreMod` | emsPoint，由 type2 `isFreMode` 写入 | 仅 **模式位**，非目标功率 | 模式≠闭环输入 |
| `bFreCtrlEnableFlag` | ems_config（原始 val=true） | 内部使能 | 非工业输入 |
| 原始 type2 设备 / isFreMode 地址 | **0** | — | T05 辅助设备为后续 fixture 添加 |

证据：`pfr/oem-pfr-points.txt`

### 4.2 隔离种子预检

```text
python -m tests.third_party.dc_ems.t05_pfr_preflight \
  --seed run/t05-pfr-preflight/server/data.json \
  --output run/t05-pfr-preflight/state/pfr-pfr-preflight.json
→ status=BLOCKED, exit=2
```

- `mode_config_binding=BOUND`（T05 type2+addrSet3）
- `target_industrial_path=UNPROVEN_FACTORY_INPUT`
- `emsFreDst_declared_internal=true`
- **未**增加伪造 edgeaddrset、**未**改第三方包

证据：`pfr/pfr-pfr-preflight.json` → `pfr/pfr-preflight.json`

**`T05_C_PFR_INPUT = BLOCKED`；`T05_C_PFR_E2E = BLOCKED`（不得记 PASS）。**

## 5. AGC / AVC 全量复测（本轮 SHA）

| 阶段 | 结果 | 关键数据 |
|---|---|---|
| AGC prepare/check/up | PASS | 根 `run/t05-agc/dcems-t05`，项目 `dcems-t05-agc` |
| AGC live `-k agc` | **PASS**（128s） | 总有功 **874.59 kW** ∈900±150；10 cmd；FC16@41557；max diff 34.4 kW |
| AVC prepare/up + `-k avc` | **PASS**（21s） | 总无功 **200.0 kvar**；10 cmd；FC16@41555；max diff 0.0；P5=NOT_VERIFIED_VENDOR_OPEN |

证据：`agc/`、`avc/`（pytest、factory-*.json、modbus-summary.json）

## 6. 异常与恢复专项（AGC 环境关闭前）

| 测试 | 结果 | 要点 |
|---|---|---|
| `test_t05_reliability_live.py` | **2 passed**（45s） | WTG02 Delivery STOP→STALE/BAD；其余九机 GOOD/CURRENT；站控停发+站控点 STALE；恢复后站控更新；WTG02 Gateway 断连→15122 拒绝、com=f→恢复 com=t |
| `test_t05_physical_fault_live.py` | **1 passed**（30s） | WTG03 wind_mean=26→Gateway fault→DCEMS fault；九机隔离；Generation 重建后十机清除故障 |

证据：`reliability/`、`physical/`

## 7. 跨阶段回归

| 门禁 | 本轮状态 | 说明 |
|---|---|---|
| T03_REGRESSION | **NOT_RUN** | 无 T03 隔离根；历史报告 `dcems_t03_immutable_release_retest_20261127.md` 仅作参考 |
| T04_REGRESSION | **NOT_RUN** | 无 T04 根；`test_t04_unified_config` 7 skipped；历史 T04 e2e/f1f2f3 报告参考 |
| T05_A_REGRESSION | **PASS** | capability/config 单测本轮执行 |
| T05_B_AGC | **PASS** | 本轮 live |
| T05_B_AVC | **PASS** | 本轮 live |
| T05_C_PFR_* | **BLOCKED** | §4 |
| T05_D_* | **PASS** | §6 |
| 外部信号/config smoke | **PASS**（8 passed） | `regression/pytest-external-signals.txt` |
| 历史 PASS 冒充本轮？ | **否** | T03/T04 明确 NOT_RUN |

## 8. main 合并兼容性

| 检查 | 结果 |
|---|---|
| main 最新 HEAD | `141ac2b7`（ADS Symbol Export） |
| 开发分支待合并范围 | **348 commits / 556 files**（相对 merge-base） |
| 是否含非本轮 DCEMS 改动 | **是**——见下 |
| ADS 文件冲突 | **无**（分支 diff 不含 ADS 导出器源文件；main 独有 1 commit） |
| `git merge-tree origin/main HEAD` | **exit 0**，树 `1c23a538…`，**无冲突标记** |
| 配置/接口/测试同步 | DCEMS 测试与 fixture 自洽；非 DCEMS src 变更需 ChatGPT 确认 |

**非 DCEMS / 需纳入合并风险的历史改动（不删除、不覆盖）：**

- `configs/templates/sinks/sink_kafka_history_v1.0.0/1.1.0.yaml`（Kafka 模板）
- `src/storage_service/.../kafka_consumer.py`、`tdengine_*.py`
- `src/sink_service/...`（output_pool、realtime/reliable runtime 等）
- 其余 `src/cli`、`industrial_gateway`、`data_generator/turbine.py`、`core/modbus` 等（多为本分支历史演进）

完整列表：`merge/merge-compat.txt`

**`MAIN_INTEGRATION_COMPATIBILITY = PASS（无文本冲突）**——但范围含非 DCEMS 变更，最终是否并入由 ChatGPT 确认。

## 9. 最终裁决

| 门禁 | 状态 |
|---|---|
| STATIC_GATES | **PASS** |
| T03_REGRESSION | **NOT_RUN** |
| T04_REGRESSION | **NOT_RUN** |
| T05_A_REGRESSION | **PASS** |
| T05_B_AGC | **PASS** |
| T05_B_AVC | **PASS** |
| T05_C_PFR_INPUT | **BLOCKED** |
| T05_C_PFR_E2E | **BLOCKED** |
| T05_D_STALE_RECOVERY | **PASS** |
| T05_D_GATEWAY_RECOVERY | **PASS** |
| T05_D_PHYSICAL_FAULT | **PASS** |
| RESOURCE_CLEANUP | **PASS** |
| VENDOR_IMMUTABILITY | **PASS** |
| MAIN_INTEGRATION_COMPATIBILITY | **PASS**（无冲突；范围含非 DCEMS 变更） |
| **FULL_SCOPE_READY_TO_MERGE** | **NO** |
| AGC_AVC_SUBSET_READY | **YES** |

裁决原则落实：

- PFR 准入 BLOCKED **未**计为 E2E PASS；
- 完整 DCEMS PFR 范围 **未**完成 → 全范围不得合并获批；
- AGC/AVC/D/静态子集可单独报告就绪；
- P-5（`EmsDispatcher.java:286` 写 `emsGridDispatchAct`→`emsAvcFeedback`）及 P-6 保留第三方风险，未修；
- 全部 **live/静态结果绑定 `7cd9ce28`**；其后 commit 仅文档/格式，无测试语义变更。

## 10. 第三方不可变

- `git status third_party/`：仅历史 `gen-license.sh` 相对 main 的既有差异（非本轮写入）；
- `/home/luo/dc-ems` 源码/JAR/镜像本轮未修改；
- 未引入 patched JAR（run 脚本仍拒绝 `DCEMS_WTG_PATCHED_JAR`）。

**`VENDOR_IMMUTABILITY = PASS`**

## 11. 缺陷台账

| ID | 状态 | 说明 |
|---|---|---|
| P-5 | **OPEN（厂商）** | AVC 反馈写错变量 |
| P-6 | **OPEN（厂商）** | 沿用既有第三方风险，本轮未修 |
| T05-C-1 | **BLOCKED（设计）** | `emsFreDst` 无工业协议生产者 |
| 静态格式 | **CLOSED** | 本轮 `7cd9ce28` |

## 12. 提交与 push

| Commit | 说明 |
|---|---|
| `7cd9ce28` | style: 新 T05 测试格式化（live 执行点） |

| （其后） | 本报告+证据 commit |
| （其前为 ChatGPT/Claude 既有 T05-C/D 提交） | push 前相对远端 ahead 2 |

本机无 GitHub 凭据：**请手动 `git push`**。**不执行 main 合并。**

## 13. 证据目录

`docs/audit/dcems_final_merge_readiness_20261129_evidence/`

```text
static/          ruff-check/format mypy import-linter bash-n
config/          pytest-unit.txt（23 passed）
pfr/             oem-pfr-points.txt, pfr-preflight.json
agc/             pytest-agc-live.txt, factory-agc.json, modbus-summary.json
avc/             pytest-avc-live.txt, factory-avc.json, modbus-summary.json
reliability/     pytest + single-delivery-stale.json + single-gateway-disconnect.json
physical/        pytest + physical-cutout-recovery.json
regression/      live-gate skip, t04 skip, external-signals
merge/           merge-compat.txt
```

## 14. 给 ChatGPT

1. 核对  与本报告数字。
2. **`FULL_SCOPE_READY_TO_MERGE=NO`** 主因：PFR 无真实输入（BLOCKED）；T03/T04 本轮 NOT_RUN。
3. 若接受 **AGC/AVC/T05-D 子集** 合并，需你确认 §8 非 DCEMS 变更清单。
4. PFR 若需推进：提供真实 `emsFreDst` 适配决策（授权改第三方 vs FACTORY 内部通道）。
5. push 后由你决定是否 merge main。
