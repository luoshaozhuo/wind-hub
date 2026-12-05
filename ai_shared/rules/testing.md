# 测试规则

本文件定义测试层级、真实性和结果语义；开发过程中按需执行定向测试，仅用户触发 `//merge-branch` 时强制运行一次受影响范围验证。Release 和资格测试独立执行。

## 1. 测试归属与范围

正式测试体系的**唯一规范源**为 `docs/design/wind-hub_总体逻辑架构设计_v1_42.md` 第 9 章；本文件是 AI 开发代理使用的精简执行规则，不另立目录/分类权威。

`tests/` 一级归属按模块和场景划分，包含 `core/`、`contracts/`、`configuration_service/`、`collector/`、`commander/`、`sink_service/`、`storage_service/`、`industrial_gateway/`、`data_generator/`、`cli/`、`scripts/`、`cross_module/`、`e2e/`、`web/`、`fixtures/`、`support/`，允许根 `conftest.py`。`web/` 仅在第一方 wind-hub Web 系统实际存在时启用。测试按被测业务用例定位，禁止 `current_*`、`tests/src/`、重复 `contract/`、按测试层级组织的一级目录或 `scripts/*/tests/`。现存旧目录仅作为**尚未迁移的实际状态**，不可据此恢复旧设计。

- `unit`：单函数/类/状态机，无真实外部业务服务。
- `module`：一个生产模块的全部业务功能、性能与可靠性。
- `cross_module`：若干真实模块协作，但不宣称完整业务闭环。
- `e2e`：同一真实源贯通全部所要求的真实末端，并有独立对账证据。

## 2. Marker

每个可收集 pytest 实例必须且只能有一个**范围** marker（`unit`、`module`、`cross_module`、`e2e`）与一个**目标** marker（`functional`、`performance`、`reliability`）；旧分类 marker（`component`、`contract`、`integration`、`system`、`soak`、`capacity`）仅在迁移前为了既有测试可执行而暂时保留，迁移后禁止继续作为正式分类。

`mock_service`、`real_service`、`hardware` 标注真实性；`modbus`、`ads`、`iec104`、`kafka` 等描述协议/依赖；`docker`、`network`、`root` 等是环境前置。辅助 marker 不得代替范围/目标 marker，也不得降低真实测试的依赖要求。

## 3. 真实性

```text
mock/fake/stub
≠ real_service
≠ hardware
```

1. `module`、`cross_module`、`e2e` 若依赖真实软件服务，应明确使用 `real_service` 或相应服务 marker。
2. 环境缺失时不得静默退化到 mock 后仍声称真实集成通过。
3. 真实 PLC、现场设备测试必须标记 `hardware`。
4. health check、脚本存在、端口开放均不是业务测试 PASS。
5. 完整 E2E 适用 `NO_MOCK_FULL_CHAIN`：真实 DG、G2、Collector、NATS/JetStream、Sink、Redis、G1/Modbus、Kafka、Storage、TDengine、DCEMS Vendor 与 Commander 参与完整三出口及控制反馈，不得用 Mock/Fake/Stub 或中途注入代替。

## 4. 结果状态

设计验收清单对每个必测项使用 `PASS`、`FAIL`、`BLOCKED`、`NOT_RUN`；执行调度可额外报告 `RUNNING`、`QUEUED`，不可将其视为通过。被环境或第三方许可阻断的测试为 `BLOCKED`，不能从正式分母剔除。对非适用项只能事先批准 `NOT_APPLICABLE`，保留原始分母。pytest skip/xfail 不计正式 PASS。

专项分析状态采用 `MEASURED`（测量有效、尚无冻结目标）、`TARGET_PASS`（达到冻结目标）、`TARGET_FAIL`（未达到冻结目标）、`INVALID_MEASUREMENT`（采样或统计证据无效）；四者均不得替代正式验收总账状态。未制定量化 SLA 时，能力测量可报告 `MEASURED` 并归档实测曲线，但不能冒充正式生产能力达标；业务安全、可靠消息 ACK 边界和历史 D10 冻结验收不变量不受影响。不要无实测依据预置统一吞吐、时延、CPU 或 RSS 阈值。

## 5. Skip / XFail

允许 skip 的典型原因：

- 硬件不可用；
- Docker/真实外部服务不可用；
- 所需权限或网络条件不可用。

禁止用 skip/xfail 掩盖：

- 本次代码缺陷；
- 陈旧测试；
- 尚未处理的失败；
- 仅为了让 Gate 变绿。

`xfail` 必须有明确已知问题和解除条件。

## 6. 测试设计

1. 行为变化同步更新相应测试。
2. public contract 变化优先补 contract test。
3. 错误、超时、取消、重试、幂等、回滚和清理属于正式行为，应覆盖失败路径。
4. 测试必须隔离并清理进程、socket、asyncio task、临时文件、容器和测试数据。
5. 不为旧测试恢复已废弃架构；先判断生产缺陷还是断言已过时。
6. 性能测试没有正式 SLA 时可建立 baseline，但不得凭空制造生产阈值。
