# wind-hub DCEMS T05-B 工厂 AGC/AVC 独立复测报告（2026-11-29）

> 报告模板：仓库与文件系统仍未检索到《报告模板.md》；沿用既有 DCEMS 复测结构。
> 范围：T05-B 十机 FACTORY AGC/AVC 自动控制闭环；不处理 Sink/Kafka/Storage 专题。
> 基线：分支 `feat/dcems-gateway-smoke-20261126`，起始 HEAD `d07d9397`（fetch 后本地=远端）。
> 角色：Claude 负责静态/单测/联测/证据/提交；ChatGPT 负责最终验收与生产决策。

## 1. 裁决总表

| 验收项 | 结果 | 证据 |
|---|---|---|
| `T05_CONFIG` | **PASS** | `config/pytest-t05-config-set.txt`（19 passed, 2 skipped） |
| `T05_TEN_PHYSICAL` | **PASS** | 同上 + AGC/AVC 十机物理模型配置断言 |
| `T05_STATION_FEEDBACK` | **PASS** | `--up` 产生 `t05-station-ready.json`；AGC/AVC 联测前置就绪 |
| `AGC_AUTO_DISPATCH` | **PASS** | 10× Commander `CONFIRMED_SUCCESS` + DG `APPLIED`；FC16@41557 十机 |
| `AGC_TEN_TURBINE_E2E` | **PASS** | 厂站总有功 **891.07 kW** ∈ 900±150；`agc/factory-agc.json` |
| `AVC_AUTO_DISPATCH` | **PASS** | 10× Commander + DG APPLIED；FC16@41555 十机 |
| `AVC_TEN_TURBINE_E2E` | **PASS** | 厂站总无功 **200.0 kvar** = 目标；`avc/factory-avc.json` |
| `AVC_FEEDBACK_P5` | **OPEN（厂商）** | 控制闭环独立成立；P-5 反馈点缺陷未修，见 §5 |
| `T05_REGRESSION` | **PASS** | 配置+能力+station+avc_feedback+factory(live skip)：19 passed, 4 skipped |
| `VENDOR_IMMUTABILITY` | **PASS** | `third_party/` 零 diff；`/home/luo/dc-ems` 无本轮写入 |
| `T05_B_ENTRY_TO_T05_C` | **READY（带限制）** | AGC/AVC 十机 E2E 已过；PFR/T05-C 可进入，限制见 §6 |

## 2. 静态与配置门禁

| 门禁 | 结果 |
|---|---|
| `ruff check src tests` | **All checks passed（exit 0）** |
| `ruff format --check src tests` | **1137 files formatted（exit 0）** |
| `mypy src` | **483 files, no issues** |
| `lint-imports` | **22 kept, 0 broken** |
| `bash -n` run_t05 / run_wtg_dcems_server | **ok** |
| T05 config/capability 集合 | **19 passed, 2 skipped** |

## 3. Fixture 修复（测试代码范围，未改第三方）

首轮 AGC/AVC 失败根因与修复（均落在 `tests/third_party/dc_ems/`）：

| # | 问题 | 修复 |
|---|---|---|
| F1 | 物理 `running_status`∈{0,1}，OEM `calRunState` 要求 `emsWorkMode==32` | T05 seed：`edgeaddrset.emsWorkMode.coe=32`（1→32, 0→0） |
| F2 | 有功 thin 死区默认 `fCtrlPowerRange=1000` ≥ 目标 900 | `iCtrlPowerRangePoint=1` + `fCtrlPowerRange=1.02` → 死区 0.1 kW |
| F3 | `isSample` 机组 thick/thin 钉在 capacity，破坏厂站 900 kW 合同 | 十机 `isSample=false` |
| F4 | 交付把 `blade1` 与 `minBlade` 都映到 `pitch_angle_1` → `diffPitchAngle=0`，thin-up 永远走回拉支路 | `emsMinBladeAngle.plus=-0.5`（ingest 偏置） |
| F5 | WTG10 风速均值 10.0 触发物理超速闩锁故障 | 场景风速 `7.0+index*0.12`（均值 <9） |
| F6 | 无功 thin 死区默认 1000 kvar ≥ 目标 200 | `iCtrlReaPowerRangePoint=1` + `fCtrlReaPowerRange=1.02` |
| F7 | 无功改进版分配器用实际 Q 和（冷启动≈0）→ 设定恒 0 | `iCtrlReaLogicPoint=1`（按理论 Q = P×fcReaPowerRatio 分配） |
| F8 | **`emsReactPowerSetStatus` 构造仅设 typDef，`val=null`；`writeCtrl` 在 CompletableFuture 内拆箱比较 NPE，被 `dealFutures` 吞掉，`repower` 永不执行 → 零 FC16** | 生成并挂载 `cacheFile.json`（十机 `emsReactPowerSetStatus=0`），`loadCacheData` 启动时 `Value.update(0)` |

说明：F8 为 OEM `Value` 生命周期缺陷在测试环境的触发条件；修复通过官方 `cacheFile.json` 缓存路径完成，**未改 Java/镜像**。

## 4. 真实联测结果

### 4.1 AGC（隔离根 `run/t05-agc/dcems-t05`，Compose `dcems-t05-agc`）

- `DCEMS_T05_LIVE=1 DCEMS_ALLOW_LOCAL_SMOKE=1 DCEMS_T05_ALLOW_CONTROL=1`
- `pytest tests/third_party/dc_ems/test_t05_factory_control_live.py -k agc`
- **1 passed**（213s）
- 十机 Commander CONFIRMED_SUCCESS + DG APPLIED；FC16@41557 覆盖 WTG01–10（证据 1410 帧）
- 厂站总有功 **891.07 kW**（目标 900±150）；单机 DC↔Gateway 最大差 **26.0 kW**（≤50）
- `automatic_control_verified=true`；无手工 setParam

### 4.2 AVC（隔离根 `run/t05-avc/dcems-t05`，Compose `dcems-t05-avc`）

- 同上开关，`-k avc`
- **1 passed**（29s）
- 十机 Commander + DG APPLIED；FC16@41555 覆盖 WTG01–10（20 帧证据）
- 厂站总无功 **200.0 kvar**（目标 200±150）；单机差 **0.0**
- 十机 `work_mode=32`、`com=t`；`emsReactPowerEnable=true` 且 AGC 开关互斥 false

## 5. AVC_FEEDBACK_P5 独立裁决

| 维度 | 结论 |
|---|---|
| AVC 物理控制闭环 | **PASS**（命令/FC16/厂站总无功/对账全过） |
| OEM `emsAvcFeedback` 语义 | **OPEN**：`EmsDispatcher` 将 `emsGridDispatchAct` 写入 `emsAvcFeedback`（basic_integration P-5，第三方） |
| 是否阻塞本轮控制裁决 | **否**——控制证据来自协议写与物理反馈，不依赖该反馈点 |
| 是否可关闭 P-5 | **否**——需第三方修复后单独复测 |

证据字段：`avc_feedback_p5 = NOT_VERIFIED_VENDOR_OPEN`。

## 6. 限制与未关闭项

| ID | 等级 | 描述 |
|---|---|---|
| P-5 | P1（厂商 OPEN） | AVC 反馈点写错变量；控制已独立验证，反馈语义仍不可信 |
| T05-L1 | 限制 | 真实 PLC/现场风机未接入；闭环在 DG 物理模型 + 本机 Modbus 探针上完成 |
| T05-L2 | 限制 | AGC 单机反馈差最大 26 kW（阈值 50）；总功率在容差内 |
| T05-L3 | 限制 | 首轮 AGC 失败证据保留在 `agc/factory-agc-failed.json` 与 summary，不作为通过依据 |
| 沿用 | P2/P3 | FactoryPoints NPE（checkIsLimit 内捕获）、视图创建失败、Web 忽略 control() 返回值等 |

## 7. T05-B → T05-C

**`T05_B_ENTRY_TO_T05_C = READY（带限制）`**

进入 T05-C（PFR 真实闭环与异常工况）前建议：

1. P-5 由 ChatGPT/第三方排期；不阻塞 PFR 但阻塞“AVC 反馈点可信”类验收。
2. 沿用本轮 Fixture（workMode coe、死区比例、minBlade plus、cacheFile、风速）作为 T05-C 种子基线。
3. PFR 需 `bFreCtrlEnableFlag=true` + `addrSet3.isFreMode` + 站控 type1 已具备（T05-A 辅助设备）；外部目标 `emsFreDst` 仍无协议生产者——若走 FACTORY/内部目标可不改包，否则需授权决策（沿 T05-A §5）。

## 8. 提交与推送

- 任务分支：`feat/dcems-gateway-smoke-20261126`
- 本机无 GitHub 凭据：**commit 后由用户手动 push**（不尝试 `git push`）。
- 变更面：仅 `tests/third_party/dc_ems/*` 与本报告/证据；无 `src/` 生产改动。

## 9. 证据路径

`docs/audit/dcems_t05_factory_retest_20261128_evidence/`

```text
static/ruff-check.txt ruff-format.txt mypy-src.txt import-linter.txt bash-n.txt
config/pytest-t05-config-set.txt          19 passed, 2 skipped
config/pytest-t05-regression.txt          19 passed, 4 skipped（含 live skip）
agc/pytest-agc-live.txt                   1 passed
agc/factory-agc.json                      总有功 891.07 / auto true / 10 cmd / fc16 1-10
agc/fc16-frames.jsonl                     FC16@41557 ×1410
agc/factory-agc-failed.json               首轮失败（对照）
agc/modbus-frames-agc-failed.summary.json
avc/pytest-avc-live.txt                   1 passed
avc/factory-avc.json                      总无功 200.0 / auto true / 10 cmd / p5 OPEN
avc/fc16-frames.jsonl                     FC16@41555
avc/modbus-frames.summary.json
```

（运行令牌/授权/JKS/种子不入证据；`run/` 运行根在交付前清理。）

## 10. 给 ChatGPT 的复核要点

1. 核对 HEAD 与本报告 SHA、`factory-agc.json` / `factory-avc.json` 原始数字。
2. Fixture F1–F8 是否接受为测试侧修复；F8（cacheFile）是否需升为厂商 `Value` 初始化缺陷工单。
3. `AVC_FEEDBACK_P5=OPEN` 与 `T05_B_ENTRY_TO_T05_C=READY` 是否签发。
4. push 后是否安排 T05-C Prompt。
