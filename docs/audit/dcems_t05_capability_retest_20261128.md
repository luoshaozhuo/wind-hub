# wind-hub DCEMS T05-A 独立测试与能力核查报告（2026-11-28）

> 报告模板：仓库与文件系统未检索到《报告模板.md》（检索：仓库根、docs/、ai_shared/、历史报告引用；
> 多份历史报告均注明缺失）。本报告沿用既有 DCEMS 复测结构。
> 范围：仅 DCEMS 跨系统测试设计与能力核查；不处理 Sink/Kafka/Storage 专题；
> 未执行任何自动控制写入（只读联测）。

## 1. Git 基线

| 项目 | 值 |
|---|---|
| 分支 | `feat/dcems-gateway-smoke-20261126` |
| 起始 HEAD | `ed2098a5e8be2804584d41eb002b572880e1b63c`（fetch 后本地=远端） |
| 上轮 Claude 提交 | `5224116c` |
| ChatGPT 本轮整改（5224116c..ed2098a5） | `2fe8f6cb` 能力预检库；`7228898a` 准入拒绝假阳性；`74bd3010`/`ed2098a5` 格式（**引入字面量 `\n` 破损，本轮修复**） |

## 2. T05-A 代码复测 — PASS

### 2.1 静态门禁

| 门禁 | 结果 |
|---|---|
| `ruff check src tests` | **All checks passed（exit 0）** |
| `ruff format --check src tests` | **1129 files formatted（exit 0）** |
| `mypy src` | **483 files, no issues** |
| `lint-imports` | **22 kept, 0 broken** |

**测试代码修复（允许范围）**：`74bd3010`/`ed2098a5` 把换行写成字面量 `\n` 导致
`test_t05_capabilities.py`（2处）与 `test_t05_plant_live.py`（1处）SyntaxError——已还原为真实
换行并格式化；未改变任何断言语义。另按任务要求2补测 **非法开关值**（`val="yes"` → BLOCKED +
`invalid boolean setting`）。

### 2.2 能力测试（`test_t05_capabilities.py`）— 10 passed / 0 skipped

| # | 要求 | 证据 |
|---|---|---|
| 1 | AGC/AVC/PFR 开关解析正确 | `CONTROL_FLAGS` 映射（emsActPowerEnable/emsReactPowerEnable/bFreCtrlEnableFlag）；`controller_flags` 断言 |
| 2 | 缺失/重复/非法拒绝 | 缺失×3字段、重复×3字段、非法布尔值、辅助设备缺失、辅助点集缺失 全部 BLOCKED |
| 3 | 十机身份/站控/PFR 辅助 | `WTG01..WTG10` 唯一集合；`deviceType1/2` 各恰一；addrSet2{powAct,powReact}、addrSet3{isFreMode} |
| 4 | 不修改原始种子 | `deepcopy` 前后相等断言；真实种子只读校验 |
| 5 | PREREQUISITES_PRESENT ≠ 已验证 | `execution_verified is False` 恒成立 + note 显式声明 |
| 6 | 不以 skip 制造 PASS | 真实种子项在种子在场时执行（本轮 **10 passed 无 skip**，断言真实种子 BLOCKED+三开关 false） |

证据：`capability/pytest-t05-capabilities.txt`、`pytest-t05-capabilities-with-seed.txt`。

## 3. 原始 DCEMS 控制能力核查（只读）

源码树 `/home/luo/dc-ems`（只读审查）+ 发布包 + 隔离运行环境；四态区分如下
（完整矩阵：`capability/source-capability-matrix.json`）。

### 3.1 AGC（厂站级有功调度）

| 维度 | 结论 |
|---|---|
| 功能存在 | **是**。`ActPowerFun`（533行）：FACTORY/GRID/JK/FREE 四种调度源、1/10 分钟速率窗口、斜坡平滑、按 `actPriority` 排序的粗调/细调分配、样板机限电、限发计算（`calEmsActLimit/updateEmsActLimit`） |
| 配置可启用 | **是**。`emsActPowerEnable` 由 `ConfigLoader.loadFactoryConfig` 从 **DB `ems_config`** 加载；发布默认 true，隔离种子强制 false（`live/db-control-flags.txt` 三开关均 false） |
| 运行中 | **线程驻留、算法空转**。jstack：`actPow` 线程 `waiting on condition`（`EmsDispatcher.startActPowerThread:360`）；`doFun()` 因开关 false 直接返回；Server 日志0条调度活动 |
| 闭环生效 | **否（未验证）**。从未启用；GRID 调度目标 `emsGridDispatchAct` 为内部 FactoryPoint，**无已证实的设备协议生产者**（`dcems_gateway_smoke` §5、`basic_integration` 输入表） |
| 输入 | `emsGridDispatchAct`（GRID，无协议生产者）、`fCtrlActPower`（FACTORY）、FactoryPoints 限发/速率族、ComOkList 十机 |
| 输出 | 每机 `emsActPowerSetMiddle→emsActPowerSet→t.power(setP)` 协议写（与手动 ctrlActPow 同址 **1.4.41557**）；反馈 `emsAgcFeedback` |
| 依赖/互锁 | PFR（`bFreCtrlEnableFlag&&emsIsFreMod` 时 AGC 让位）、惯量模式、ComOk 通信、FactoryConfig 参数（fWFContractCapacity 等） |
| 十机分配与反馈 | **算法支持**（dispatch/thick/thin 跨 ComOkList 分配 + 开口数限制）；反馈点存在但未闭环实测 |
| 许可/通信限制 | 授权门控整个 Server（无按功能许可）；只写 ComOk 机组 |

### 3.2 AVC（无功/电压）

| 维度 | 结论 |
|---|---|
| 功能存在 | **是**。`ReactPowerFun`：FACTORY/GRID/JK 源、`emsReactSetLimit` 上下限、一次调压互锁（`freReactMod`），继承 `ReactFun` 按机分配无功 |
| 配置可启用 | **是**。`emsReactPowerEnable`（DB 加载，种子 false） |
| 运行中 | **线程驻留空转**（jstack `reactPow`，`startReactPowerThread:383`） |
| 闭环生效 | **否（未验证）**；GRID 目标 `emsGridDispatchReact` 同样无协议生产者 |
| 已知缺陷 | **P-5 OPEN**（basic_integration 20261126）：`EmsDispatcher.java:286` 将 `emsGridDispatchAct` 写入 `emsAvcFeedback`（复制粘贴错误），AVC 反馈语义风险未修复 |
| 输出 | 无功设定 → 机组（与手动 ctrlReActPow 同址 **1.4.41555**） |

### 3.3 PFR（一次调频）

| 维度 | 结论 |
|---|---|
| 功能存在 | **是**。`FreActPowerFun`：目标 `emsFreDst` + `deltaP`（外部 `emsDeltapValue` 或内部计算）+ `deltaAgc`（与 GRID 有功目标差）、1/10 分钟上升限制、粗/细调闭环 |
| 配置可启用 | **是（双条件）**。`bFreCtrlEnableFlag && fp.emsIsFreMod`（isFreMode 来自 addrSet3）；种子 flag false |
| 运行中 | **线程驻留 + 事件监听挂载**（jstack `freActPow:407`、`freReactPow:431`；`emsFreDst.dataChanged` 触发器已注册）；算法未执行 |
| 闭环生效 | **否（未验证）**；`emsFreDst`/`emsDeltapValue` **均无已证实协议生产者**；历史 `PFR_MODE_PROPAGATION=BLOCKED`（basic_integration） |
| 附加能力 | `FreReactPowerFun`（一次调压）、`ActInertiaFun`（惯量响应，jstack `inertia:337`）同驻留 |

### 3.4 运行环境佐证（只读）

- DB：`ems_config` 三开关全 false；`device` 表仅10台 `deviceType=0`（**无站控 type1、无 PFR type2**）。
- Web API：`/api/config/listFcPoints`、`/api/config/listFpPoints` 存在但返回**空 body**（本构建行为，记录为限制）。
- Server 日志：0条 AGC/AVC/PFR 调度活动行；jstack 全线程 dump 见 `live/jstack-thread-dump.txt`。

**结论口径**：三项功能 = **功能存在 ✓ / 配置可启用 ✓ / 运行中（线程驻留但空转） / 闭环生效 ✗（未验证）**。
仅凭开关存在不得宣称控制正常——本轮未启用、未发令、未闭环。

## 4. T05 实际环境测试（只读联测）

环境：沿用 T04 隔离根重建（原始 `dc-ems-server:1.1.4-583d5da` + 新卷 + 探针 + 十机测量链），
`DCEMS_T05_LIVE=1` 执行 `test_t05_plant_live.py`：

| 测试 | 结果 | 说明 |
|---|---|---|
| `test_t05_a_capability_admission_is_explicit` | **FAILED（=准入 BLOCKED，符合任务预期）** | `status=BLOCKED`，完整问题清单：缺站控/PFR 辅助设备、addrSet2/3 辅助点缺失、三开关全 false。**未修改断言、未启用开关**；证据 `live/capability-admission.json` |
| `test_t05_a_ten_turbine_feedback_is_fresh` | **PASSED** | 十机 Gateway `GOOD/CURRENT` + DCEMS `com=t` 且数值对账（随机机恒值精确、物理 WTG01≈50kW 设定点附近）；`automatic_control_verified: false` 显式记录；证据 `live/ten-turbine-feedback.json` |

其余保留的失败/跳过原因：无额外 skip（能力测试种子在场10/10执行）。
**T04 单机手动控制未被当作 T05 厂站级自动控制**（两测试均不发控制指令）。

## 5. T05-B/C 后续实施条件（基于证据，交 ChatGPT）

1. **AGC/AVC/PFR 真实输入输出点及单位**（源码矩阵 `capability/source-capability-matrix.json`）：
   - 输入：`emsGridDispatchAct/react`（kW/kvar，内部 FactoryPoint **缺协议生产者**）、
     `emsFreDst`（kW）、`emsDeltapValue`（kW，可选外部）、FactoryPoints 限发/速率参数（DB `ems_config`）；
   - 输出：`emsActPowerSet`/`emsReactPowerSet` → 机组协议写 **1.4.41557/41555（F32/CDAB，kW/kvar→W/var ×1000，与既有控制契约同址）**；
     反馈 `emsAgcFeedback`/`emsAvcFeedback`（注意 P-5 缺陷）。
2. **控制周期/使能/状态/模式**：专用线程常驻 + `dataChanged` 事件触发；使能三开关（DB 可写）；
   模式互锁（PFR↔AGC、惯量、一次调压）；`emsIsFreMod`/`actInertiaMode` 状态点。
3. **DCEMS→十机 Gateway 映射**：厂站级分配结果逐机写 `emsActPowerSet`（同址41557）——
   即与现有 T04 单机控制相同的 FC16 通道，但由 DCEMS 内部调度器驱动（多机分配）。
4. **需增加的 wind-hub 配置/Fixture**：站控（deviceType1）与 PFR（deviceType2）辅助设备入种子、
   addrSet2(powAct/powReact)/addrSet3(isFreMode) 辅助点、三开关 true 的**专用 T05 测试种子**
   （隔离根，非修改 T04 种子）、调度目标注入通道（见5/6）。
5. **十机可执行控制设备**：当前仅 WTG01 物理可执行（T04）；AGC 分配需要十机均可写设定值——
   需将 WTG02..10 从随机测量模型切换为可执行控制模型（物理或可控仿真），或明确 AGC 只作用于
   可写子集并相应收缩分配断言。
6. **是否需改第三方发布包**：**GRID/PFR 外部目标输入无协议生产者 → 若走 DISPATCH_GRID/需要
   外部 `emsFreDst/emsDeltapValue` 注入，则必须在受维护源码增加输入适配（第三方修改，需授权）；
   若仅验证 FACTORY/内部目标模式（`fCtrlActPower` 等 DB 可写参数），可不改发布包**——该取舍
   由 ChatGPT 决策。另 P-5（AVC 反馈写错变量）需第三方修复。

## 6. 裁决

| 项目 | 结果 |
|---|---|
| `T05_A_CODE` | **PASS**（静态4门禁 + 能力测试10/10，含非法值补测；字面量 `\n` 破损已修复） |
| `T05_A_LIVE` | **BLOCKED**（准入测试按设计报 BLOCKED：三开关 false + 缺站控/PFR 辅助；十机只读反馈子项 PASS；未启用任何控制） |
| `AGC_CAPABILITY` | **功能存在、配置可启用；运行中=线程空转；闭环生效=未验证**（调度目标缺协议生产者为关键缺口） |
| `AVC_CAPABILITY` | **功能存在、配置可启用；线程空转；闭环未验证**（+P-5 反馈缺陷 OPEN） |
| `PFR_CAPABILITY` | **功能存在、配置可启用（双条件）；线程+事件监听驻留、算法未执行；闭环未验证**（目标/deltaP 缺协议生产者） |
| `TEN_TURBINE_CONTROL_READINESS` | **BLOCKED**（分配算法支持十机，但仅 WTG01 具备可执行控制；站控/PFR 辅助设备与外部目标输入未就绪） |
| `T05_B_ENTRY` | **BLOCKED**（需先完成 §5 的种子/辅助设备/输入通道/可执行机组范围决策；P-5 修复） |

## 7. 未关闭缺陷与第三方风险

| ID | 等级 | 描述 |
|---|---|---|
| P-5 | P1（第三方，OPEN，沿自 basic_integration） | `EmsDispatcher.java:286` AVC 反馈写入 `emsGridDispatchAct`（应为 React） |
| T05-A-1 | P1（设计缺口） | GRID 调度/PFR 目标无设备协议生产者（`emsGridDispatchAct/emsFreDst/emsDeltapValue`）——启用外部目标模式前必须解决 |
| T05-A-2 | P2 | `/api/config/listFcPoints|listFpPoints` 返回空 body（本构建），配置目录无法经 API 复核 |
| 沿用 | P2/P3 | DCEMS FactoryPoints/WindTurbo NPE、行写入器停顿、Web 忽略 control() 返回值、Modbus 无质量字段（T03/T04 已记录） |

## 8. 证据路径

`docs/audit/dcems_t05_capability_retest_20261128_evidence/`

```text
static/ruff-check.txt ruff-format.txt mypy-src.txt import-linter.txt
capability/pytest-t05-capabilities.txt（9+1 skip→种子在场10/10）
capability/pytest-t05-capabilities-with-seed.txt
capability/source-capability-matrix.json        AGC/AVC/PFR 源码级四态矩阵
live/pytest-t05-plant-live.txt                  准入 BLOCKED + 十机反馈 PASS
live/capability-admission.json                  BLOCKED 问题清单
live/ten-turbine-feedback.json                  十机只读反馈（automatic_control_verified=false）
live/db-control-flags.txt                       DB 三开关 false、仅10台风机
live/config-api-probe.txt                       配置 API 空 body 观察
live/jstack-thread-dump.txt                     actPow/reactPow/freActPow/freReactPow/inertia 驻留
```

（运行令牌/授权/JKS/种子不入证据；`run/` 运行根在交付前清理。）
