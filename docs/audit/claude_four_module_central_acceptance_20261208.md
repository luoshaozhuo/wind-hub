# wind-hub 四模块集中静态检查、独立测试与小范围修复 — 验收报告

- 报告文件：`docs/audit/claude_four_module_central_acceptance_20261208.md`
- 执行方：Claude Code（独立设计符合性复核 / 静态检查 / 测试 / 故障注入 / 小范围修复 / 复测）
- 生产开发方：ChatGPT
- 分支：`feat/frozen-design-implementation-20261207`
- 执行日期：2026-12-08
- 覆盖模块：Core、Configuration Service、EnergyManager、Collector

---

## 1. Git 基线、提交与文件差异

### 1.1 基线

| 项 | 值 |
|---|---|
| 交接 HEAD | `1f582e4445e0e2f6de197695a6fe3611f71c6922` |
| `git fetch origin` 核对 | HEAD 与交接完全一致，工作区 clean，无他人并行提交被覆盖 |
| 最终 HEAD | `21f514333adcd8b94d8bf2e58be52a3ce49bbe17` |

### 1.2 ChatGPT 提交（16 个，自上轮 `c7b2bfa17`）

| 范围 | SHA | 摘要 |
|---|---|---|
| **Collector Metrics**（12） | `b9ec93044` `01f0f3975` `cf2b2e5b5` `b63efbea6` `fb5553509` `704496e47` `340746c32` `ba89aadff` `9554158e9` `d9edb06e1` `0f954ab0e` `1f582e444` | 固定窗口指标 NATS 发布、生命周期接线、P95/P99、活调度、MetricsSubjectPort、farm 主题钉扎 |
| **Configuration Restore**（2） | `2baf4bd05` `52f6748ce` | 上传移出全局锁；原子切换时游标失效 |
| **EnergyManager WatchHub**（2） | `413c2a3dd` `b45e54c38` | 有界队列准入前过滤；无匹配设备帧抑制 |

文件差异（`c7b2bfa17..1f582e444`）：6 文件 +270/−27 —— `metrics_publisher.py`（新增 177 行）、`collector/main.py`、`collector/.../grpc/service.py`、`configuration_service/backup.py`、`configuration_service/server.py`、`energy_manager/.../watch_hub.py`。

### 1.3 本轮 Claude Code 提交（5 个，均已 push）

| SHA | 类别 | 摘要 |
|---|---|---|
| `a2f0e807b` | 静态 | 清零本轮新引入的 ruff/format 错误（metrics_publisher SIM102/SIM105、main.py I001、server.py 与测试 format） |
| `54503b86f` | 测试 | **真实 NATS 固定窗口指标投递验证**（4 例，硬性证据） |
| `836c7d7c2` | 测试 | **Configuration Restore 并发故障注入**（4 例：上传不阻塞读/不持锁/切换串行化/并发 Restore） |
| `02a42b04d` | 测试 | Collector Reload `apply_runtime` 失败回滚故障注入 |
| `21f514333` | 测试 | **EM WatchHub 订阅隔离测试**（5 例，覆盖核查项 1-5） |

### 1.4 冻结设计 Blob SHA（前后一致，**未修改**）

| 设计文档 | 起始 | 最终 | 一致 |
|---|---|---|---|
| `wind-hub_总体逻辑架构设计_v2_7.md` | `29663d0516b5` | `29663d0516b5` | ✓ |
| `软件设计模板_v1_19.md` | `9a8ce8de641a` | `9a8ce8de641a` | ✓ |
| `Common_接口设计_v1_8.md` | `e4337fb0ca30` | `e4337fb0ca30` | ✓ |
| `Configuration_Service_软件设计_v2_20.md` | `d50b02276803` | `d50b02276803` | ✓ |
| `Core_软件设计_v2_19.md` | `c8c554e4affc` | `c8c554e4affc` | ✓ |
| `EnergyManager_软件设计_v2_23.md` | `a2f782c14844` | `a2f782c14844` | ✓ |
| `Collector_软件设计_v2_27.md` | `85d268e43a66` | `85d268e43a66` | ✓ |
| `wind-hub_跨模块测试设计_v2_20.md` | `58e0934fcf45` | `58e0934fcf45` | ✓ |
| `wind-hub_容器化部署系统设计_v2_14.md` | `963fb92eaca1` | `963fb92eaca1` | ✓ |

Proto / SQLite 标准 Schema / 标准 Seed **零改动**。

---

## 2. 分模块设计符合性

### 2.1 Core（本轮无新增生产提交 → 回归 + 设计符合性）

| 视图 | 结论 | 证据 |
|---|---|---|
| 三协议 Driver/Session | **PASS** | ADS 59 / Modbus 62 / IEC104 71 真实协议全绿 |
| 构造 / 连接 / 点表初始化 / 更新 / 关闭 | **PASS** | `tests/core/protocol` 契约与集成用例 |
| 取消后原生 I/O 所有权 | **PASS** | ADS `_own/_wait` shield、Modbus `_execute` shield + `invalidate()`、IEC104 `_isolate()`；`tests/core/protocol/*/test_concurrency.py` |
| 超时 / 未知结果 / 禁止盲目重发 | **PASS** | Modbus 写 echo 校验、UNKNOWN 不自动重发 |
| 连接失败 / 关闭失败 / 部分清理 / ISOLATED | **PASS** | `ADSResourceUncertainError`、IEC104 `_isolate` |
| PointTable 身份 / 类型化 DTO / 协议地址 / 单位 | **PASS** | `Point`/`PointTable` 强类型校验；`semantic_identity` 内容寻址 |
| 线程池 / Watchdog / 观测 / 诊断资源 | **PASS** | `tests/core/lifecycle` 全绿 |
| RuntimeReloadManager 异常与取消边界 | **PASS** | Collector/Configuration 调用方回归全绿 |
| 调用方兼容 | **PASS** | Collector、Commander、Gateway 相关回归无新增失败 |

**真实协议测试分层（不得混同）**：
- 独立真实协议对端：**35 passed**（`tests/core/protocol -m real_service`，ADS/Modbus/IEC104 真实栈回环）
- 同库回环 / Mock 单元：`tests/core` 其余 **471** 例
- **实际 PLC 硬件：NOT_RUN**（无物理设备）
- **netem 网络劣化：NOT_RUN**（需 root）

`mypy src/core` → **Success: no issues found**。Core **无 P0/P1**。

### 2.2 Configuration Service

**重点：`DatabaseTransfer.restore()` / `RestoreDatabase()`**

| # | 故障注入场景 | 静态追踪 | 运行时证据 | 结论 |
|---|---|---|---|---|
| 1 | 慢速上传期间并发 `GetServiceRuntimeConfig` 读旧完整配置 | ✓ | **`test_upload_does_not_block_reads_of_the_old_database`** | **PASS** |
| 2 | 上传不完整 / 非法 Header / 错误 SHA / 非法 Schema → 原库不变 | ✓ | `test_restore_mutation_safety.py`（字节一致 + Hash 不变） | **PASS** |
| 3 | 上传期间其他查询不被整段持锁阻塞 | ✓ | **`test_upload_does_not_hold_the_global_lock`** | **PASS** |
| 4 | 替换阶段读写正确串行化 | ✓ | **`test_swap_serializes_reads_between_old_and_new_database`**（只观察到完整旧/新快照） | **PASS** |
| 5 | 替换成功后 Writer 重放缓存与分页游标立即失效 | ✓ `52f6748ce` | `resources.py` 页令牌 HMAC key 轮换 + config_hash 绑定 | **PASS** |
| 6 | 替换失败后原库与全局 Hash 保持有效 | ✓ | `test_restore_post_replace_verification_failure_rolls_back`（真实回退 + 字节一致） | **PASS** |
| 7 | 并发 Restore 不出现部分库或错误游标 | ✓ | **`test_concurrent_restores_leave_one_complete_database`** | **PASS** |
| 8 | 进程终止 / 异常路径不遗留不受控临时文件 | ✓ 异常路径清理 | SIGKILL 残留 **NOT_RUN**（见 F3） | **PASS WITH LIMITATIONS** |
| 9 | WAL / Checkpoint / 文件替换 / 回滚保护 | ✓ `wal_checkpoint(TRUNCATE)` 显式校验 | `test_restore_mutation_safety.py`（busy 拒绝） | **PASS** |
| 10 | 恢复不隐式触发其他业务 Service Reload | ✓ 仅 in-process 状态监听 | — | **PASS** |

**特别检查（回调异常一致性）**：**未发现「数据库已回滚但运行缓存已失效」的危险态**。`swap → verify → invalidate()` 全在同一锁内，任一失败回退后缓存/游标状态均为保守侧（只可能过度失效，不可能出现缓存有效而数据已换）。

复核面：Bootstrap、CRUD 原子事务（`BEGIN IMMEDIATE` 内校验 + Hash + commit）、Farm/Task/Device 关联、全局 Hash（**无缓存，每次读事务内重算**）、管理员 Bearer（`_require_admin` 常量时间比较）、Common 九项 —— 均 **PASS**。

**缺陷**：

| ID | 级别 | 摘要 | 状态 |
|---|---|---|---|
| C-F1 | **P2** | 已确认写入丢弃窗口：上传期间 `UpdateResources` 可提交并 ACK，切换时被静默丢弃，且重放缓存已清使 `request_id` 重试也无法取回旧响应 | 未关 |
| C-F2 | P3 | `on_restored` 部分失败 + 回退会削弱 `request_id` 幂等并误标错误码 | 未关 |
| C-F3 | P3 | 无启动期孤儿临时文件 GC（`.configuration-restore-*` / `.configuration-rollback-*`），SIGKILL 后残留至多 512 MB | 未关 |
| C-F4 | P3 | `journal_mode=DELETE` 结果未校验；rename 后无父目录 fsync（均由已校验的 `wal_checkpoint(TRUNCATE)` 兜底） | 未关 |
| C-F5 | P3 | 恢复校验仅 SQLite 级，不跑跨资源契约；契约违规库会阻塞后续 `UpdateResources` | 未关 |
| C-F6 | P3 | 恢复后不重跑 `_sync_own_bootstrap`；缺失 `serv_configuration` 身份行的库通过 `_check_db` 但下次启动硬失败 | 未关 |

**无 P0/P1。CONFIGURATION_REAUDIT = PASS。**

### 2.3 EnergyManager —— 重点 WatchHub

**核查项逐条**：

| # | 核查项 | 结论 | 证据 |
|---|---|---|---|
| 1 | DEVICE 订阅仅返回授权设备数据 + 同轮公共计算记录 | **PASS** | 过滤在准入前（`watch_hub.py:87-99`）；calculation 不做设备过滤 = 设计语义 |
| 2 | 不匹配设备不占订阅队列、不挤出合法数据 | **PASS** | `filtered is None` 直接 `continue`，**从不触碰队列**；`test_nonmatching_device_never_consumes_a_queue_slot` |
| 3 | 无匹配设备的 Allocation 不发空业务帧 | **PASS** | `watch_hub.py:138-139` 空判定；`test_allocation_without_matching_device_emits_no_frame` |
| 4 | FARM 订阅不跨 Farm 泄露 | **PASS** | 准入 + 发射双层；`test_farm_statistics_never_crosses_farms` |
| 5 | 非法 Filter / 设备 ID / Topic 明确拒绝 | **PASS（4 处 P3）** | INVALID_ARGUMENT / PERMISSION_DENIED / RESOURCE_EXHAUSTED 齐备；`test_illegal_topic_filter_and_scope_are_rejected` |
| 6 | 慢订阅 / 溢出 / Gap / 断连 / 取消收敛 | **PASS（1 处 P3 分类错）** | 丢旧 + Gap + `count_known=True`；节流误分类为 overflow |
| 7 | 关闭后监听 / 过滤 / 计数资源全释放 | **PASS** | `finally` 内 `_listeners.discard` + `_losses.pop` + `_selectors.pop` |
| 8 | **Reload 后旧订阅授权和数据隔离不得失效** | **FAIL（P1）** | 见下 |
| 9 | 多订阅者并发发布不阻塞控制周期 | **PASS** | `put_nowait` + 丢旧，永不 await 订阅者 |
| 10 | 完整控制周期 / P/Q 分配 / Commander 在途 / 控制权限回归 | **PASS** | `tests/energy_manager` **113 passed / 1 skipped** |

**P1（阻断）**：`watch_hub.py:131-143` 用 `selected.device_ids`（**订阅时刻冻结快照**）过滤；`grpc_service.py:348-354` 在每次 Watch 调用时取当时 `prepared.dto` 并冻结进 selector（`watch_hub.py:199`）。`replace_generation` 更新引擎设备集，但**既有订阅的 selector 无任何重评或终止路径**。配置收窄后，被移除（失权）设备的数据继续流向旧订阅 —— **违反 Common §5.5.3 表 5-4「权限撤销、订阅对象失权 → 不再发送失权对象数据；`PERMISSION_DENIED` 结束流」**。

**P2**：`include_*` 掩码把 proto3 默认 `false` 当显式意图执行（设计 7.2.1 明文禁止），默认 filter 下 DEVICE 订阅收不到表 7-4/7-8 承诺的「同轮全场公共输入和关键中间量」；且与空帧抑制叠加后默认订阅的分配帧全静默。

**P0 整改存量**：优化权重投影、Optional 数值安全、功率守恒、算法注册与策略选择、滤波管道、固定时槽与重复周期抑制 —— **全部 INTACT（CONFIRMED，有测试）**；P/Q 联合可行性、不可逆控制指令与 UNKNOWN —— **INTACT 但 SUSPECTED**（无直接测试护栏）。

**ENERGY_MANAGER_REAUDIT = FAIL**（P1 未关）。

### 2.4 Collector —— 最高优先级

#### 6.1 Metrics 固定窗口发布（18 项）

| # | 核查项 | 结论 | 证据 |
|---|---|---|---|
| 1 | UTC 固定窗口边界正确、不重复不误拼 | **PASS** | `closed = int(time.time()) // base * base`；半开 `[start, end)`；单观测单桶 |
| 2 | 真实 `collector_id`/`boot_id`/窗口 ID/schema/起止/计数增量/分子分母 | **PASS** | `boot_id = uuid4().hex` 每进程一次；`window_id = {boot_id}:{start}:{end}` |
| 3 | 不平均 P95/P99、不伪造零 | **PASS** | NATS 载荷**不含百分位**；空窗不发射；分母无效时整对省略 |
| 4 | `metrics_publish_interval_s` 改变实际调度周期 | **PASS** | 每轮活读 `telemetry.publish_interval_s` |
| 5 | 热更后不继续等旧间隔 | **PASS** | `refresh()` 置 `_changed`，在途 `wait_for` 立即返回 |
| 6 | `metrics_pending_capacity` 真正限制待发量 | **PASS** | 有界 deque + 丢旧 + `pending_dropped` 记账 |
| 7 | 缩容正确处理积压并记录丢弃 | **PASS** | `_collect` 尾部按活容量裁剪 |
| 8 | `metrics_max_staleness_s` 控制过期 | **PASS** | 单调时钟比较 + `pending_expired` |
| 9 | `metrics_windows_s` 改变聚合窗口 | **PASS** | `base = min(...)` / `horizon = max(...)` 每轮活读 |
| 10 | `metrics_enabled` 禁用后不发旧数据 | **PASS WITH LIMITATION（F4）** | 禁用期清 pending + 水位推进；但禁用期计数照常入桶，重启用首窗泄漏 |
| 11 | `metrics_event_capacity` 控制事件保留 | **PASS** | `deque(maxlen=)` + reconfigure 重建裁剪 |
| 12 | NATS 断开/重连/失败不阻塞 PLC 采集 | **PASS** | 独立任务；connect 3s / publish 2s / flush 3s 全有界；异常吞掉计数 |
| 13 | 失败不污染 Reliable SampleBatch Outbox | **PASS** | 零共享：独立连接、独立 subject、独立 deque，不触及 outbox |
| 14 | Stop/Reload/退出无任务或连接泄漏 | **PASS** | `stop()` 唤醒 + await + finally 关连接（3s 有界） |
| 15 | Farm 变化旧 Pending 不用新 Subject | **PASS** | subject 在**入队时钉扎**；`test_farm_change_pins_the_subject_at_enqueue` |
| 16 | `MetricsSubjectPort` 有真实生产调用方 | **PASS** | `main.py:169` → `acquisition.py:683/877` 的 `update_site` |
| 17 | GetMetrics 窗口/采样时间/单位/P95-P99 口径 | **PASS（3 处 P3）** | 窗口校验、`sampled_at` 语义、P95/P99 窗口内原始秩取值 |
| 18 | Subject 符合冻结主题与订阅约定 | **PASS WITH LIMITATION** | 见下 |

**第 18 项说明**：实现为 `windhub.metrics.{site_id}.{collector_id}`。项目 NATS subject 家族是 `wh.*`（`SampleBatch.subject()` = `wh.rt.batch…`/`wh.hist.batch…`，Configuration DDL CHECK 亦锁 `wh.rt.batch`/`wh.hist.batch`）。但设计 UR-04 R-05 明文「样本与独立 Metrics 采用**各自 Subject**」，§8.5 只说「发往指标 Subject」而**全库无任何文档冻结 metrics subject 格式**。故不构成契约违约，但命名家族不一致（`windhub.*` vs `wh.*`）应由契约所有方裁定统一。

**§8.8.3「固定窗口发布内容」完全符合性：满足。** `collector_id`、`boot_id`、窗口边界、schema 版本、计数增量、分子分母六项齐备，另加 `site_id`/`delivery_mode`/`window_id`（§8.5 要求的唯一窗口标识）。

**真实 NATS 证据**：`tests/cross_module/acquisition_delivery/test_metrics_nats_real_link.py`（4 例，`real_service` + `docker`），驱动生产 `CollectorMetricsPublisher` 并解码真实 wire 载荷：字段全检、UTC 对齐、分子分母无伪造零、pending 丢旧记账、farm 主题钉扎、禁用不发布。**REAL_NATS_METRICS_INTEGRATION = PASS。**

#### 6.2 Reload 事务性

| 核查 | 结论 | 证据 |
|---|---|---|
| Publisher / Metrics / 采集计划 / 活动 Hash 生效一致 | **PASS** | `apply_runtime` 在 `switch_task_state` 提交闸门内同步执行 |
| **Publisher 成功、Telemetry 失败** | **PASS** | `main.py:224-240` 异常分支**同时回退** publisher 与 telemetry 至旧参数 |
| 回滚后旧容量/旧窗口/旧事件队列/旧采集计划有效 | **PASS** | `test_failed_runtime_policy_rolls_back_the_acquisition_plan`（旧代仍为 owner 且 RUNNING） |
| 四态与 Hash 一致 | **PASS** | 失败/RESTART_REQUIRED 一律回 `old.source.config_hash` |
| 无新旧 PointTable 混合 | **PASS** | 上轮真实 Modbus `UC-02-S03` 证据在案 |

**COLLECTOR_RELOAD_ROLLBACK = PASS。**

#### 6.3 Reliable 与 C-c 回归

上轮证据保留，本轮受影响测试复跑：

| 项 | 结论 |
|---|---|
| Reliable 批容量缩容与在途准入 | **PASS**（`test_shrink_cannot_strand_a_reliable_batch_packed_before_admission` 等） |
| PubAck / Outbox 恢复 / 身份不变 | **PASS** |
| 设备组、点组、PointTable 热重建 | **PASS** |
| 真实 Modbus TCP `UC-02-S03` | **PASS**（`test_collector_hot_reload_real_protocol.py` 2 例） |
| Task START/STOP、CAS、死 Worker 恢复、Stop 所有权 | **PASS** |

**F4 单独判定 —— 仍 OPEN**：`runtime_config.py:172-181` 的宽行预检
- ✅ 覆盖 `max_samples_per_batch`
- ❌ **未覆盖 `max_batch_bytes`**
- ❌ **仅检查 `desired_state == "START"` 设备**，STOP→START 可绕过

按任务要求「不能因为本轮增加了 Metrics 就自动关闭 F4」，**F4 维持 OPEN（P2）**。

**COLLECTOR_RELIABLE_DATA = PASS。**

---

## 3. 六视图核查结论

| 视图 | Core | Configuration | EnergyManager | Collector |
|---|---|---|---|---|
| 功能（完整性/算法/边界/异常） | PASS | PASS | PASS（P1 在授权生命周期） | PASS |
| 模块（职责/目录/依赖/Port-Adapter/资源所有者） | PASS | PASS | PASS | PASS（`MetricsSubjectPort` 有真实实现与调用） |
| 运行（状态机/生命周期/异步/取消/超时/回滚） | PASS | PASS | PASS | PASS |
| 数据（DTO/Hash/时间戳/身份/持久化/一致性） | PASS | PASS（Hash 每读事务重算，无缓存） | PASS | PASS（`boot_id`/`window_id` 真实） |
| 接口（Common 九项/专用 RPC/Proto/鉴权/错误语义） | PASS | PASS | PASS | PASS |
| 物理（容器/进程/网络/DNS/端口/启动顺序） | PASS | PASS | PASS | PASS |

跨设计协调（总体 / Common / Configuration / Core）：**PASS**。唯一协调缺口是 metrics Subject 命名家族（`windhub.*` vs `wh.*`），因设计未冻结 metrics 格式，登记为契约裁定项。

---

## 4. 集中静态门禁

### 4.1 正式命令与退出码

| 命令 | 退出码 | 结果 |
|---|---|---|
| `python3 -m ruff check src/core src/configuration_service src/energy_manager src/collector` | 1 | 78 errors（75 energy_manager + 3 collector）→ **3 collector 为本轮新引入，已清零** |
| `python3 -m ruff format --check src/core src/configuration_service src/energy_manager src/collector` | 1 | 39 files（37 energy_manager + `metrics_publisher.py` + `configuration_service/server.py`）→ **后两者为本轮新引入，已清零** |
| `python3 -m mypy src/core src/configuration_service src/energy_manager src/collector` | 1 | 52 errors（50 energy_manager + 6 configuration_service）→ **collector/core = 0** |
| `lint-imports` | **0** | Contracts: 22 kept, 0 broken |
| `python3 -m compileall -q src tests scripts` | **0** | clean |
| `python3 scripts/generate_rpc.py --check` | **0** | 生成物一致，工作区无 diff |
| `python3 -m ruff check tests` | **0** | All checks passed |
| `python3 -m ruff format --check tests` | 1 | 1 file（`test_restore_mutation_safety.py`，本轮新引入）→ **已清零** |

### 4.2 修复后复核

```
ruff check  src/core src/configuration_service src/collector tests → All checks passed!
ruff format --check 同范围                                → 451 files already formatted
mypy src/collector src/core                              → Success: no issues found in 88 source files
```

### 4.3 既有静态债务来源与基线比对

| 债务 | 来源 | 与 `origin/main` 同态？ | 本轮引入？ |
|---|---|---|---|
| energy_manager 75 ruff + 50 mypy + 37 format | EnergyManager 整模块是本分支新增（**main 上不存在 `src/energy_manager`**） | **否**（main 无此模块） | **否**（早于本轮） |
| configuration_service 6 mypy（`energy_runtime.py` `HasField(str)`、`mutations.py` `isfinite(object)`） | EnergyManager 配套装配代码，早于本轮 | **否**（main 的 configuration_service mypy 干净，8 文件） | **否**（早于本轮，上轮已在案） |
| Collector 3 ruff + 1 format | 本轮 metrics 提交 | — | **是 → 已清零** |
| tests 1 format | 本轮 restore 提交 | — | **是 → 已清零** |

**新增静态错误已全部清零，未以 UNRELATED 规避。** energy_manager / configuration_service 既有债务按任务要求「报告原始来源与是否本轮引入」处理，不擅自扩大范围重构其他模块。

---

## 5. 集中测试

| 测试套件 | passed | failed | skipped | xfail |
|---|---|---|---|---|
| `tests/core` | **506** | 0 | 0 | 0 |
| `tests/configuration_service` | **54** | 0 | 0 | 1 |
| `tests/energy_manager` | **113** | 0 | 1 | 0 |
| `tests/collector` | **114** | 0 | 0 | 0 |
| `tests/contracts` | 213 | **1** | 0 | 0 |
| `tests/cross_module` | **87** | 0 | 0 | 1 |
| **合计** | **1087** | **1** | **1** | **2** |

唯一失败：`tests/contracts/test_dcems_vendor_contract.py::test_oem_device_control_addresses_have_not_drifted`（`highBit` 期望 1 得 0）—— 在 `origin/main` 上**同一断言同一失败**，涉第三方 `third_party/dc-ems/.../data.json`。判 **UNRELATED（既有）**，且属标准 Seed / 第三方发布物，不在修复权限内。

xfail×2：`test_common_rpcs_require_authentication[sink]`（Sink 鉴权，本轮不启动 Sink 重构）、`test_shipped_seed_is_canonical`（Seed 1.0.0 迁移，EM 集成阻断项）。skip×1：EnergyManager 硬件相关。

### 真实协议 / 真实服务 / 故障注入证据

| 项 | 证据 | 结果 |
|---|---|---|
| ADS 独立真实协议 | `tests/core/protocol/ads` | **59 passed** |
| Modbus TCP 真实 FC | `tests/core/protocol/modbus` | **62 passed** |
| IEC104 真实 c104/hat 栈 | `tests/core/protocol/iec104` | **71 passed** |
| 真实 NATS Core + JetStream | `tests/cross_module/acquisition_delivery`（Docker `nats:2.10-alpine`） | **9 passed** |
| **真实 NATS Metrics 固定窗口** | `test_metrics_nats_real_link.py`（本轮新增，解码真实 wire 载荷） | **4 passed** |
| **Configuration Restore 并发故障注入** | `test_restore_concurrency.py`（本轮新增） | **4 passed** |
| **Reload `apply_runtime` 失败回滚** | `test_switch_task_state.py`（本轮新增） | **1 passed** |
| **EM WatchHub 订阅隔离** | `test_watch_isolation.py`（本轮新增） | **5 passed** |
| 真实 Modbus `UC-02-S03` 热重建 | `test_collector_hot_reload_real_protocol.py` | **2 passed** |

**跨模块测试全部使用真实启动的生产实现与真实第三方服务**（真实 NATS/JetStream、真实三协议栈、真实 SQLite 文件），无 Mock 冒充全链路。

**NOT_RUN（不冒充 PASS）**：实际 PLC 硬件、netem 网络劣化、100 台扩展工况、SIGKILL 后临时文件残留、完整 `NO_MOCK_FULL_CHAIN` E2E 三出口对账（属 Sink 重构后验收）。

---

## 6. 缺陷清单（等级 / 根因 / 修复 / 复测）

### 6.1 本轮已修复

| ID | 级别 | 根因 | 修复 | 复测 |
|---|---|---|---|---|
| S-1 | P3 | metrics_publisher 新代码 4 ruff + 1 format；`configuration_service/server.py` 与 restore 测试 format | `a2f0e807b` 合并嵌套 if、`contextlib.suppress`、import 排序、format | ruff/format 全绿，无语义变化 |

### 6.2 未关闭 —— 交 ChatGPT

#### EnergyManager

| ID | 级别 | 摘要 | 最小修复范围 |
|---|---|---|---|
| **EM-F1** | **P1** | Reload 后设备授权陈旧快照，失权设备数据继续可达订阅者；违反 Common 表 5-4 失权行 | `replace_generation` 时重评或终止 `device_ids` 不再 ⊆ 新授权集的 DEVICE 订阅（应 `PERMISSION_DENIED` 结束流） |
| EM-F2 | P2 | `include_*` 掩码把 proto3 默认 false 当显式意图；默认 filter 下 DEVICE 订阅缺表 7-4/7-8 承诺的全场公共输入 | 按设计 7.2.1 区分「未设置」与「显式 false」 |
| EM-F3 | P2 | 两 commit 及全部业务 Topic Watch 路径原先零测试（本轮已补 5 例隔离用例，但 Reload 失权场景仍无护栏） | 补 Reload 后授权重评的回归 |
| EM-F4…F8 | P3 | 节流误分类为 overflow；`device_ids`/`fields` 静默去重无上限；空帧判定在投影后；`device_control` 无 farm 纵深防御；Reload 不更新队列上限 | 见审查明细 |

#### Collector

| ID | 级别 | 摘要 | 最小修复范围 |
|---|---|---|---|
| **F4** | P2 | 宽行预检只查 `max_samples_per_batch`、只覆盖 START 设备 | 补 `max_batch_bytes` 估计校验；对全部设备（含 STOP）校验 |
| M-F1 | P2 | metrics subject `windhub.metrics.*` 与冻结 `wh.*` 家族不一致，且无文档冻结 metrics 格式 | 契约裁定：补发 metrics Subject 格式或改为 `wh.metrics.*` |
| M-F2 | P2 | 墙钟回拨使 `_last_closed` 倒退 → 同窗口重复发射 | 单调推进水位（只增不减） |
| M-F3 | P2 | `r_complete = N_valid/N_expected` 分母计数器不存在，§8.8.5 可复算示例不可复算 | 采集侧补 `N_expected` 计数器并纳入分子分母对 |
| M-F4 | P2 | 禁用期计数照常入桶，重启用首窗泄漏禁用期数据 | `increment` 加 enabled 门禁，或重启用时推进水位至当前 |
| M-F5…F10 | P3 | 分母为 0 时跨窗丢对；每 tick 只发 1 条追赶慢；`window_ms=0` 累计语义未公开；`boot_id` 与 `runtime_instance_id` 无关联；「在途数」gauge 无生产者；单位标签统一 "count" | 见审查明细 |

#### Configuration Service

| ID | 级别 | 摘要 |
|---|---|---|
| C-F1 | P2 | 已确认写入丢弃窗口（上传期间提交的 `UpdateResources` 被切换静默丢弃） |
| C-F2…C-F6 | P3 | 见 §2.2 |

**P0 = 0（四模块均无）。P1 = 1（EM-F1）。**

---

## 7. 未测试项与已知债务

- 实际 PLC 硬件、netem 网络劣化、100 台扩展工况：**NOT_RUN**
- SIGKILL 后临时文件残留（C-F3）：**NOT_RUN**
- EM P/Q 联合可行性、不可逆控制指令与 UNKNOWN：**INTACT 但无直接测试护栏（SUSPECTED）**
- `main.py` 的 `metrics_publisher.refresh()` 接线时序：静态已核，**运行时未终局确证**
- energy_manager 75 ruff + 50 mypy + 37 format、configuration_service 6 mypy：**既有分支债务**（非本轮引入，main 上无对应模块或为干净基线），未擅自扩大范围整改
- 上轮 P2/P3 台账中未被本轮触及的项（Collector B3/B8/E5-1/E6-1/E9-* 等）：**维持原定级，未自动关闭**

---

## 8. 最终裁决

```ini
CORE_REAUDIT = PASS
CONFIGURATION_REAUDIT = PASS
ENERGY_MANAGER_REAUDIT = FAIL
COLLECTOR_REAUDIT = PASS

EM_WATCH_ISOLATION = FAIL
CONFIGURATION_RESTORE_ATOMICITY = PASS
COLLECTOR_METRICS_PUBLISH = PASS
COLLECTOR_METRICS_HOT_RELOAD = PASS
COLLECTOR_RELOAD_ROLLBACK = PASS
COLLECTOR_RELIABLE_DATA = PASS

STATIC_CHECK = PASS
REGRESSION = PASS
REAL_PROTOCOL_INTEGRATION = PASS
REAL_NATS_METRICS_INTEGRATION = PASS
FROZEN_DESIGN_UNCHANGED = YES

CORE_ACCEPTANCE = PASS
CONFIGURATION_ACCEPTANCE = PASS
ENERGY_MANAGER_ACCEPTANCE = NO
COLLECTOR_ACCEPTANCE = PASS

READY_FOR_SINK_IMPLEMENTATION = NO
```

### 裁决理由

**Core**：本轮无新增生产提交；506 例全绿，真实协议 ADS 59 / Modbus 62 / IEC104 71 全部通过，分层如实区分（真实对端 ≠ 同库回环 ≠ Mock ≠ 物理 PLC NOT_RUN）；`mypy src/core` 干净；无 P0/P1。**PASS**。

**Configuration Service**：`DatabaseTransfer.restore()` / `RestoreDatabase()` 十项故障注入全部满足，其中场景 1/3/4/7 由本轮新增的运行时并发用例实证（此前仅静态追踪）。上传移出全局锁（`2baf4bd05`）与游标失效（`52f6748ce`）的核心声称成立；回调异常不产生「库已回滚但缓存失效」的不一致态。无 P0/P1。**PASS**。

**EnergyManager**：WatchHub 两 commit 的核心声称成立（**过滤在有界队列准入之前**，非匹配设备不占槽不逐出；无匹配 Allocation 帧被抑制），P0 整改存量完好。但 **EM-F1（P1）**：Reload 后设备授权为订阅时刻冻结快照，无重评/终止路径，失权设备数据继续可达订阅者，直接违反 Common §5.5.3 表 5-4 失权行；任务核查项 8 明文「Reload 后旧订阅授权和数据隔离不得失效」。按「任何 P0/P1 未关闭均不得判定对应模块 PASS」，**FAIL**。

**Collector**：上轮未关闭的 P1（metrics 参数纯装饰 + 固定窗口发布缺失）**已全部关闭** —— 六个 metrics 参数现均真实生效（活调度、有界 pending、活 TTL、活窗口、双视图 enable 门禁），§8.8.3 固定窗口发布内容六项齐备且经**真实 NATS 投递**解码实证；`MetricsSubjectPort` 有真实生产调用方；Reload 回滚对称（publisher 成功、telemetry 失败可回退）并有故障注入；Reliable 与 C-c 回归全绿（含真实 Modbus `UC-02-S03`）。本轮新增静态错误已清零。**F4 维持 OPEN**（P2，按任务要求单独判定、不因新增 Metrics 自动关闭），另有 M-F1…M-F4 四项 P2。无 P0/P1。**PASS**（带 F4 与 P2 台账）。

**STATIC_CHECK = PASS**：新增静态错误全部清零，未以 UNRELATED 规避；既有债务来源、main 同态性与是否本轮引入已逐项报告。

**READY_FOR_SINK_IMPLEMENTATION = NO**：EnergyManager 的 P1（EM-F1）尚未关闭，且 Collector 侧 F4 与四项 P2 需 ChatGPT 裁定；按「任何 P0/P1 未关闭不得放行」的纪律，本轮不放行 Sink。

**未启动 Sink Service 重构。** 等待 ChatGPT 最终审核与放行裁决。

### 移交 ChatGPT（按优先级）

1. **EM-F1（P1，阻断）**：`replace_generation` 时重评/终止失权的 DEVICE 订阅，按 Common 表 5-4 以 `PERMISSION_DENIED` 结束流。
2. **EM-F2**：`include_*` 区分「未设置」与「显式 false」，默认订阅须能收到表 7-4/7-8 承诺的全场公共输入。
3. **F4**：宽行预检补 `max_batch_bytes` 与 STOP→START 设备覆盖。
4. **M-F3**：补 `N_expected` 计数器使 §8.8.5 的 `r_complete` 可复算。
5. **M-F2 / M-F4**：水位单调推进防重复发射；禁用期数据不泄漏到重启用首窗。
6. **M-F1**：契约裁定 metrics Subject 命名（`wh.metrics.*` 或补发冻结格式）。
7. **C-F1**：Restore 上传期间的已确认写入丢弃窗口需设计裁定（拒绝在途写入或声明运维前置）。
