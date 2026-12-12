# Collector 模块集中独立测试与验收报告

- 报告文件：`docs/audit/claude_collector_independent_acceptance_20261208.md`
- 执行方：Claude Code（独立审查 / 静态校验 / 测试 / 局部修复）
- 生产整改方：ChatGPT（`d88bc603f` 起新增 11 个提交）
- 仓库：`luoshaozhuo/wind-hub`
- 分支：`feat/frozen-design-implementation-20261207`
- 执行日期：2026-12-08

---

## 1. 基线、提交与冻结设计 SHA

### 1.1 Git 基线

| 项 | 值 |
|---|---|
| 起始 HEAD（交接） | `51462a1c735989bf2e9be8e0dad1482fe8117af3` |
| 最终 HEAD | `7f520fe868f69bcb40f6ffcd903b79dffd693c1f` |
| 工作区 | clean，与 `origin/feat/frozen-design-implementation-20261207` 同步 |
| Fetch 核对 | 已执行 `git fetch origin`，实际 HEAD 与交接 HEAD 完全一致，无他人提交被覆盖 |

开始前核对结论：远端与本地一致，ChatGPT 的 11 个提交（`e0c24eba5` … `51462a1c7`）完整在案，未发现并行提交冲突。

### 1.2 本轮 Claude Code 新增提交（6 个，均已 push）

| SHA | 类别 | 摘要 |
|---|---|---|
| `591d86530` | 测试 | 修正 health timeout 参数化的未收敛会话回归测试，并补基线 1s 预算下的不重开断言 |
| `3c7ee5ca2` | 静态 | 清除 Collector 源码 ruff check / format 漂移（5 条 check + 3 文件 format） |
| `9a5f48689` | 测试 | ST-45 IEC104 夹具改用强类型 `PointAccess` |
| `663116592` | 生产 | `GetCapabilities` 补齐 `StartTask`/`StopTask`；`ListDevices`/`ListTasks` 非法游标映射 `INVALID_ARGUMENT` |
| `b537c0c23` | 测试 | 挂生产 `ScopedBearerInterceptor` 实证 Bearer query/control/config 边界；移除 collector 侧误导性 xfail |
| `7f520fe86` | 生产 | Farm/Service 许可切换从 `RESTART_REQUIRED` 改为可安全热更 |

### 1.3 冻结设计 SHA（本轮全程只读，未修改）

| 设计文档 | Blob SHA（前 12 位） |
|---|---|
| `Collector_软件设计_v2_27.md` | `85d268e43a66` |
| `Core_软件设计_v2_19.md` | `c8c554e4affc` |
| `Configuration_Service_软件设计_v2_20.md` | `d50b02276803` |
| `Common_接口设计_v1_8.md` | `e4337fb0ca30` |
| `wind-hub_总体逻辑架构设计_v2_7.md` | `29663d0516b5` |

设计文档最后一次变更：`e4a2236685a4`（docs/design-consistency-v2-20261205 合并）。本轮未修改任何冻结设计、正式 Proto、SQLite Schema、标准 Seed 或跨模块配置契约。

---

## 2. 全模块设计符合性逐项审查

依据 §1.1 UR-01～07、§2.2 COL-UC-01～04、§2.3 COL-SC-001～008、§10.2 COL-TC-01～04 逐条核对生产代码。**不因源码已存在而视为设计正确**；每条结论均给出代码路径或缺陷编号。

### 2.1 UR-01 设备连接与健康管理

| 要求 | 结论 | 证据 |
|---|---|---|
| R-01 每台启用设备独立会话，多任务不重复建连 | **符合** | `runtime_config.py:160-165` 同一 `device_id` 出现于多 Task 直接 `ValueError`；worker 表按 `(device_id, task_id)` 建键 |
| R-02 ADS / Modbus TCP / IEC104 三协议 | **符合** | 三 Driver 实现齐全；真实协议测试 ads 59 / modbus 62 / iec104 71 全绿 |
| R-03 单设备故障不阻断其他设备 | **符合** | worker 独立 `_supervise`；但见 **F2-1**（启动期计划应用失败会杀全进程） |
| R-04 Watchdog 独立健康检查与受控重连，普通读路径不盲目建连 | **符合** | `_supervise` 持 `_check_health`/`_recover`；`_poll_loop` 失败只退出不重连 |
| R-05 故障后仅恢复 desired_state=START，手动 STOP 不自动恢复 | **符合** | `acquisition.py:133` 仅 `desired_state=="START"` 进入恢复分支；`_on_samples` 闸门 `:340-345` |
| R-06 显式连接/重连/热更/关闭串行裁决 | **符合** | `_bounded` + `_lock` + `_settle` + `_inflight` 单在途守卫 |
| 健康检查超时 1s（表 1-30） | **符合** | `health_timeout` 独立参数，设计基线 1s，随 `health_timeout_s` 下发 |

### 2.2 UR-02 采集任务管理

| 要求 | 结论 | 证据 |
|---|---|---|
| StartTask/StopTask 只改进程内意图，不写 Configuration | **符合** | `set_task_intent` 仅写 `_task_intents`/`_task_revisions`；全仓无 Collector→Configuration 写客户端 |
| `expected_revision` 是运行期 CAS，不是配置 Hash | **符合** | `acquisition.py:563-564` 对比 `_task_revisions`（每 Task 独立整数计数），与 config_hash 无关 |
| Task/Farm/Service/Device 四级许可 | **符合** | `runtime_config.py:138` 折叠 `task.effective_enabled and item.enabled`；`acquisition.py:575-578` 强制 `next_state = "START" if desired=="START" and worker.permitted else "STOP"` |
| **手动 START 不能越权启动禁用设备** | **符合** | 同上；全部设备被禁时 `PermissionError` → `FAILED_PRECONDITION`（`acquisition.py:570-571`） |
| accepted ≠ 执行成功 | **符合** | `OperationResult` 显式 `message="runtime intent accepted; device convergence is asynchronous"` + 真实 `actual_state` 快照 |
| 进程重启从 Configuration 重新初始化，不持久化手动覆盖 | **符合** | `_task_intents` 为内存 dict，`reconfigure` 用 `setdefault` 重建 |
| STOP 不被 Watchdog 复活 | **符合** | 恢复条件绑定 `desired_state == "START"` |

### 2.3 UR-03 动态测点采集与标准化

| 要求 | 结论 | 证据 |
|---|---|---|
| POLL fixed-rate、一期一源批、不重入、超期跳时隙 | **符合** | `_poll_loop:374-434`：`next_slot += interval` 固定节拍、`_bounded` 单在途、`skipped_slots`/`late_discarded` 分别计数 |
| 保留原始标量，不做工程单位换算 | **符合** | `_on_samples` 注释明确 scale/offset/BusinessPoint 归 Sink |
| 批内重复点拒绝 | **符合** | `batch_builder.py:95-97` |
| 部分缺点标记 BAD / NOT_COLLECTED | **部分符合** | reliable 补 `not_collected` 完整行；但见 **B3**（poll 读失败不发失败周期） |
| 不以事件驱动推算计划采样周期 | **符合** | SUBSCRIBE/LISTEN 不计算 `N_plan`/`r_miss` |

### 2.4 UR-04 采样数据发布

| 要求 | 结论 | 证据 |
|---|---|---|
| Realtime = NATS Core，仅客户端提交 | **符合** | `publisher.py:288-292` 仅计 `client_submitted`；计数全集 `attempted/client_submitted/pubacked/failed/unconfirmed/not_attempted/dropped` 与 §8.6 一致 |
| Reliable = JetStream PubAck | **符合** | `publisher.py:296-310`：等 PubAck 后才 `outbox.acknowledge` → `pubacked` |
| PubAck 丢失/超时保持原 `batch_id`/`sample_id` 重试 | **符合** | `publisher.py:393-412` 同 batch 对象退避重试，`Nats-Msg-Id=batch_id` 去重 |
| Outbox WAL/FULL 整批原子受理 | **符合** | `reliable_outbox.py:25-26` WAL+`synchronous=FULL`；`append` 事务内整批插入，异常 ROLLBACK |
| 重启恢复保持原身份 | **符合** | `recover` 校验 `batch_id`/`mode`，损坏 fail-closed；按持久顺序原样重发 |
| 不得因重启/Reload 清除未确认批次 | **符合** | Reload 路径完全不接触 publisher/outbox |
| **Reliable 一个设备采样事件不得拆为不完整历史批** | **符合** | `batch_builder.py:122-123/144-147` 超限直接 raise 拒绝，明文 "splitting forbidden" |
| SampleBatch v4 不携带全局 config_hash | **符合** | `contracts/sample_batch.py` 字段集无 `config_hash`/`data_version`；`point_table_id=pt_<sha>`、`device_config_id=dev_<sha>` 内容寻址 |

### 2.5 UR-05 gRPC 服务接口实现

| 要求 | 结论 | 证据 |
|---|---|---|
| Common 九项 + Collector 十一项 = 20 项全实现 | **符合** | 逐项核对 `service.py`，无缺失/多余/改名 |
| Bearer query/control/config 授权边界 | **符合（本轮已实证）** | `rpc_auth.py` fail-closed；`method_scopes` 覆盖全部 Common；新增 `test_rpc_authorization.py` 五项实证 |
| 未授权拒绝零副作用 | **符合** | `checked_unary` 在处理器前 `await authorize`；流每帧重鉴权 |
| 普通查询不隐式读设备 | **符合** | ReadPoints/InterrogateDevice 为主动读，其余查询只读内存 |
| GetMetrics 计数真实、单位诚实、无伪造 0 | **符合** | 无观测计数器缺项而非 0；`_metric_unit` 逐一核对无错 |
| Diagnose 未执行阶段不报 PASS | **符合** | `NATS_PUBLISH` 恒 `NOT_RUN`；聚合公式与 §8.8.5 逐字吻合；无硬编码 PASS 路径 |
| GetEvents 签名游标 + 不可变快照 | **符合** | HMAC-SHA256 游标绑定 scope；anchor 语义排除并发插入 |
| StartTask/StopTask 不把 accepted 冒充成功 | **符合** | 见 2.2 |
| **GetCapabilities 与已注册面一致** | **原不符合 → 本轮已修** | 见缺陷 F-04 |

### 2.6 UR-06 配置获取与安全 Reload

| 要求 | 结论 | 证据 |
|---|---|---|
| 同一快照 DTO + 全局 config_hash | **符合** | `GetServiceRuntimeConfig` 单事务取回 |
| 同 Hash → UNCHANGED | **符合** | `runtime_reload.py:78-80` |
| 其他 Service 变化、本 DTO 不变 → APPLIED 且不重建 | **符合** | `switch_task_state` 原地更新，不 stop/recreate worker，保留 Task 意图 |
| 失败保留旧 DTO/Hash/运行资源/已受理 Reliable 数据 | **符合** | 提交前全部校验；提交块无 await，事件循环原子 |
| **安全热更 vs RESTART_REQUIRED 分类** | **不符合（P1）** | 见缺陷 **C-b / C-c** |
| 不混合新旧点表 | **符合（被动）** | 身份字段不可热变，靠拒绝策略满足 |

### 2.7 UR-07 模块生命周期与故障恢复

| 要求 | 结论 | 证据 |
|---|---|---|
| Configuration 不可达等待 + 有界退避，不 READY | **符合** | `main.py:86-96` 指数退避 0.5→10s；gRPC 在 `acquisition.start` 成功后才 `server.start()` |
| 不回退磁盘历史配置 | **符合** | 无本地快照读取路径 |
| SIGTERM/SIGINT 关闭顺序 | **基本符合** | gRPC 先停 → worker 收敛 → publisher drain → outbox 最后关；见 **F4-1/2/3** |
| 退出超时暴露未释放资源 | **符合** | `acquisition.stop()` 对未收敛任务抛 `RuntimeError("…left N unsettled I/O task(s)")` |
| 未收敛 I/O 不虚报 STOPPED | **符合** | `DeviceWorker.stop()` 仅在 `driver.close()` 成功后置 STOPPED；超时置 ISOLATED |

### 2.8 COL-SC / COL-UC / COL-TC 逐条结论

| 场景 | 结论 | 说明 |
|---|---|---|
| COL-SC-001 连接现场设备并保持会话 | **PASS** | 三协议真实连接/检查/断线恢复均绿 |
| COL-SC-002 启停设备采集并维持运行意图 | **PASS** | 运行期意图/权限/实际态三者严格分离已实证 |
| COL-SC-003 完整采样并发布 NATS | **PASS WITH LIMITATIONS** | 真实 NATS/JetStream PubAck 实证；poll 失败周期缺位见 B3 |
| COL-SC-004 获取配置并安全 Reload | **FAIL** | C-b/C-c 过度返回 RESTART_REQUIRED |
| COL-SC-005 诊断设备到 NATS 实际链路 | **PASS WITH LIMITATIONS** | 分段诚实；duration/evidence 缺失见 E5-1 |
| COL-SC-006 查看采集与发布指标 | **PASS WITH LIMITATIONS** | 计数真实；P95/P99 与任务/资源指标缺位见 E3-1 |
| COL-SC-007 通过正式 gRPC 管理和查询 | **PASS** | 20 项 RPC 齐备，鉴权已实证 |
| COL-SC-008 启动、关闭、重启与故障恢复 | **PASS WITH LIMITATIONS** | 不 READY/不复活 STOP/不虚报释放均满足；见 F4-* |
| COL-UC-01 真实设备连接采集发布 | **PASS WITH LIMITATIONS** | 对应 SC-001/002/003 |
| COL-UC-02 采集任务与配置安全管理 | **FAIL** | 对应 SC-002/004/007；SC-004 失败 |
| COL-UC-03 诊断数据通路及运行指标 | **PASS WITH LIMITATIONS** | 对应 SC-005/006/007 |
| COL-UC-04 故障隔离与生命周期恢复 | **PASS WITH LIMITATIONS** | 对应 SC-001/002/008 |
| COL-TC-01 | **PASS WITH LIMITATIONS** | 真实协议 + 真实 NATS/JetStream |
| COL-TC-02 | **FAIL** | UC-02-S03「点表变化→APPLIED」被违反 |
| COL-TC-03 | **PASS WITH LIMITATIONS** | |
| COL-TC-04 | **PASS WITH LIMITATIONS** | |

---

## 3. 集中静态检查原始结果

统一在 `/home/luosh/miniconda3/envs/wind-hub`（`python3 scripts/dev.py env` → PASS，Python 3.11.16）下执行。

| 门禁 | 命令 | 退出码 | 结果 | 相关性 |
|---|---|---|---|---|
| Ruff check | `python3 -m ruff check src tests scripts` | 1 | 83 errors | 75 energy_manager + 3 sink_service = **UNRELATED**（main 基线同态）；5 collector = **RELATED，本轮已修** |
| Ruff format | `python3 -m ruff format --check src tests scripts` | 1 | 44 files would reformat | 41 = **UNRELATED**（energy_manager/sink/configuration）；3 collector = **RELATED，本轮已修** |
| mypy | `python3 -m mypy src` | 1 | 57 errors in 11 files | 全部在 energy_manager / configuration_service / windhub_entrypoint = **UNRELATED**；`mypy src/collector` → **Success: no issues found in 18 source files** |
| import-linter | `lint-imports` | 0 | **Contracts: 22 kept, 0 broken** | PASS |
| compileall | `python3 -m compileall -q src tests scripts` | 0 | clean | PASS |
| Proto 编译 + 一致性 | `python3 scripts/generate_rpc.py --check` | 0 | 生成物一致，工作区无 diff | PASS |

**main 基线对比法**：在 `origin/main`（`e4a223668`）worktree 上复跑同命令——Collector 子域 ruff check **0 errors**、ruff format **0 files**。故 Collector 侧 5+3 项确系本轮 11 提交引入，属 RELATED 并已修复；其余 78+41+57 项在 main 上同态存在，判 **UNRELATED**，不扩大任务范围。

修复后 Collector 子域复测：

```
ruff check   src/collector tests/collector  → All checks passed!
ruff format  src/collector tests/collector  → 38 files already formatted
mypy         src/collector                  → Success: no issues found in 18 source files
```

**未使用任何新增 ignore / noqa / skip / xfail 降低门禁。**

---

## 4. 各测试集 passed / failed / skipped / xfail

| 测试集 | passed | failed | skipped | xfail | 备注 |
|---|---|---|---|---|---|
| `tests/collector` | **97** | 0 | 0 | 0 | 本轮 +10 条（回归/实证） |
| `tests/contracts` | 213 | **1** | 0 | 0 | 失败为 DCEMS OEM，**UNRELATED** |
| `tests/core` | **506** | 0 | 0 | 0 | 1 条 teardown 警告（见 P3） |
| `tests/cross_module` + `tests/configuration_service` | **131** | 0 | 0 | **2** | xfail：sink 鉴权、Seed 迁移 |
| `tests/core/protocol -m real_service` | **35** | 0 | 0 | 0 | 真实协议 |
| `tests/cross_module/acquisition_delivery` | **5** | 0 | 0 | 0 | 真实 NATS/JetStream |
| **合计（Collector 相关）** | **987** | **1** | 0 | **2** | |

起始状态对比：接手时 `tests/collector` 为 85 passed / 1 failed；`tests/cross_module` 为 129 passed / 2 failed / 3 xfailed。本轮修复后全部转绿，xfail 由 3 降至 2（消除 collector 鉴权误判）。

**既有失败区分**：

- `tests/contracts/test_dcems_vendor_contract.py::test_oem_device_control_addresses_have_not_drifted` —— 在 `origin/main` 上**同一断言同一失败**（`highBit` 期望 1 得 0），涉及 `third_party/dc-ems/app/server/data.json` 第三方 OEM 寄存器映射。判定 **UNRELATED（既有）**。该数据属标准 Seed / 第三方发布物，超出我的修复权限，不修改。
- `tests/configuration_service/schema/test_align_standard_seed.py::test_shipped_seed_is_canonical` —— 既有 strict xfail，Seed 仍为 Schema 1.0.0，属 EM 集成阻断项，**UNRELATED**。
- `tests/cross_module/common_rpc::test_common_rpcs_require_authentication[sink]` —— sink 缺鉴权，**超出本轮范围**（明确不启动 Sink 重构），移交 ChatGPT。
- `tests/core/protocol/modbus/test_strict_server_fallback.py` teardown 产生 `PytestUnraisableExceptionWarning: Event loop is closed`（`writer.close()`）。测试本体通过，属**测试清理时序瑕疵**，记 P3。

---

## 5. 真实协议环境、测试证据及未执行项目

### 5.1 真实环境清单

| 依赖 | 状态 | 证据 |
|---|---|---|
| NATS 2.10 / JetStream | **真实服务** | Docker `windhub-nats-1`（`:14222→4222`）+ 测试内起 `nats:2.10-alpine` 独立实例；`nats.connect` / `client.jetstream()` 真实调用 |
| Kafka / Redis / TDengine | 真实服务（在跑） | `windhub-infra-d14-{kafka,redis,tdengine}-1` |
| Configuration Service | 真实服务 | `windhub-config-d14-configuration-1` |
| Collector realtime / reliable | 真实服务 | `windhub-business-d14-collector-{realtime,reliable}-1` |
| Sink / Gateway / Storage / Commander / DG / DCEMS | 真实服务 | D12/D14 全栈 Up 3 days |
| ADS 协议对端 | **真实驱动栈** | `tests/core/protocol/ads`（pyads + 真实回环），**59 passed** |
| Modbus TCP 对端 | **真实 FC** | `tests/core/protocol/modbus` + `ModbusMockServer` TCP 对端，**62 passed** |
| IEC104 对端 | **真实 c104/hat 栈** | `tests/core/protocol/iec104` + `IEC104ControlServer`，**71 passed** |

### 5.2 真实协议专项证据

| 专项 | 证据 | 结果 |
|---|---|---|
| ADS 原生读 / 通知订阅 / 取消 / 断线恢复 | `ads/{test_functional,test_subscription,test_integration,test_concurrency,test_stability}.py` | 59 PASS |
| Modbus 真实 FC01-04 / 健康检查 / 连接恢复 | `modbus/{test_functional,test_integration,test_strict_server_fallback}.py` | 62 PASS |
| IEC104 监听 / 主动读 C_RD / 总召 GI / 整体超时 | `iec104/{test_functional,test_integration}.py` + `test_st_47_iec104_interrogation.py` | 71 PASS |
| NATS Core Realtime（仅客户端提交） | `test_batch_nats_real_link.py::test_realtime_source_publishes_complete_sample_batch` | PASS |
| **JetStream PubAck 实证** | `test_reliable_source_puback_is_observed_in_real_jetstream` | PASS |
| JetStream 消息身份去重 | `test_jetstream_message_identity_deduplicates_real_publication` | PASS |
| 一设备唯一采集所有权 | `42cd0c5f2` + `test_acquisition_runtime.py` | PASS |
| ReadPoints 非缓存冒充现场读取 | `service.py:607-666` → `submit_read` → 真实 `read_many/read_one`；`last_samples` 只写不读 | PASS |
| 500 点批 / 周期调度 / 背压边界 | `test_batch_builder_wide.py`、`test_batch_throughput.py`（4 passed） | PASS |

### 5.3 未执行 / 受限项（不得冒充 PASS）

| 项 | 状态 | 说明 |
|---|---|---|
| 真实 TwinCAT / 物理 PLC（`hardware`） | **NOT_RUN** | 无真实 PLC 硬件；ADS 走真实协议栈回环，非物理设备 |
| netem 网络劣化 / 丢包抖动 | **NOT_RUN** | 需 root 权限，本环境不可用 |
| 100 台×500 点×10 Hz 扩展工况 | **NOT_RUN** | 设计明确该工况为「扩展探索、不得未经实测提升为保证值」 |
| 完整 `NO_MOCK_FULL_CHAIN` E2E 三出口对账 | **BLOCKED** | 属 Sink Service 重构后的端到端验收，本轮明确不启动 |
| 性能 P50/P95/P99 端到端实测 | **MEASURED（部分）** | 批编码/管道基线为 fake transport；端到端真实链路延迟未量化 |
| 容量拐点 / 长稳 soak | **NOT_RUN** | 属 `local-qualification` 独立流程 |

---

## 6. 缺陷根因、影响、修复提交与复测

### 6.1 本轮已修复

| ID | 级别 | 根因 | 影响 | 修复 | 复测 |
|---|---|---|---|---|---|
| F-01 | P2（测试） | `51462a1c7` 将 health 探测预算从读超时拆为独立 `health_timeout`（设计基线 1s），而回归测试观察窗仍按旧共享超时 0.03s 标定 | 测试假红；安全不变量（未收敛不重开）实际成立 | `591d86530` 显式传 `health_timeout=0.03`，三条断言原样保留；新增基线 1s 预算下的不重开用例 | `tests/collector` 19→全绿 |
| F-02 | P3 | 11 提交引入 4×E501 + 1×SIM102，并有 3 文件 ruff format 漂移 | 静态门禁非绿 | `3c7ee5ca2` 换行/合并嵌套 if + `ruff format` | ruff/format/mypy 全绿；diff 确认纯换行无语义变化 |
| F-03 | P2（测试） | 分支收紧 `Point.__post_init__` 类型校验后，ST-45 夹具仍传 `access="READ"` 字符串 | 2 条 IEC104 用例夹具构造即失败 | `9a5f48689` 改用 `PointAccess.READ` | 3 passed |
| F-04 | P2 | `GetCapabilities.rpc_names` 列 18 项，漏 `StartTask`/`StopTask` | 客户端无法发现真实控制面，违反设计 7.2.4/7.3 | `663116592` 补齐两项 | 新增 `test_capabilities_advertise_every_registered_method` |
| F-05 | P2 | `ListDevices`/`ListTasks` 未捕获 `_page` 的 `ValueError`，非法游标泄漏为 gRPC UNKNOWN | 违反 Common 5.6（应 `INVALID_ARGUMENT`）；与 `ListPoints` 行为不一致 | `663116592` 统一 `_abort` 映射 | 新增 `test_invalid_pagination_token_is_invalid_argument` |
| F-06 | P2（测试） | 交叉模块 harness 裸挂 `CollectorCommonService` 不挂生产拦截器，strict xfail 误判为「无 Bearer 鉴权基础设施」 | 误导 ChatGPT 去建已存在的权限架构；安全属性无验证 | `b537c0c23` 挂生产 `ScopedBearerInterceptor`；新增 `test_rpc_authorization.py` 五项实证；xfail 收窄至 sink | 34 passed / 1 xfail（sink） |
| F-07 | P1 | `serv_collector_view` 派生列 `farm_enabled`/`effective_enabled` 漏出静态签名，而热名单只 pop 了 `enabled` | Farm/Service 许可切换被拒为 RESTART_REQUIRED，设计表 4-2/9-3 要求「许可安全切换」 | `7f520fe86` 排除派生许可列；`switch_task_state` 已能正确承接（设备集不变、强制 STOP + bump revision） | 新增 `test_static_signature.py` 三项 |

### 6.2 未关闭 —— 移交 ChatGPT

#### P1（导致阶段不通过）

| ID | 根因 | 影响 | 建议 |
|---|---|---|---|
| **C-b** | `_static_signature` 热名单仅 6 项，发布容量/TTL（`max_staleness_ms`、`max_samples_per_batch`、`max_batch_bytes`、`queue_capacity`、`enqueue_timeout_s`）与全部 metrics 参数（`metrics_enabled/windows_s/publish_interval_s/max_staleness_s/event_capacity/pending_capacity`）变更一律 RESTART_REQUIRED | 设计表 9-3:2735-2737、2741-2744 与表 4-2:1766 明确要求安全 Reload。影响：调参需重启进程，违反冻结契约 | 需为这些参数补真实热应用路径（publisher/telemetry 有界资源安全调整，且不得低于待发责任），不能只从签名中摘除——否则会虚报 APPLIED 而不生效 |
| **C-c** | `switch_task_state` 的 DevicePlan 等价性检查只放行 `desired_state` + poll `interval`；`device_group`/`point_group`/`point_tables[]` 内容/`devices[].model_id/protocol/device_type/point_table_name` 变化一律 `RestartRequiredError` | **直接违反 UC-02-S03（设计行 1073）明文验收项「有效周期或点表变化 → APPLIED」**；表 4-2:1764-1765、表 9-3:2745/2748/2751 均要求热重建或安全切换 | 热重建机制 `reconfigure`（`acquisition.py:608-692`）已存在但仅用于启动。需将其接入 Reload，并满足表 4-2:1764 的提交屏障「原任务不再产生新事件、旧事件已结算、未变 Task 保留运行期意图」。属 Reload 机制改写，超出我的权限 |

#### P2

| ID | 摘要 | 位置 |
|---|---|---|
| B3 | poll 读失败不发 BAD/NOT_COLLECTED 失败周期，与 `acquisition.py:188-189` 自述策略矛盾；reliable 时间桶出洞 | `acquisition.py:415-426` vs `187-205` |
| B8 | IEC104 内部 GI 超时抛 `IEC104InterrogationIncompleteError`（携带半程样本），被映射为 `FAILED_PRECONDITION` 并丢弃部分结果；契约要求的 `UNKNOWN`/`TIMEOUT_UNCONFIRMED` 仅在外层超时先到时可达 | `iec104/driver.py:656-662` + `service.py:824-842` |
| B1 | 跨 Collector 进程 / 跨 Task 的设备独占无全局约束（Configuration 校验缺失），仅进程内 fail-closed。**SUSPECTED**，需配置层测试确证 | `configuration_service/mutations.py:95-136` |
| E5-1 | `DiagnosticStage.duration_ms` 恒 0、`evidence[]` 恒空，违反 Common 1.2.7 与 §8.8.4 | `service.py:341-348` |
| E6-1 | Watch 慢消费者/节流合并观测变化但从不发 `WatchGap`（Common 表 5-4 明文要求；Configuration 参照实现有发） | `common_config.py:129-132` |
| E9-1 | `Task.device_id`/`Task.last_error` 从不填充（契约要求 `device_id` 非空）；`worker.last_error` 已有真实故障数据未上抛 | `service.py:680-689,708-714` |
| E9-2 | `Device.revision`/`PointMetadata.revision` = 全局 config_hash，表 7-8 明文「不是全局配置 Hash」。`Task.revision` 用运行期计数器**正确**，仅这两处违约 | `main.py:150,211` + `service.py:537,549` |
| E9-4 | 列表 `page_token` 为裸十进制偏移，未绑定调用者/过滤条件/数据快照（表 7-8 要求不透明游标） | `service.py:69-76` |
| E4-1 | GetEvents 缺「Task 状态变化 / 配置生效 / 发布失败」事件源（设计 7.3 声明） | `acquisition.py`/`publisher.py` 全部 `event()` 调用点 |
| E3-1 | P95/P99（`telemetry.percentiles()` 无调用方）、任务指标（`collector.task.*` 无生产者）、资源/队列 gauge、固定窗口发布均不可观测 | `telemetry.py:79-92,132`；`main.py:130` |
| F2-1 | 单设备计划应用失败杀全进程（`main.py:206-207`），与 §4.2.1「READY/DEGRADED」及 §8.8.1「设备间独立故障域」矛盾；`GetServiceStatus` 的 DEGRADED-on-errors 分支因此永不可达 | `main.py:206-207` vs `service.py:118-129` |
| D-a | reliable 计划层缺「宽行可满足 `max_samples_per_batch`」可行性校验，配置不合理时每周期硬失败 + 重连循环 | `runtime_config.py` / `batch_builder.py:122-123` |
| D-b | publish 被拒/编码失败杀死 `_poll_loop` 并触发整链路重连，背压被当协议故障处理 | `acquisition.py:415-426,155-156` |
| D-c | Outbox 同步 SQLite fsync（WAL+FULL）运行在事件循环内，违反设计行 2474「禁止阻塞主事件循环」 | `reliable_outbox.py:48-78`；`publisher.py:245,303` |
| C-d | `devices[].enabled`、subscribe/listen `interval` 过度返回 RESTART_REQUIRED（表 4-2 与表 9-3 两表冲突，需契约裁定） | `acquisition.py:727-732` |
| C-e | `name`/`description`/`configuration_id`/`farm_name` 等信息字段变更 → RESTART_REQUIRED | `main.py:66-80` |

#### P3（择要）

Diagnose 归 query 还是 control 需契约裁定；缺 D1 网络/端口阶段；`RuntimeError("device is not connected")` 映射 `INVALID_ARGUMENT` 应为 `FAILED_PRECONDITION`/`UNAVAILABLE`；`operation_id` 不落审计；GetCapabilities `protocols` 无按 Driver 能力细分（建议登记 C-GAP）；realtime 失败批双计 `unconfirmed`+`dropped`；`scope="service"` 返回含设备级指标；信号注册晚于配置等待期；缺 §4.2.2 入口 30s 硬超时；`ADSDriver.close_local()` 退出时未调用；GetServiceStatus 从不报 `RUNTIME_STOPPING`；Watch 额度预检竞态；事件游标密钥进程级；`_settle` 已落定时吞 `CancelledError`；`_supervise` 丢唤醒竞态；outbox/queue 容量口径 off-by-one；NATS close 超时路径跳过 `outbox.close()`；`reconfigure` 未归一化被意图覆写的 `plan.desired_state`（当前不可达，若接入热路径升 P2）；modbus 测试 teardown `Event loop is closed` 警告。

---

## 7. COL-UR → COL-UC → COL-TC 追溯矩阵

| 需求 | UC | SC | TC | 本轮结论 |
|---|---|---|---|---|
| UR-01 设备连接与健康管理 | UC-01 / UC-04 | SC-001, SC-008 | TC-01, TC-04 | **PASS WITH LIMITATIONS**（F2-1） |
| UR-02 采集任务管理 | UC-01 / UC-02 / UC-04 | SC-002, SC-004, SC-008 | TC-01, TC-02, TC-04 | **FAIL**（C-c 违反 UC-02-S03） |
| UR-03 动态测点采集与标准化 | UC-01 | SC-003 | TC-01 | **PASS WITH LIMITATIONS**（B3） |
| UR-04 采样数据发布 | UC-01 / UC-04 | SC-003, SC-008 | TC-01, TC-04 | **PASS WITH LIMITATIONS**（D-a/b/c） |
| UR-05 gRPC 服务接口实现 | UC-02 / UC-03 | SC-005, SC-006, SC-007 | TC-02, TC-03 | **PASS WITH LIMITATIONS**（E5-1/E6-1/E9-*） |
| UR-06 配置获取与安全 Reload | UC-02 | SC-004 | TC-02 | **FAIL**（C-b / C-c） |
| UR-07 模块生命周期与故障恢复 | UC-04 | SC-008 | TC-04 | **PASS WITH LIMITATIONS**（F4-*） |

异常分支覆盖：COL-UR01-E01/E02、COL-UR02-E01/E02、COL-UR03-E01/E02、COL-UR04-E01/E02、COL-UR05-E01/E02/DIAG/MET、COL-UR06-E01/E02、COL-UR07-E01/E02 —— 除 COL-UR06-E02（不混发点表，当前靠拒绝策略被动满足）外均有对应测试或代码路径证据；**UR_UC_TC_COVERAGE = INCOMPLETE**（C-c 使 UC-02-S03 验收项无法通过）。

---

## 8. 未关闭问题总表

| 级别 | 数量 | 是否阻断阶段 |
|---|---|---|
| P0 | **0** | — |
| P1 | **2**（C-b、C-c） | **是** |
| P2 | **16** | 否（但需整改） |
| P3 | **18+** | 否 |

关键接口不一致、非法权限、采样重复、可靠数据丢失、资源所有权失效五项均为 **0**。**Reload 非原子切换为 0**（四态语义与失败回滚正确），但 **Reload 热更分类不符合冻结设计（C-b/C-c）**。

---

## 9. 关联模块回归与既有失败区分

| 模块 | 范围 | 结果 | 相关性 |
|---|---|---|---|
| Collector | `tests/collector` | 97 passed | 本轮范围 |
| Core（协议 + 生命周期 + 架构） | `tests/core` | 506 passed | 受影响调用方回归，全绿 |
| Contracts（Collector/Common/SampleBatch） | `tests/contracts` | 213 passed / 1 failed | 失败 UNRELATED |
| Configuration ↔ Collector 运行配置集成 | `tests/configuration_service` | 含在 131 passed | 全绿 |
| Cross-module（NATS 链路 / Reload / Common RPC / 三协议） | `tests/cross_module` | 含在 131 passed | 全绿 |
| DCEMS OEM 契约 | `tests/contracts/test_dcems_vendor_contract.py` | 1 failed | **UNRELATED**（main 同态） |
| Seed 迁移 | `test_align_standard_seed.py` | 1 xfail | **UNRELATED** |
| Sink 鉴权 | `test_common_rpcs_require_authentication[sink]` | 1 xfail | **超范围**，移交 |

---

## 10. 最终阶段放行裁决

```ini
DESIGN_COMPLIANCE = FAIL
TASK_RUNTIME_CAS = PASS
DEVICE_OWNERSHIP = PASS
ADS_PROTOCOL = PASS
MODBUS_PROTOCOL = PASS
IEC104_PROTOCOL = PASS
ACQUISITION = PASS
SAMPLE_BATCH = PASS
NATS_REALTIME = PASS
JETSTREAM_RELIABLE = PASS
RELIABLE_OUTBOX = PASS
COMMON_RPC = PASS
COLLECTOR_RPC = PASS
CONFIGURATION_RELOAD = FAIL
OBSERVABILITY = PASS
DIAGNOSTICS = PASS
RESOURCE_LIFECYCLE = PASS

STATIC_CHECK = PASS
COLLECTOR_TEST = PASS
RELATED_MODULE_REGRESSION = PASS
REAL_PROTOCOL_INTEGRATION = PASS
UR_UC_TC_COVERAGE = INCOMPLETE

FROZEN_DESIGN_UNCHANGED = YES

COLLECTOR_ACCEPTANCE = NO
READY_FOR_SINK_IMPLEMENTATION = NO
```

### 裁决理由

**阶段不通过。** 依据任务结束条件，P1 生产缺陷必须判定阶段不通过；本轮存在 2 项 P1，且其中一项直接违反冻结设计的明文验收项：

1. **C-c**：设备组 / 点组 / 点表内容变更返回 `RESTART_REQUIRED`，而 `COL-UC-02` 工况 S03（设计行 1073）明文要求「有效周期或点表变化 → APPLIED」，表 4-2:1764-1765 与表 9-3:2745/2748/2751 亦同。这是 `CONFIGURATION_RELOAD = FAIL` 与 `UR_UC_TC_COVERAGE = INCOMPLETE` 的直接原因。
2. **C-b**：发布容量/TTL 与全部 metrics 参数变更返回 `RESTART_REQUIRED`，违反表 9-3:2735-2737、2741-2744 的安全 Reload 要求。

两项均属**冻结设计要求安全热更新却过度返回 RESTART_REQUIRED** 的实现缺口，正对应本轮任务指定的重点判断，答案为**是，存在**。其安全方向保守（拒绝而非混发），**不构成数据损坏或可靠数据丢失风险**，但违反冻结契约，须整改后复测。

**已达标面**（可作为复测基线）：任务运行期 CAS、四级许可与「手动 START 不越权启动禁用设备」、Watchdog 不复活 STOP、STOP 不假报、单设备唯一采集所有权、三协议真实集成、SampleBatch v4 身份与时间语义、Realtime/JetStream/Outbox 可靠性边界、20 项 RPC 与 Bearer 三档授权、Diagnose 分段诚实、启动不 READY 与退出暴露未释放资源 —— 全部经代码路径追踪 + 真实环境测试双重实证。

**未冒充 PASS 的项**：物理 PLC / netem / 100 台扩展工况 / 端到端 E2E 对账分别标 NOT_RUN 或 BLOCKED，未计入通过。

**移交事项**：C-b、C-c 需 ChatGPT 完成 Reload 热更机制整改（`reconfigure` 接入 Reload + 提交屏障；publisher/telemetry 参数热应用）；P2 清单见 §6.2；Sink 鉴权与 Seed 迁移按既有归属处理。整改完成后需重新执行本轮静态门禁与测试集，并复核 `UC-02-S03` 验收项。

**未启动 Sink Service 重构**，等待 ChatGPT 审核本报告并作最终放行裁决。
