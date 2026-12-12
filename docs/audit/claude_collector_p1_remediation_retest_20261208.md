# Collector P1 整改独立复测报告

- 报告文件：`docs/audit/claude_collector_p1_remediation_retest_20261208.md`
- 前序报告（历史证据，**未修改**）：`docs/audit/claude_collector_independent_acceptance_20261208.md`（`065f48797`，结论 `COLLECTOR_ACCEPTANCE = NO`）
- 执行方：Claude Code（独立复测 / 静态校验 / 测试 / 局部修复）
- 生产整改方：ChatGPT（4 个提交）
- 分支：`feat/frozen-design-implementation-20261207`
- 执行日期：2026-12-08

---

## 1. 基线、提交与冻结设计 SHA

### 1.1 Git 基线

| 项 | 值 |
|---|---|
| 交接 HEAD | `0d835e5d3f398aba4d424ec811911b03b78fda11` |
| 实际核对 | `git fetch origin` 后 HEAD 与交接完全一致，工作区 clean |
| 最终 HEAD | `a4903044f3dd87fe59f55207e0bf24d0903239df` |

### 1.2 ChatGPT 整改提交（4 个）

| SHA | 摘要 | 对应 |
|---|---|---|
| `b6338f867` | safely hot-replace changed device plans during Reload | **C-c** |
| `de49d34c7` | hot-apply bounded publisher and telemetry resource policy | **C-b** |
| `9c46f16ae` | fix Configuration DNS and per-module hostname/IP/port/startup contract | 部署地址契约（含产线语义改动，见 F6） |
| `0d835e5d3` | reject reliable wide-row limits before accepting Reload | D-a（上轮 P2） |

变更面：`src/collector/{application/{acquisition,batch_builder,telemetry}.py, infrastructure/{runtime_config.py, adapters/outbound/{publisher,reliable_outbox}.py}, main.py}` + `deploy/USAGE.txt`。**无 Proto / SQLite Schema / 标准 Seed 改动。**

### 1.3 本轮 Claude Code 新增提交（5 个，均已 push）

| SHA | 类别 | 摘要 |
|---|---|---|
| `03e91ab8d` | 生产+测试 | 移除 asyncio 私有访问（mypy 门禁红）、清 lint、刷新因热更而过时的断言、补发布器热更回归 |
| `0b5293149` | 生产+测试 | **R-02** 复活死稳定 worker、**R-03** 复用在途 stop；补 `switch_task_state` 测试 |
| `68f320f41` | 生产+测试 | **F1** 受理挂起后重校验传输界限，不再把不可投递批次持久化 |
| `82c1e6277` | 测试 | **UC-02-S03 真实协议 APPLIED 证据**（真实 Modbus TCP 对端） |
| `a4903044f` | 生产+测试 | **F2 部分/F3** `max_staleness_s` 与 `metrics_enabled` 真正生效 |

### 1.4 冻结设计 SHA（前后一致，未修改）

| 设计文档 | 本轮 | 上轮 | 一致 |
|---|---|---|---|
| `Collector_软件设计_v2_27.md` | `85d268e43a66` | `85d268e43a66` | ✓ |
| `Core_软件设计_v2_19.md` | `c8c554e4affc` | `c8c554e4affc` | ✓ |
| `Configuration_Service_软件设计_v2_20.md` | `d50b02276803` | `d50b02276803` | ✓ |
| `Common_接口设计_v1_8.md` | `e4337fb0ca30` | `e4337fb0ca30` | ✓ |
| `wind-hub_总体逻辑架构设计_v2_7.md` | `29663d0516b5` | `29663d0516b5` | ✓ |

---

## 2. C-c 采集计划热更新（10 项核查）

| # | 核查项 | 结论 | 证据 |
|---|---|---|---|
| 1 | 设备组 / 点组 / PointTable 内容变化安全 APPLIED | **PASS** | `switch_task_state`（`acquisition.py:695-870`）按 `stable/replaced/retired` 三分类热重建；`_static_signature` 只拦真正静态项 |
| 2 | 新 Driver 不得在旧 Session 安全关闭前建立冲突连接 | **PASS** | 构造（纯配置解析，三协议 `__init__` 无网络 I/O）→ 停**全部** retired（`_settle()` 后才 `driver.close()`）→ 才 `start()` |
| 3 | 未变化设备不重建 Driver、保留运行期 Task 意图 | **PASS**（R-02 已修） | `base == desired` 判 stable，复用 worker/driver；`intents`/`revisions` 以 `dict` 复制后 `setdefault` 保留。**原缺陷 R-02**：死稳定 worker 只 `_wake.set()` 不 `start()` → 已修（`0b5293149`） |
| 4 | 新旧 PointTable ID / 设备身份 / 样本不得混合 | **PASS** | `_on_samples` 在单次表达式内取 `plan.point_table_id/device_config_id` 并传 `sink.publish`；旧 worker 停产后才起新 worker。真实协议实证见 §5.2 |
| 5 | 旧 I/O 未结束时不得释放资源或虚报成功 | **PASS** | `stop()` 内 `_settle()` 先于 `driver.close()`；停机超时 → `ISOLATED` + `RuntimeError`，manager 回 `FAILED` + 旧 Hash |
| 6 | 候选构造失败 / 旧 close 失败 / 新 start 失败时正确回退 | **PASS WITH LIMITATIONS** | 构造失败不触碰旧资源；close 失败回滚重启 settled 旧 worker 并保留旧 `_workers`/Hash。遗留 **R-04**（回滚无逐步容错，P2 SUSPECTED）与 **R-05**（候选 driver 泄漏不撤销，P3） |
| 7 | 部分失败不得出现旧 Hash 与新采集计划的不受控混合 | **PASS** | 全程持 `CollectorAcquisition._lock`；**提交屏障内零 `await`、零网络 I/O**（`apply_runtime` 与提交段均为同步 `def`），符合设计 §4.4.1「不跨 await 暴露半份活动配置」 |
| 8 | STOP / Watchdog / ReadPoints / InterrogateDevice 与 Reload 并发 | **PASS**（R-03 已修） | 同锁串行；`submit_*` 进 `_operations` 由 `stop()` gather。**原缺陷 R-03**：`switch_task_state` 覆盖 `self._stopping[key]` → 已修（`0b5293149`） |
| 9 | Task 许可与运行期 CAS 不得被热更新绕过 | **PASS** | `permitted` 源自 `task.effective_enabled and item.enabled`；`next_state` 必须 `permitted and intent=="START"`；`_task_revisions` 跨 Reload 连续、失效时 bump |
| 10 | UC-02-S03 真实协议 APPLIED 证据 | **PASS（本轮补证）** | 上轮 P1 关闭前**零测试**（R-01）。本轮补 `switch_task_state` mock 级 4 例 + **真实 Modbus TCP 2 例**，见 §5.2 |

**C-c 结论：机制层已整改，且经真实协议实证。** 上轮「违反 UC-02-S03」的定性**已解除**。

---

## 3. C-b Publisher / Metrics 热更新（10 项核查）

### 3.1 发布器 5 参数（queue_capacity / max_samples_per_batch / max_batch_bytes / max_staleness_ms / enqueue_timeout_s）

| # | 核查项 | 结论 | 证据 |
|---|---|---|---|
| 1 | queue_capacity 增大、缩小与排队数据边界 | **PASS** | 原地改 bound，不新建 Queue、零搬移零乱序；`pending()` 镜像供预检 |
| 2 | Outbox 未确认批次超候选容量时拒绝 | **PASS** | `ReliableOutbox.validate_capacity` 在 commit 前 `COUNT(*)` 比对，以 durable 行计 |
| 3 | 缩容不得使已有不可变批次失效 | **PASS（F1 已修）** | **原缺陷 F1**：`pack` 后在 `_queue_space` 上挂起，Reload 期间缩容 → 超限批次被持久受理后 encode 失败、无 PubAck 退役 → 持久行永久滞留。已修（`68f320f41`）：受理前以活界限重 encode，超限**整事件拒绝、不持久化** |
| 4 | max_staleness_ms / enqueue_timeout_s 对新批次真实生效 | **PASS** | TTL 在 `pack` 时盖进 `SampleItem`；deadline 在每次准入活读 |
| 5 | Reliable batch_id/sample_id、PubAck、重启恢复不变 | **PASS** | 热更不触碰身份与 Outbox schema；`Nats-Msg-Id` 仍为原 `batch_id` |

### 3.2 Metrics 6 参数

| 参数 | 真实生效？ | 消费点 |
|---|---|---|
| `metrics_event_capacity` | **真** | `deque(maxlen=)` 重建裁剪 |
| `metrics_windows_s` | **半真** | 窗口合法性与桶 TTL 变；无发布循环消费 |
| `metrics_enabled` | **真（F3 已修）** | 原仅门禁 `metrics()`；**已修**（`a4903044f`）`window_metrics()` 同受门禁 |
| `metrics_max_staleness_s` | **真（F2 部分已修）** | 原硬编码 `15.0`；**已修**绑到活值 |
| `metrics_publish_interval_s` | **纯装饰** | 全仓库无调度循环读取 → **未关** |
| `metrics_pending_capacity` | **纯装饰** | 不存在 pending 队列 → **未关** |

| # | 核查项 | 结论 |
|---|---|---|
| 6 | 6 个 metrics 参数实际生效 | **PARTIAL FAIL** — 2 个已修，2 个纯装饰，1 个半真 |
| 7 | 不得仅修改字段值而未改变真实运行机制 | **FAIL** — `metrics_publish_interval_s` / `metrics_pending_capacity` 仅存储 |
| 8 | 固定窗口发布不存在是否影响 C-b 关闭 | **影响，阻断** — 设计 §8.8.3 明文要求固定窗口发布内容（`collector_id`/`boot_id`/窗口边界/schema）；`telemetry.fixed_window()` 与 `MetricsSubjectPort` 仍无生产调用方（上轮 E3-1 未关） |
| 9 | Publisher 更新失败时旧配置旧资源仍有效 | **PASS WITH LIMITATIONS** — `publisher.reconfigure` 内部「先检后提」原子；但 publisher→telemetry 跨组件不回滚（**F5**，P2 潜伏，被 `validate_policy` 前置校验掩盖） |
| 10 | APPLIED / FAILED / RESTART_REQUIRED 四态与 Hash 一致性 | **PASS** — 失败与 RESTART_REQUIRED 一律回 `old.source.config_hash`（`runtime_reload.py:90-97`），符合 §9.3.4 |

**C-b 结论：发布器侧 PASS；Metrics 侧 FAIL。** F2/E3-1 未关，C-B_METRICS_HOT_RELOAD 不能放行。

---

## 4. 关联回归与静态门禁

### 4.1 静态门禁（Collector 范围）

| 门禁 | 命令 | 退出码 | 结果 |
|---|---|---|---|
| Ruff check | `python3 -m ruff check src/collector tests/collector tests/cross_module` | **0** | All checks passed |
| Ruff format | `python3 -m ruff format --check src/collector tests/collector tests/cross_module` | **0** | 56 files already formatted |
| mypy | `python3 -m mypy src/collector` | **0** | Success: no issues found in 18 source files |
| import-linter | `lint-imports` | **0** | Contracts: 22 kept, 0 broken |
| compileall | `python3 -m compileall -q src tests scripts` | **0** | clean |
| Proto 一致性 | `python3 scripts/generate_rpc.py --check` | **0** | 生成物一致，工作区无 diff |

**整改引入的静态缺陷（本轮已修）**：`de49d34c7` 的 `_ResizableBatchQueue` 访问 `asyncio.Queue` 私有内部 `_wakeup_next`/`_putters`/`_queue` → **mypy 3 errors**（门禁红）；另有 4 ruff + 2 format。已由 `03e91ab8d` 清除（改为公开 `put_nowait`/`get_nowait` 镜像；`_wakeup_next(_putters)` 为死代码——发布全用 `put_nowait`，准入由 `_admission_lock` 把守，`_putters` 恒空）。

全仓 mypy/ruff 仍有 energy_manager / sink_service 既有失败（75 ruff + 49 mypy），对照 `origin/main` 基线判 **UNRELATED**，不在本轮范围。

### 4.2 测试集

| 测试集 | passed | failed | xfail | 备注 |
|---|---|---|---|---|
| `tests/collector` | **113** | 0 | 0 | 接手时 103；本轮 +10 |
| `tests/contracts` | 213 | **1** | 0 | DCEMS OEM，**UNRELATED**（main 同态） |
| `tests/core` | **506** | 0 | 0 | 1 条 teardown 警告（上轮 P3 在案） |
| `tests/cross_module` | **83** | 0 | **1** | 含真实协议热更 2 例 |
| `tests/configuration_service` | **50** | 0 | **1** | Seed 迁移 xfail |
| 真实协议（`tests/core/protocol -m real_service`） | **35** | 0 | 0 | ADS/Modbus/IEC104 |
| `tests/cross_module/acquisition_delivery` | **5** | 0 | 0 | 真实 NATS/JetStream |
| **合计** | **1005** | **1** | **2** | |

接手时全量为 946 passed / 2 failed；本轮修复后 1 failed（既有 UNRELATED）+ 2 xfail（sink 鉴权、Seed 迁移，均既有）。

**修订的过时断言**（任务允许范围内，且是生产契约正确变化所致）：
- `test_static_signature.py::test_publish_capacity_change_is_still_classified_by_its_column` —— 上轮为「钉死容量仍被静态签名观察」而写；C-b 使容量/TTL/metrics 成为安全热更后，该断言**正确地过时**。已改为反向断言（12 参数均不得强制重启），并补 `delivery_mode` 仍需重启的对照。

**未修改任何正确生产契约以迎合测试。**

---

## 5. 真实协议集成与故障注入证据

### 5.1 环境

NATS/JetStream（Docker `nats:2.10-alpine` + `windhub-nats-1`）、Kafka、Redis、TDengine、Configuration、Collector、Sink、Gateway、Storage、Commander、DG、DCEMS 全栈在跑。ADS（pyads 回环）/ Modbus TCP（`ModbusMockServer` 真实 FC）/ IEC104（c104/hat 真实栈）三协议对端为真实协议实现。物理 PLC、netem、100 台扩展工况 **NOT_RUN**（无硬件 / 无 root），不冒充 PASS。

### 5.2 UC-02-S03 真实协议 APPLIED 证据（本轮新增）

`tests/cross_module/configuration_runtime/test_collector_hot_reload_real_protocol.py`（`82c1e6277`），`pytestmark = [cross_module, real_service, modbus]`：

1. **`test_point_table_change_is_applied_against_a_real_modbus_peer`** —— 真实 Modbus TCP 会话下，`switch_task_state` 由 `pt_old_table_v1`（speed+power）切到 `pt_new_table_v1`（speed）：
   - Reload **不抛异常**（APPLIED 语义）；
   - `workers[key].plan.point_table_id == "pt_new_table_v1"`；
   - 旧 `ModbusDriver` 已 `is_open() == False`，新 driver 建立（`len(drivers) == 2`）；
   - 发布批身份集合恰为 `{pt_old_table_v1, pt_new_table_v1}` —— **每代各用自身身份，零混合**。
2. **`test_unchanged_plan_keeps_the_live_real_session`** —— 同一计划二次 Reload：`workers[key] is original`、`len(drivers) == 1` —— **未变化设备不重建 Driver**。

结果：**2 passed**。

### 5.3 其他故障注入证据（本轮新增）

| 场景 | 证据 | 结果 |
|---|---|---|
| 缩容 vs 受理在途 Reliable 批次 | `test_shrink_cannot_strand_a_reliable_batch_packed_before_admission` | 超限事件**整批拒绝**，Outbox 仅存合法行 |
| 缩容低于已入队批次 | `test_shrink_below_queued_batches_is_rejected_and_keeps_old_policy` | 拒绝且旧策略仍在 |
| 缩容低于已入队批传输界限 | `test_shrink_below_pending_transport_limits_is_rejected` | 拒绝 |
| 容量扩大准入更多批次 | `test_capacity_growth_admits_more_batches_without_restart` | APPLIED |
| 样本上限热更（realtime 拆分 / reliable 拒绝） | `test_sample_limit_change_takes_effect_on_new_batches` | 行为随新界限 |
| TTL 热更到达新批次 | `test_staleness_change_takes_effect_on_new_batches` | `SampleItem.max_staleness_ms` 为新值 |
| reliable 准入 deadline 热更 | `test_enqueue_timeout_change_takes_effect_on_admission` | 活读、按时超时 |
| 队列镜像不破坏 `join()` 记账 | `test_pending_mirror_preserves_queue_join_accounting` | 平衡保持 |
| 未变化设备保留 driver 与意图 | `test_unchanged_device_keeps_driver_and_task_intent` | 复用 + 手动 STOP 不复活 |
| 点表切换不混合身份（mock 级） | `test_point_table_change_replaces_session_without_mixing_identity` | 各代各身份 |
| 死稳定 worker 复活（R-02） | `test_stale_stable_worker_is_restarted_after_reload` | 修复后 `_monitor` 恢复、转 RUNNING |
| 复用在途 stop（R-03） | `test_switch_reuses_an_inflight_stop_instead_of_doubling_it` | `_stopping[key] is inflight`、`closes == 1` |
| metrics 开关门禁（F3） | `test_metrics_enabled_gates_window_metrics_too` | 两视图同禁 |
| gauge 新鲜度活界限（F2 部分） | `test_gauge_freshness_uses_the_configured_staleness_bound` / `..._without_restart` | 绑定活值 |

---

## 6. 其他核查

### 6.1 冷启动：Configuration 不可用 vs 确定性非法 DTO —— **PASS**

`main.py:108-122`：

```python
while True:
    try:
        initial = await get_runtime_config(...)
        break
    except (grpc.RpcError, OSError, TimeoutError) as exc:
        _LOG.warning("Collector is waiting for Configuration: %s", exc)
        await asyncio.sleep(delay); delay = min(10.0, delay * 2)
# Invalid Configuration DTO is a deterministic error, not a DNS outage.
plan = collector_plan(initial.config)
```

- **瞬时不可达**（`grpc.RpcError`/`OSError`/`TimeoutError`）→ 有界指数退避 0.5→10s 反复等待，**不 READY、不读本地快照**。
- **确定性非法 DTO**（`collector_plan` / 参数解析 / 身份校验抛 `ValueError`/`KeyError`）→ 在**重试环之外**抛出 → 进程退出 1，**不进入无限重试**。

与 `deploy/USAGE.txt` 第 7 条声称一致。

### 6.2 单设备失败报告 DEGRADED —— **PASS**（上轮 F2-1 已由 `9c46f16ae` 修复）

`main.py:270-271` 现为 `_LOG.warning("Collector degraded devices: %s", ...)`，不再 `raise RuntimeError`；`GetServiceStatus` 的 `acquisition.errors → RUNTIME_DEGRADED` 分支（`service.py:118-129`）由此变得可达。上轮记录的「死分支 + 杀全进程」已闭合。

### 6.3 `deploy/USAGE.txt` 地址契约 —— **PASS**（1 处文档瑕疵）

逐项对照 `deploy/compose.yaml` / `deploy/configuration.yaml`：

| 声称 | Compose 实际 | 结论 |
|---|---|---|
| `CONFIGURATION_ENDPOINT=configuration:50051` | `compose.yaml:6,34` 一致；`configuration.yaml:6` `port: 50051` | ✓ |
| Configuration 监听为 bind 地址非客户端地址 | `hostname: configuration` | ✓ |
| 业务 hostname：collector-realtime / collector-reliable / sink / storage / commander / energy-manager / gateway-g1 / gateway-g2 / data-generator | `compose.yaml:61,76,91,107,123,139,156,175,194` 逐一相同 | ✓ |
| G1 用 `plant_control` 上 `G1_PLANT_IP`；G2 用 `device_field` 上 `G2_DEVICE_IP` | `compose.yaml:169-170,188-189` | ✓ |
| NATS 内部 DNS `nats`；Kafka `kafka:9092`（Controller 9093）；Redis `redis`；TDengine `tdengine` | `compose.yaml:213,223,229-233,246,256` | ✓ |
| 管理 gRPC 监听 host/port 由 `serv_*` Runtime DTO 下发 | 与总体设计 §6.1 一致 | ✓ |
| 启动顺序：先校验 `SERVICE_ID`/`CONFIGURATION_ENDPOINT`，有界退避，确定性非法 DTO 拒绝 READY | 见 §6.1 | ✓ |

**文档瑕疵（P3，未改）**：`deploy/USAGE.txt:139` 含**字面 `\n`**（`不得使用已废止的\nexpected_revision/CAS 字段`），应为真实换行。属独立文档排版缺陷；本轮任务授权为「审计」非「修改文档」，按文档只读边界记录不改。

### 6.4 上轮 P2/P3 台账处置

**未判定为已解决**，仅登记本轮新证据：

| 上轮项 | 本轮状态 |
|---|---|
| C-b / C-c（P1） | 机制已整改；C-c 已闭，C-b 只闭发布器侧（见 §3） |
| D-a reliable 宽行预检 | 由 `0d835e5d3` 加入计划期校验；**遗留 F4**：只查 `max_samples_per_batch` 不查 `max_batch_bytes`、只查 START 设备 |
| E3-1 指标不可观测（P95/P99、任务指标、固定窗口发布） | **未关**（见 F2） |
| B3 poll 读失败不发失败周期、B8 GI 半程样本丢弃、E5-1 Diagnose duration/evidence、E6-1 Watch 无 Gap、E9-1 Task.device_id/last_error、E9-2 Device.revision=config_hash、E9-4 裸偏移游标、E4-1 事件源缺位、F2-1、D-b/D-c、C-d/C-e | **均未关**，维持上轮定级 |
| F2-1 单设备失败杀进程 | **已由 `9c46f16ae` 修复**（见 §6.2） |
| C-d 设备 enabled / subscribe interval 过度重启 | **已随 C-c 闭合**（现走热重建） |

### 6.5 本轮新发现问题

| ID | 级别 | 判定 | 摘要 | 状态 |
|---|---|---|---|---|
| **F1** | **P1** | CONFIRMED | 缩容热更作废受理在途 Reliable 批次 → 持久行永久滞留、阻断后续传输界限热更 | **已修** `68f320f41` + 回归 |
| **F2** | **P1** | CONFIRMED | `metrics_publish_interval_s`/`metrics_pending_capacity` 纯装饰热更；固定窗口发布整条链路缺失（E3-1） | **未关**（`metrics_max_staleness_s` 半边已修） |
| **R-02** | P2 | CONFIRMED | 死稳定 worker 只唤醒不重启 → 设备永久停采却报 APPLIED | **已修** `0b5293149` + 回归 |
| **R-03** | P2 | CONFIRMED | `switch_task_state` 覆盖 `_stopping`，并发双 stop、丢失未落定 I/O 所有权 | **已修** `0b5293149` + 回归 |
| **F3** | P2 | CONFIRMED | `metrics_enabled` 门禁不一致（`window_metrics()` 不受控） | **已修** `a4903044f` |
| F4 | P2 | CONFIRMED | 宽行预检漏 `max_batch_bytes`、漏 STOP 设备 | 未关 |
| F5 | P2 | CONFIRMED（潜伏） | publisher→telemetry 跨组件热更不回滚；被 `validate_policy` 前置校验掩盖 | 未关 |
| F6 | P2 | CONFIRMED | `9c46f16ae` 以 `docs(deploy)` 之名改动产线语义（放松 `validate_policy`、改变启动失败语义、降级启动） | 记录，建议独立提交+说理 |
| R-04 | P2 | SUSPECTED | 失败回滚无逐步容错 | 未关 |
| F7 | P3 | CONFIRMED | 扩容不唤醒 `_queue_space` 等待者；lost-wakeup 窗口 | 未关 |
| R-05/R-06/R-07/R-08 | P3 | — | 候选 driver 泄漏、非超时 close 不标 ISOLATED、`_errors` 无条件清空等 | 未关 |
| F8/F9/F10 | P3 | CONFIRMED | `max_staleness_ms` 0 值兜底不一致、无 spool 跳过容量校验、窗口重配不即时裁剪 | 未关 |
| D-1 | P3 | — | `deploy/USAGE.txt:139` 字面 `\n` | 记录 |

---

## 7. 最终裁决

```ini
C_B_PUBLISHER_HOT_RELOAD = PASS
C_B_METRICS_HOT_RELOAD = FAIL
C_C_ACQUISITION_HOT_RELOAD = PASS
RELOAD_ATOMICITY = PASS
RELOAD_ROLLBACK = PASS
RELIABLE_DATA_INTEGRITY = PASS
TASK_INTENT_AND_CAS = PASS
DEPLOYMENT_ADDRESS_CONSISTENCY = PASS

COLLECTOR_STATIC_CHECK = PASS
COLLECTOR_REGRESSION = PASS
REAL_PROTOCOL_INTEGRATION = PASS
FROZEN_DESIGN_UNCHANGED = YES

COLLECTOR_ACCEPTANCE = NO
READY_FOR_SINK_IMPLEMENTATION = NO
```

### 裁决理由

**C-c 已关闭**：设备组 / 点组 / PointTable 内容变化现走热重建，提交屏障内零 `await`、零网络 I/O，旧 Hash 保留、ISOLATED 语义成立，并已给出**真实 Modbus TCP 对端的 APPLIED 证据**（UC-02-S03 满足）。上轮「违反 UC-02-S03」的定性解除。本轮另修复该路径两个确认级 P2（R-02 死稳定 worker、R-03 所有权丢失）。

**C-b 部分关闭**：发布器 5 参数（容量 / 批界限 / TTL / 准入 deadline）真实热更生效；受理在途竞态 F1（P1，可靠数据完整性）已修并有故障注入回归。

**C-b 指标侧仍 FAIL，构成未关闭 P1**：

1. `metrics_publish_interval_s` 与 `metrics_pending_capacity` **仅存储、无任何运行机制消费** —— 直接违反本任务核查项 7「不得仅修改字段值而未改变相应的真实运行机制」，亦违反设计「不得虚报已生效」。
2. 设计 §8.8.3 要求的**固定窗口指标发布整条链路仍不存在**（`telemetry.fixed_window()` / `MetricsSubjectPort` 无生产调用方，无 `boot_id`/schema 消息）。按核查项 8 的裁定要求，本报告明确判定：**该缺失阻断 C-B_METRICS_HOT_RELOAD 关闭**，因其为设计明文必备能力而非可选项。

依任务结束条件「**未关闭 P1 时不得放行 Sink**」，故：

**COLLECTOR_ACCEPTANCE = NO，READY_FOR_SINK_IMPLEMENTATION = NO。**

其余维度（采集计划热更、Reload 原子性、可靠数据完整性、任务意图与 CAS、部署地址一致性、静态门禁、关联回归、真实协议集成、冻结设计不变）**全部 PASS**。P0 = 0。

**未启动 Sink Service 重构**，等待 ChatGPT 审核本报告并作最终放行裁决。

### 移交 ChatGPT

1. **F2（P1）**：为 `metrics_publish_interval_s` / `metrics_pending_capacity` 建立真实运行机制（周期发布调度 + pending 有界队列），并落地设计 §8.8.3 固定窗口发布内容；或按契约裁定将二者从「安全 Reload」清单中移出。
2. **F4**：宽行计划预检补 `max_batch_bytes`，并覆盖运行期由 STOP 提升为 START 的设备。
3. **F5**：`apply_runtime` 跨组件热更的回滚对称性（publisher 已提交、telemetry 失败时应回退 publisher 策略）。
4. **F6**：`9c46f16ae` 的产线语义改动（`validate_policy` 放宽、启动失败语义、降级启动）建议独立提交并补说理。
5. 上轮 P2/P3 台账维持原定级，未因本轮复测自动关闭。
