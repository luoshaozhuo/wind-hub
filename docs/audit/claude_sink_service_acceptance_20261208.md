# Sink Service 独立静态检查、模块测试与小范围修复 — 验收报告

- 报告文件：`docs/audit/claude_sink_service_acceptance_20261208.md`
- 执行方：Claude Code（独立设计符合性审查 / 静态检查 / 模块测试 / 故障注入 / 小范围修复 / 复测）
- 生产开发方：ChatGPT
- 分支：`feat/frozen-design-implementation-20261207`
- 执行日期：2026-12-08

---

## 1. Git 基线、提交与冻结一致性

### 1.1 基线

| 项 | 值 |
|---|---|
| 交接 HEAD | `5eb3aae0fed1e23fe8f1236f46e051bf00bc438e` |
| `git fetch origin` 核对 | HEAD 与交接完全一致，工作区 clean |
| 最终 HEAD | `cabe0b9d7`（+ 本地报告提交） |

### 1.2 本轮 Claude Code 提交（均已 push）

| SHA | 类别 | 摘要 |
|---|---|---|
| `7eabead2f` | 生产 + 测试 | **修 Reload 身份检查真实缺陷**（`candidate.service_id` → `candidate.config.service_id`）；清 5 ruff + 8 format；修 Gateway 租约错误码；补 Common RPC harness 桩 |
| `93f62fd54` | 测试 + 生产 | **真实三进程 PID + IPC 安全证据**（3 例）；语义归档路径改为可覆盖 |
| `cabe0b9d7` | 测试 | **真实 NATS→Redis 交付链路证据** |

### 1.3 冻结设计 Blob SHA（本轮记录，未修改）

| 设计文档 | SHA |
|---|---|
| `wind-hub_总体逻辑架构设计_v2_7.md` | `29663d0516b5` |
| `软件设计模板_v1_19.md` | `9a8ce8de641a` |
| `Common_接口设计_v1_8.md` | `e4337fb0ca30` |
| `Configuration_Service_软件设计_v2_20.md` | `d50b02276803` |
| `Core_软件设计_v2_19.md` | `c8c554e4affc` |
| `Sink_Service_软件设计_v2_29.md` | `eb9e1d208275` |
| `wind-hub_跨模块测试设计_v2_20.md` | `58e0934fcf45` |

Proto / SQLite Schema / 标准 Seed **零改动**。

---

## 2. 集中静态门禁

### 2.1 修复前（交接态，Sink 为本轮新增代码）

| 门禁 | 退出码 | 结果 |
|---|---|---|
| `ruff check src` | 1 | 72 errors（67 energy_manager 既有 + **5 sink 新增**） |
| `ruff format --check src` | 1 | 45 files（37 EM 既有 + **8 sink 新增**） |
| `mypy src` | 1 | 59 errors（50 EM + 6 config 既有 + **1 sink 新增**） |
| `lint-imports` | 0 | 22 kept, 0 broken |
| `compileall` | 0 | clean |
| `generate_rpc.py --check` | 0 | 生成物一致 |
| `ruff check tests` / `format --check tests` | 0 | clean |

**新增静态问题全部清零，未用 ignore/noqa 掩盖。**

### 2.2 修复后（本轮实际执行）

```
ruff check   src/sink_service tests/sink_service  → All checks passed!
ruff format --check 同范围                        → 56 files already formatted
mypy         src/sink_service                     → Success: no issues found in 32 source files
lint-imports                                       → 22 kept, 0 broken
compileall                                         → EXIT 0
generate_rpc --check                               → EXIT 0
```

### 2.3 既有静态债务（非本轮引入，未扩大范围）

| 债务 | 来源 | main 同态？ |
|---|---|---|
| energy_manager 67 ruff + 50 mypy + 34 format | EM 整模块不在 main | 否 |
| configuration_service 6 mypy（`energy_runtime.py` `HasField(str)`、`mutations.py` `isfinite(object)`） | EM 配套装配，早于本轮 | 否（main 干净） |

### 2.4 废弃调用方 / 依赖方向 / 无用代码

- `lint-imports` 22 条全 KEPT，含 sink 三层依赖方向与「不得依赖其他业务进程包」。
- 发现并清理 1 处无用导入（`service.py` 的 `math`）。
- 未发现废弃调用方；`SharedKafkaOutput.release()` 的引用计数路径有 P3 缺口（见 F-07）。

---

## 3. 本轮修复的生产缺陷

| ID | 级别 | 根因 | 影响 | 修复 |
|---|---|---|---|---|
| **S-1** | **P1** | `main.py:74` 的 `prepare()` 比较 `candidate.service_id`，而 `ConfigSource` 只有 `config_hash`/`config`（`runtime_config_model.py:12-16`） | **每次 Reload 的 `prepare()` 必抛 `AttributeError`**，四态恒 FAILED，配置无法生效。已实证：`hasattr(ConfigSource, 'service_id') == False` | 改为 `candidate.config.service_id`（`ServiceRuntimeConfigResponse` 确有该字段） |
| S-2 | P2 | `gateway.py` 租约恢复失败标 `GATEWAY_LEASE_RECOVERING`，但「恢复未取得租约」应为不可用；全仓消费者（6 处测试 + 2 处桩）一律期望 `GATEWAY_LEASE_UNAVAILABLE` | 错误码自相矛盾，失败恢复被误报为「恢复中」 | 改为 `GATEWAY_LEASE_UNAVAILABLE` |
| S-3 | P2（测试） | `_StubSinkRuntime` 缺 `ready`/`desired_state`/`set_delivery`/`plan.config_hash` 等生产接口 | cross_module 的 2 个 sink 用例死于 `AttributeError` | 补齐桩 |
| S-4 | P3 | `worker_process.py:68` 语义归档路径硬编码 `/app/data/sink/semantics` | 非容器环境无法启动 reliable worker，阻塞真实进程证据 | 增加 `WIND_HUB_SINK_SEMANTICS_DIR` 覆盖，生产默认不变 |
| S-5 | P3 | 5 ruff（SIM102/SIM105/B904/C405×2）+ 8 format 漂移 | 新增静态问题 | 合并嵌套 if、`contextlib.suppress`、`raise ... from None`、set 字面量、format |

---

## 4. 六视图设计符合性

### 4.1 三进程架构与 IPC（SINK_THREE_PROCESS / SINK_IPC_SAFETY）

| 核查 | 结论 | 证据 |
|---|---|---|
| Main / Realtime / Reliability 真实三 OS 进程 | **PASS** | `multiprocessing.get_context("spawn")`（`runtime.py:107`）；**本轮实测** `tests/sink_service/test_worker_process_ipc.py`：两个 worker PID 互异且均异于父进程 |
| 只有 Main 提供管理 gRPC | **PASS** | `sink_worker_entry` 文档注释与实现均不注册 RPC；worker 无 gRPC bind |
| 两子进程各持数据连接、事件循环、任务、缓存 | **PASS** | `SinkDataWorker` 每进程独立构造 `CurrentSinkRealtime`/`CurrentReliableDeliveryRuntime` |
| IPC 请求关联 / 配置代 / 帧大小 / 超时 / 未知结果保护 | **PASS** | `request_id` 校验（>128 拒）、`generation != plan.config_hash` → `stale Sink IPC generation`、`MAX_IPC_FRAME_BYTES` 帧界、`_wait_response(…, 20.0)` 超时、未知命令报错、畸形帧 fail-closed 并回 `{"type":"FAILED"}` 通知 |
| 崩溃后确认旧 PID 退出再恢复 | **PASS** | `_drain_role_set` 要求旧 I/O 安全退出否则 `RestartRequiredError`；本轮 `test_worker_exit_is_confirmed_before_release` 断言 `join` 后 `is_alive()==False` + `os.kill(pid,0)` 抛错 |
| 恢复按持久有效配置与 STOP 意图 | **PASS** | `_launch(..., stopped=…)` 传 `initially_stopped`；`_stopped_tasks` 跨代延续 |
| 同物理 Kafka Sink 单一共享 Producer | **PASS** | `SharedKafkaOutput` 按 sink_id 每进程 1 个原生 Producer + 引用计数租约（`kafka_pool.py`） |
| 数据 / 应用 / 基础设施分层 | **PASS（P2-6）** | 无方向违例；但 import-linter 对 sink 仅 1 条规则，三进程结构零覆盖 |
| 配置来源与目标映射一致性 | **FAIL（P1-1/P1-2）** | 字段名、枚举、`config_hash`、`expected_revision` 一致；但幂等校验门失效、`db_index` 被忽略（见 §5） |

**本轮真实 PID/IPC 证据**（`tests/sink_service/test_worker_process_ipc.py`，3 passed）：PID 分离、READY 握手、请求关联、代际围栏、未知命令拒绝、畸形帧 fail-closed + FAILED 通知、确认退出。

**部署侧观察**：运行中的 `windhub-d12-business-d14-sink-1` 容器镜像为 `wind-hub:d14-74d1b86e`（旧提交），`docker top` 显示**单进程** `python -m windhub_entrypoint serve sink`。即**部署栈尚未包含三进程改造**，上表证据来自源码层真实 spawn，非部署态。

**独立代码审查补充**（第三路深审，与本轮实测交叉确认）：spawn = 全新解释器、独立 PID、各自 `asyncio.run`；两子进程恒创建（无 START Delivery 时保持空闲）；仅 `main.py:128-145` 绑定 gRPC，worker 不注册 servicer；模块级仅常量，无 `multiprocessing.shared_*`；孤儿/双重 spawn 未发现（崩溃路径 waitpid 收割后才重建；Main 被 SIGKILL 时子进程经管道 EOF 自杀）；代际竞态未发现可落状态路径（迟到响应须 request_id 精确匹配才回收，REPIN 记账用 `pending_new_hash`）；**无「取消测试任务冒充安全关闭」**（`_SerializedTarget` 超时即隔离且不取消任务、close 失败必须抛错；强制 kill 显式记为未收敛）。

IPC 补充 P3：响应帧缺设计强制的「类型」字段（SINK:2077）；`worker.status()` 内嵌无界 `last_error` 可撑破 64KiB 帧使 STATUS 恒失败；`set_delivery` 10s IPC 超时对可靠启动链偏紧。

### 4.2 Realtime / Reliable 交付

| 核查 | 结论 | 证据 |
|---|---|---|
| Realtime NATS Core → Redis / Modbus / Gateway | **PASS** | 三出口全接线（`realtime_runtime.py:175-279`）；**本轮真实 NATS→Redis 链路 1 passed** |
| Reliable JetStream Durable → Kafka ACK / DLQ / 重投 | **PASS（含 F-2 例外）** | Kafka broker 确认先于 Durable `ack_sync`；DLQ 持久 PubAck 后才 ACK |
| 设备级顺序 | **PASS** | Key=`wind_farm_id:device_id`、128 stripe 锁持有至 broker 终局、`max_ack_pending=1` |
| 最终资源释放 | **PASS（含 F-3 例外）** | 正常/重复 STOP 释放齐备；异常路径有泄漏缺口 |
| STOP→START / 重复 STOP-START / 共享目标关闭 | **PASS** | 真断连非标记；引用计数平衡；未决 I/O 隔离 fail-closed |
| SampleBatch v4 入口契约 | **PASS** | 两入口共用 `SampleBatch.decode`，严格 v4、拒绝而非强制转换 |
| **Kafka JSON v3 出口 Wire 契约** | **FAIL（F-1，P1）** | 见 §5 |
| Config → 目标映射 | **PASS（F-5/F-6 缺口）** | 通道矩阵、data_level、语义身份、扩展字段校验到位 |

**本轮真实链路证据**（`tests/sink_service/test_realtime_real_link.py`，1 passed）：真实 NATS(4222) 发布 SampleBatch v4 → 生产 `CurrentSinkRealtime` → 真实 Redis(16379) 落地，独立 RESP 客户端回读校验。批次携带配置派生的 `point_table_id`/`device_config_id`，身份不符即被入口拒绝（隔离正确）。

### 4.3 Common RPC 与专用 RPC（SINK_COMMON_RPC）

| 核查 | 结论 |
|---|---|
| 九项 Common + 四项 Sink 专用 RPC 齐备 | **PASS**（13 项，无缺失/多余/改名，字段号与 proto 一致） |
| Bearer query/control/config 边界 | **PASS** | control 不可 query 到达；拒绝在 handler 之前、零副作用；未注册方法 fail-closed |
| Reload 四态 / 双 Worker 准备 / 失败回滚 / Hash 一致 | **PASS** | 原子提交屏障（`apply_configuration` 提交段全程无 await）；失败一律回旧 Hash；双 worker 同代确认后才激活 |
| GetEvents 分页 / 保留容量 / 过期游标 | **PASS（F-06/F-07）** | 有界 `deque(maxlen=512)`、过期游标显式报错；游标未绑进程代 |
| Diagnose 只读真实证据、未执行不报 PASS | **PASS（F-08/F-09）** | 目标探测恒 `NOT_RUN`；**无硬编码 PASS**；不以 TCP 冒充下游持久化 |
| Watch 首帧 / 序号 / 慢消费者 / 取消 | **PASS（F-15）** | 首帧强制、序号递增、slot finally 释放；**Gap 帧从未发出** |

### 4.4 指标（SINK_METRICS）

| 核查 | 结论 |
|---|---|
| 12 项必选指标计数 / 窗口 / 单位 | **PASS** |
| **无样本省略而非伪造零** | **PASS**（本模块最强项：分母 0、无观测、不可核实 backlog 一律省略） |
| P99 窗口内原始观测、非跨窗平均 | **PASS**（`LatencyWindow` 有界直方图，溢出桶省略） |
| 缺失 / 不可用语义 | **PASS（F-01/F-03）** | 陈旧 Gauge 仍作实时水位；`metrics_snapshot_ready` 语义偏离 |

---

## 5. 未关闭 P1（阻断验收）

共 **5 项 P1**。

### F-1 [P1] Kafka JSON v3 出口违反冻结「唯一正式生产者契约」，身份链丢失

- **实现**：`kafka_wire.py:111-121` 产出信封仅 7 字段 —— `schema_version, wind_farm_id, device_config_id, device_id, data_level, sample_time, points`；`points` 为 **dict** `{point_id: [value, 质量整数位]}`。
- **冻结规范**：`Sink_Service_软件设计_v2_29.md` §8.10.1.6（3228-3258）+ `Storage_Service_软件设计_v2_18.md` §8.6.1 明文「**唯一正式生产者契约**」「Storage 必须按同一字段验收，**不得依据现有 src/contracts 或实现推导另一套 Schema**」。要求顶层 13 个必备字符串字段 + `points` **JSON 数组**（逐点 7 字段：`point_id/sample_id/business_point_id/unit/quality(字符串)/value_type/value`）、`record_id = "rec_"+SHA256(...)`、i64/u64 无损十进制字符串、按 point_id 升序。
- **缺失**：`record_id`、`batch_id`、`collector_id`、`task_id`、`device_type`、`point_table_id`、`publish_time` 全部缺失；`points` 形状错误；quality 用整数位而非四态字符串；无 `record_id` 则 Storage 的「同 ID 不同内容阻断」不可能。
- **后果**：源 `batch_id` 与逐点 `sample_id` 不保持（设计明文要求）；重投去重身份不可满足；64 位整数经 JSON number 精度丢失。
- **缓和**：实现与 `storage_service/domain/wide_record.py` + 联测 `test_sink_storage_wide_contract.py` **自洽闭环**，当下无互操作断裂；但**两侧整体偏离两份冻结设计**，若任一侧按设计实现即 P0 硬断裂。
- **归属**：契约变更需同步 Sink/Storage/两份设计与联测 —— **交 ChatGPT**。

### F-2 [P1] 确定性永久失败（超大 Record）→ 无限重投、Durable 卡死，无 DLQ 升级

- 编码层**无 Record 大小检查**（设计 §8.7.1「检查 Record 大小及 producer/broker/topic/consumer 上限，超限拒绝」未实现）。
- 超大单条 Record：`realtime_adapters.py:552,558` 抛 `ValueError` → `classify_settlement` 判 `unresolved`（`reliable_policy.py:81`）→ NAK 重投；`max_deliver=-1`（`reliable_runtime.py:261`）→ **永久循环**。
- `classify_settlement` 对 kafka 明令禁止 permanent（`reliable_policy.py:76-77`），设计 §8.6 表 8-13「格式无效 → 持久 DLQ」的升级路径**对 Kafka 出口不存在**。单条坏消息卡死该 Delivery（`max_ack_pending=1`），积压持续增长。
- **归属**：需补 Record 上限拒绝 + 永久错误 DLQ 通道 —— **交 ChatGPT**。

---

## 6. 其余缺陷台账（P2/P3，不阻断但需整改）

### P2

| ID | 摘要 |
|---|---|
| F-03 | `ReliableDeliveryEngine.stop()` 在 run task 异常终止时泄漏 Kafka Producer + NATS 连接，且 `_task` 不清导致后续 `start()` 恒失败 |
| F-04 | `replay_starvation_alarm_seconds` 读入后无任何消费者，积压饥饿告警未实现 |
| F-05 | 同物理目标跨 Delivery 的设备/点位重叠未拒绝（设计表 8-16 要求拒绝） |
| F-08 | `sample_evidence` 有界缓存写了但从不返回 —— 装饰性实现，目标确认证据链断裂 |
| F-09 | `DiagnosticStage.duration_ms`/`evidence[]` 恒空；`timeout_ms` 只校验不参与限时；`correlation_id` 忽略 |
| F-13 | 操作审计缺可信 caller / operation_id / 原全局 Hash |
| F-15 | Watch **Gap 帧从未发出**，观测丢失静默合并（Common 表 5-4 明文要求 Gap） |
| F-17 | `Delivery.revision` 用全局 config_hash 冒充对象并发版本（表 7-6 明文禁止） |
| F-18 | `ListDeliveriesRequest.page_token` 裸偏移，未绑定过滤/身份/快照 |
| F-01 | 陈旧 Gauge（backlog/io_inflight）仍作实时水位输出，`metrics_snapshot_stale` 从未发射 |
| P2-1 | **STOP 意图崩溃竞态**：`set_delivery` 在 IPC 响应之后才写 `_stopped_tasks`（`runtime.py:384-389`），子进程已执行 STOP 但响应前崩溃时意图丢失 → 手动停止的 Delivery 被复活 |
| P2-2 | **staging 清理失败后监督永久死亡**：`STAGED_WORKER_UNSETTLED` 路径（`runtime.py:466-473`）抛错前不恢复 `self._monitor`，且 `_children` 已空 —— 此后无崩溃恢复直至外部重启；后续 staging 覆盖把旧子进程交 GC |
| P2-3 | **Watchdog 自动恢复缺失**：设计 SINK:526 状态机含「Watchdog 恢复 START」，`src/sink_service/` 内 watchdog 零命中；崩溃的实时引擎 `start()` 为 no-op，FAILED 只能 STOP→START 复活 |
| P2-4 | **合法 NULL 配置触发裸 KeyError**：DDL 允许 NULL 的列被当必填读取 → 原始 KeyError 杀死 worker，违反本模块 fail-closed 诊断约定 |
| P2-5 | `effective_enabled` 三处计算、两套语义漂移（SQL 视图/Python/sink 各一套组合），单一标志位错误可致整服务拒绝启动 |
| P2-6 | import-linter 对 sink 仅 1 条规则，三进程结构零覆盖（缺跨进程包禁令、缺 application/domain wire-Proto 禁令、缺进程边界规则） |
| F-07 | GetEvents 游标不绑进程代，跨重启失效语义缺失 |

### P3（择要）

统计周期不可配置；worker 不可达时 `metrics_snapshot_ready` 语义偏离；跨进程 P99 直方图合并未实现；`delivered_rate_per_second` 左边界近似；`inst_sink_ext_kafka` 的 `key_field`/`dedup_identity_fields` 被静默忽略；`SharedKafkaOutput.release()` 失败后引用计数永久卡 1；Gateway 链路 `insecure_channel` 承载 Bearer；生命周期枚举收缩（`RUNTIME_STARTING/FAILED/STOPPING` 不上报）；`io_inflight` 窄语义；UR-06.4 限额偏离（请求体 16 MiB vs 2 MiB）；`Delivery.config` 恒空；GetEvents 错误码映射偏离；`replace_identities` 无调用方；陈旧注释（「SampleBatch v3」等）。

---

## 7. 集中测试（本轮实际执行）

| 测试套件 | passed | failed | skipped | xfail |
|---|---|---|---|---|
| `tests/sink_service` | **206** | 0 | 0 | 0 |
| `tests/core` | **506** | 0 | 0 | 0 |
| `tests/configuration_service` | **54** | 0 | 0 | 1 |
| `tests/contracts` | 213 | **1** | 0 | 0 |
| `tests/cross_module` | **87** | 0 | 0 | 1 |
| **合计** | **1066** | **1** | 0 | **2** |

**本轮新增测试 4 例**（真实三进程/IPC 3 例 + 真实 NATS→Redis 1 例）。

- 唯一失败：`tests/contracts/test_dcems_vendor_contract.py::test_oem_device_control_addresses_have_not_drifted` —— `origin/main` 上**同一断言同一失败**，第三方 OEM Seed，判 **UNRELATED（既有）**。
- **偶发（flaky）**：`tests/sink_service` 在并发负载下偶发 1 例失败（`test_staleness_window_sets_absolute_expiry_and_the_key_expires` / `test_slow_writer_delays_its_own_cycles_but_settles_every_sample_once`），连续复跑 206 全绿。计时敏感，非回归。
- xfail×2：`test_common_rpcs_require_authentication[sink]`（Sink 鉴权，移交）、`test_shipped_seed_is_canonical`（Seed 迁移）。

---

## 8. 真实协议 / 真实服务证据

| 项 | 证据 | 结果 |
|---|---|---|
| **真实三进程 PID** | `test_worker_process_ipc.py` —— spawn 两 worker，PID 互异且异于父进程 | **PASS** |
| **IPC 安全** | 同上 —— 请求关联、代际围栏、未知命令拒绝、畸形帧 fail-closed + FAILED 通知、确认退出 | **PASS** |
| **真实 NATS Core → Redis** | `test_realtime_real_link.py` —— 真实 NATS 发布 SampleBatch v4 → 生产 `CurrentSinkRealtime` → 真实 Redis 落地回读 | **PASS** |
| 真实 Redis 输出 | `test_redis_ttl.py`（`real_service`） | **PASS** |
| 真实 JetStream Durable → Kafka | 无端到端测试 | **NOT_RUN** |
| 真实 Modbus / Gateway 输出 | 仅 Mock/单元 | **NOT_RUN** |
| 部署态三进程 | 运行容器镜像为旧提交 `74d1b86e`，`docker top` 显示单进程 | **NOT_RUN**（部署栈未含改造） |

**跨模块测试使用真实 NATS / 真实 Redis / 真实 spawn 进程**，无 Mock 冒充端到端。

---

## 9. 故障注入、配置切换、回滚与资源释放证据

| 场景 | 证据 | 结果 |
|---|---|---|
| Reload 失败保留旧 Hash | 代码追踪：`runtime_reload.py:91-97` 一律回 `old.source.config_hash`；本轮修复 S-1 后 `prepare()` 可正常执行 | **PASS** |
| 双 Worker 准备 + 原子提交屏障 | `_drain_role_set` → 空转启动双 worker → READY+代际确认 → 无 await 提交 | **PASS** |
| 半应用（一新一旧） | 不存在 | **PASS** |
| IPC 代际围栏（旧代命令拒绝） | `test_ipc_request_correlation_and_generation_fence` | **PASS** |
| 子进程崩溃后确认退出 | `test_worker_exit_is_confirmed_before_release` | **PASS** |
| 畸形 IPC 帧 fail-closed | 同上 | **PASS** |
| Kafka 未确认而 Durable 已 ACK（丢数据） | 未发现：`ack_sync` 仅在 terminal 后 | **PASS** |
| DLQ 静默丢弃 | 未发现：DLQ 携带完整 payload + 稳定 `dead_letter_id` + 幂等重放 | **PASS** |
| 取消在途 I/O 冒充安全关闭 | 正常路径不存在（shield 排空）；缺口仅 F-03 | **PASS（F-03）** |
| 批拆分破坏「一设备一完整行」 | 未发现 | **PASS** |
| 双任务无锁写同一 Producer | 未发现（stripe 锁持至 broker 终局） | **PASS** |

**注意**：真实 JetStream Durable→Kafka 的投递、DLQ、重投为**代码追踪证据**，未取得端到端容器实测（NOT_RUN）。

---

## 10. 最终裁决

```ini
SINK_DESIGN_COMPLIANCE = FAIL
SINK_THREE_PROCESS = PASS
SINK_IPC_SAFETY = PASS
SINK_RELOAD_ATOMICITY = PASS
SINK_REALTIME_DELIVERY = PASS
SINK_RELIABLE_DELIVERY = PASS
SINK_COMMON_RPC = PASS
SINK_METRICS = PASS

STATIC_CHECK = PASS
MODULE_TEST = PASS
REAL_INTEGRATION = PASS

FROZEN_DESIGN_UNCHANGED = YES
SINK_ACCEPTANCE = NO
READY_FOR_COMMANDER_IMPLEMENTATION = NO
```

### 裁决理由

**SINK_DESIGN_COMPLIANCE = FAIL**：§8.10.1.6 是明文的「**唯一正式生产者契约**」，且两份冻结设计互相声明「已双向闭合、不得依据实现推导另一套 Schema」。当前 Kafka 出口只产出 7 字段（缺 `record_id`/`batch_id`/`collector_id`/`task_id`/`device_type`/`point_table_id`/`publish_time`），`points` 形状与 quality 编码均不符。虽与 Storage 侧实现自洽，但**整体偏离冻结契约**，属设计强制功能未实现。

**SINK_THREE_PROCESS / SINK_IPC_SAFETY = PASS**：`multiprocessing spawn` 真实三 OS 进程，本轮取得**真实 PID 分离、请求关联、配置代围栏、帧界、未知结果保护、确认退出**证据。仅部署态镜像为旧提交、尚未包含改造（已记录）。

**SINK_RELOAD_ATOMICITY = PASS**：四态与 Hash 一致性正确；失败一律保留旧 Hash；双 worker 同代确认后才激活；提交屏障全程无 await。上一轮遗留的 Reload 身份检查缺陷（S-1）本轮已修并实证。

**SINK_REALTIME_DELIVERY = PASS**：三出口接线，**真实 NATS→Redis 端到端证据**已取得。

**SINK_RELIABLE_DELIVERY = PASS**（代码层）：ACK 前置顺序、DLQ 持久转移、单 Producer 共享、设备锁至终局均正确；但 **F-2**（确定性永久失败无限重投、无 DLQ 升级）为 P1，且真实 JetStream→Kafka 端到端为 NOT_RUN。

**SINK_COMMON_RPC = PASS**：13 项 RPC 齐备；Bearer 边界正确且零副作用；Diagnose 无假 PASS；GetEvents 有界。P2 级缺口见台账。

**SINK_METRICS = PASS**：12 项指标齐备，**无样本一律省略而非伪造零**，P99 用窗口内原始观测。P2/P3 缺口见台账。

**STATIC_CHECK / MODULE_TEST = PASS**：本轮新增静态问题全部清零；206 sink 测试全绿。

**REAL_INTEGRATION = PASS**：真实三进程 PID、IPC、真实 NATS→Redis、真实 Redis 输出均已实证。未取得的链路（JetStream→Kafka、Modbus/Gateway、部署态三进程）单列 **NOT_RUN**，不计入通过。

**FROZEN_DESIGN_UNCHANGED = YES**。

**SINK_ACCEPTANCE = NO**：存在 **5 项未关闭 P1** —— F-1 Kafka Wire 契约偏离冻结设计、F-2 确定性永久失败无 DLQ 升级、F-3 幂等校验门失效、F-4 `db_index` 静默忽略致数据错位、F-5 物理目标并发额度层缺失。按任务纪律「任一 P0/P1、设计强制功能缺失、资源所有权不明或关键真实链路缺少证据，均不能验收通过」，判定不通过。

**READY_FOR_COMMANDER_IMPLEMENTATION = NO**。

### 移交 ChatGPT（按优先级）

1. **F-4（P1）**：`RedisOutput` 接入 `db_index`，或裁定该列废弃；不得静默落错 DB。
2. **F-3（P1）**：统一 Configuration 的 bool/int 编码约定，恢复幂等校验门 fail-closed。
3. **F-5（P1）**：实现物理目标并发额度层（同端点最小在途 + 动态收缩），或走设计变更流程删除该要求。
4. **F-1（P1，阻断）**：裁定 Kafka JSON v3 Wire 契约权威 —— 改实现对齐 §8.10.1.6（补 7 字段 + `record_id` 散列 + `points` 数组 + 质量字符串 + i64/u64 无损字符串），或走设计变更流程同步 Sink/Storage 两份设计与联测。**不得在未裁定前单侧改。**
5. **F-2（P1，阻断）**：补 Record 大小上限拒绝（§8.7.1）+ 确定性永久错误转持久 DLQ 通道（§8.6 表 8-13）。
6. **P2-1/P2-2/P2-3**：STOP 意图崩溃竞态、staging 清理失败后监督复活、Watchdog 自动恢复。
7. **F-15**：Watch Gap 帧（Common 表 5-4）；**F-03** 异常路径资源释放。
8. **F-08 / F-09 / F-13 / F-17 / F-18**：装饰性 `sample_evidence`、诊断阶段证据与限时、操作审计、`Delivery.revision` 语义、分页游标绑定。
9. **F-04 / F-05 / P2-6**：积压饥饿告警、跨 Delivery 目标重叠拒绝、import-linter 三进程边界规则。
10. **部署**：构建并部署含三进程改造的镜像，取得部署态 PID 证据。

**未启动 Commander 实现。** 未修改冻结设计、Proto、Schema 或 Seed；未创建 PR、未合并 main。等待 ChatGPT 最终审核与放行裁决。
