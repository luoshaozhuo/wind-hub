# FREQUENCY_CONTROL_OWNERSHIP 证据摘要

## A. 外部目标功率调频（PFR_TARGET_POWER_E2E）

- 工业协议输入 kW 目标 → FactoryPoints.emsFreDst → FreActPowerFun → 十机物理响应。
- 本轮/前轮已 PASS：Proface FC16@46001 → emsFreDst 531.25/623.5 跃迁；PFR E2E plant 936.31 kW。
- 消费者：`FreActPowerFun.calDstPower` 读 `emsFreDst` + `emsDeltapValue` + `emsGridDispatchAct`（deltaAgc）。

## B. 电网频率闭环（FREQUENCY_TO_TARGET）

### 源码/JAR 证据（只读）

1. `grid_frequency` / `gridFrequency` 在发布 JAR 全部 class 中 **0 命中**
   （`jar-freactpowerfun-strings.txt`）。
2. `FreActPowerFun.class` 字符串仅含：`emsFreDst`、`emsDeltapValue`、`emsGridDispatchAct`、
   `bFreCtrlEnableFlag`、`emsIsFreMod`、上升限制与斜率参数 — **无 Hz 输入**。
3. 设计文档 `DCEMS_跨系统测试设计_v1_6.md` §F：
   - `emsFreDst` = 调频目标功率（kW），**不是 Hz**；
   - `grid_frequency` 为电网频率测量，**不能与 emsFreDst 等同**；
   - 「当前 FreActPowerFun 使用的直接目标是 emsFreDst，没有发现它直接消费电网频率的证据」。
4. `tests/third_party/dc_ems/README.txt`：`emsFreDst = 一次调频目标功率（kW），不是 Hz 频率`。
5. `emsIsFreMod` 由 `YctpDevice.isFreMode` 写入（模式位），非 Hz→kW 计算。

### 裁决

| 项 | 结论 |
|---|---|
| PFR_TARGET_POWER_E2E | **PASS**（外部 kW 目标 → 十机闭环，前轮+本轮复核） |
| FREQUENCY_TO_TARGET | **NOT_VERIFIED**（Hz→死区/下垂→kW 无生产实现、无 E2E） |
| FREQUENCY_CONTROL_OWNERSHIP | **VERIFIED**：原厂 DCEMS 契约 = 接收外部调频功率目标（emsFreDst/emsDeltapValue），不承担 Hz→kW 计算；该计算属上游调频控制器独立责任 |

### 限制

- 不得以人工写入 kW 目标声称 B 已通过。
- 若未来需要 B，须由上游控制器产出 emsFreDst 并单独验收。

