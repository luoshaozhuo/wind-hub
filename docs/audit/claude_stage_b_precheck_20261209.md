# wind-hub 阶段 B 生产整改独立预检报告

- 任务：对 ChatGPT 阶段 B 交付（Sink 围栏归属、Storage 分区异常分类、告警、备份与身份容量）进行独立静态检查、测试、审查与小范围修复，确认安全性与回归，给出阻断问题的准确证据。
- 执行者：Claude（独立预检视角）。
- 报告日期：2026-12-09。

---

## 1. Git HEAD

```ini
START_HEAD = 10ca6d4352f2f350a1283a6aa321d16f1cb64d56   # 预检起点
DELIVERY_HEAD = cb3e2fa84662daac4ff86470557121b5251bd95c  # ChatGPT 交付（= 远端）
FINAL_HEAD = a64e4c851   # Claude 收尾提交为其直接后继；推送后以 origin tip 为准
```

本轮 Claude 提交（逻辑分组）：

| 提交 | 内容 |
|---|---|
| `f2556c5f0` | style(sink): 清零交付新增静态问题（reliable_engine E501+格式） |
| `4ef4059ee` | test(storage): 钉死调度器致命路径与分区隔离双契约 |
| `a8804acf8` | test(sink): SINK-TC-04 正式测试 + 围栏竞态注入 + 模块 TC 台账更新 |
| `a64e4c851` | test(storage): 容量压力事件可观测+限流断言 |

## 2. 设计 Blob SHA 校验

`git diff 10ca6d435..cb3e2fa84 -- docs/design` 为空；**冻结设计零修改**。审查基准：Sink_Service v2_29、Storage_Service v2_18、Configuration_Service v2_20 §15 DDL、软件设计模板 v1_19 §2.8、总体逻辑架构 v2_7、跨模块测试设计 v2_20。

## 3. 逐生产文件独立审查结论（交付 13 提交 / 6 文件 +99/−16）

| 文件 | 交付变更 | 审查结论 |
|---|---|---|
| sink/infrastructure/runtime.py | 部分预约回滚与未激活围栏丢弃前**逐条校验 token/身份/相位**；证据变更→保守转 UNKNOWN（`RestartRequiredError`→`_unsafe_roles`）；spawn 失败处理扩展捕获 | **安全，无回归**。闭合上轮 N-2；14 场景矩阵零回归 + 2 例竞态注入新证（§8） |
| storage/.../kafka_consumer.py | schema 阻断写入的 `MetadataConflictError` 入有界重试；`except Exception` 兜底隔离意外异常（回卷+暂停+退避，不越未确认前缀、不杀调度器） | **安全**。闭合上轮 N-3；与任务 §3.2 口径一致。残余观察（P3）：既有持久阻断冲突会以有界退避重试到底（保守，不击穿） |
| sink/application/reliable_engine.py | `_check_replay_starvation`：replay_starvation_alarm_seconds **实际参与判定**（原死配置激活） | **正确**：backlog 为 None 不伪装零；无 ACK 进展超阈值才告警；锁存只发一次 WARNING（无日志风暴）；恢复进展即清除 |
| sink/infrastructure/reliable_runtime.py / worker_process.py | 饿死告警状态初始化；经 `state()`/`status()` 暴露为 DEGRADED+error 文本 | **正确**：状态面可观测，未把 UNKNOWN 冒充成功 |
| storage/application/metrics.py | `record_identity_capacity_pressure`：容量压力有界告警事件（60s 窗口对末事件限流；`_events` deque(maxlen=256) 有界） | **正确**：真实可观察事件、不造成无限积累/日志风暴（实测 3 连压力=单事件） |
| storage/.../kafka_consumer.py（容量） | IdentityCapacityUnavailableError 路径发布压力事件且**不推进 offset** | **正确**：证据发布与 Offset 语义解耦 |
| **备份链（metadata_store/tdengine_backup）** | `snapshot_full identity+blocker ledger`（+24）、`taosdump manifest 含 SQLite 账本`（+39）——**被后续两笔"avoid exposing all-farm ledger through farm-scoped backup"逐行整体回退（净交付为零）** | **P1 未关闭**。回退方向正确（原实现把全 Farm 账本塞进单 Farm 备份，manifest 自标 `scope: all_farms`，违反 STO-TC-008 跨 Farm 隔离）；但闭包因此仍缺失。安全实现约束见 §7 |

调用方核对：无残留引用（`snapshot_backup`/ledger manifest 相关符号全库零命中），回退干净、无半状态。

## 4. 静态检查原始结果与退出码

| 命令 | 退出码 | 结果 | 分类 |
|---|---:|---|---|
| `ruff check src/sink_service src/storage_service tests` | 0 | All checks passed | 本轮范围全绿（交付引入 1 处 E501 已清零 `f2556c5f0`） |
| `ruff format --check src/sink_service src/storage_service tests` | 0 | 437 files formatted | 全绿 |
| `mypy src/sink_service src/storage_service` | 0 | Success（71 文件） | 全绿 |
| `ruff check .`（全局） | 1 | 76 errors | **基线 UNRELATED**：src/energy_manager（71）+ deploy（5），P2 轮已登记 |
| `ruff format --check .`（全局） | 1 | 44 files | 基线 UNRELATED（energy_manager/deploy/commander/data_generator） |
| `mypy src`（全局） | 1 | 58 errors/11 文件 | 基线 UNRELATED（energy_manager 44、windhub_entrypoint 6、configuration_service 6） |
| `lint-imports` | 0 | 22 kept, 0 broken | PASS |
| `compileall src tests` | 0 | — | PASS |
| `generate_rpc.py --check` | 0 | — | PASS |
| `check_test_structure.py` | 0 | 260 测试文件 | PASS |
| `pytest --collect-only -q` | 0 | 2589 collected | PASS |

**本轮新增静态缺陷 = 1（已修复归零）**；既有基线债务独立分类、未扩大整改。

## 5. 模块测试（`pytest tests/<m> -m "not hardware"`）

| 套件 | passed | failed | skipped | 说明 |
|---|---:|---:|---:|---|
| tests/sink_service | **267** | 0 | 0 | 259（P0 轮）+6（SINK-TC-04）+2（围栏竞态）；`.owner` 14 场景与 OutputQuota 12 例零回归 |
| tests/storage_service | **288** | 0 | 80 | 287+1（分区隔离新契约）；交付回归项 `test_dispatcher_failure…` 语义更新（§9）；80 skip=TDengine probe/capacity/restart 显式开关（NOT_RUN 不计 PASS） |
| tests/scripts/ci（台账） | 44 | 0 | 0 | SINK-TC-04 移入 LEDGER 后 TC 台账全绿 |

## 6. 真实 Adapter 执行证据

| 项 | 结果 | 证据 |
|---|---|---|
| 真实 TDengine 3.3.6.13 | **PASS**（28 实测 / 52 开关项 NOT_RUN） | `WIND_HUB_TEST_TDENGINE_WIDE_PROBE=1` 对 127.0.0.1:16041 全量 probe 实测 |
| 真实 Kafka Broker（消费/提交/重平衡/重放/分区隔离） | PASS | storage 288 含 docker 真实组（test_kafka_real 等）随全量执行 |
| 真实 NATS→Redis 实时出口 | PASS | sink 267 含 test_realtime_real_link（0 skip） |
| 真实 JetStream Durable→Kafka 可靠出口 | PASS | sink kafka 组随全量执行 |
| 双真实 Sink 实例竞争 | NOT_RUN | 需双实例部署环境 |

## 7. 缺陷分类与两个 P1 的安全实现约束（不豁免）

### 7.1 P1-A 备份身份账本与分区围栏恢复闭包 —— **未关闭（净交付为零）**

- 定位：`31576077f`（metadata_store +24 全量 SQLite 快照）与 `800859dab`（taosdump manifest +39 含账本）被 `f6f1ac88d`/`2570e8907` 逐行回退。
- 复现/根因：`NativeTDengineBackup.backup(wind_farm_id=…)` 是**按 Farm 范围**的 taosdump（`_database_for_farm`），而 `MetadataStore.snapshot_backup` 对**全 Farm** `kafka_record_identities`/`blocked_partitions`（含原始载荷 BLOB）整体 `source.backup()`，manifest 自标 `scope: "all_farms"`——单 Farm 备份携带他 Farm 身份/载荷，违反 STO-TC-008 farm_id 精确隔离。
- 安全实现约束（交 ChatGPT 集中修复）：
  1. **跨 Farm 隔离**：`kafka_record_identities`/`blocked_partitions` 现无 farm 归属列（仅 record_id/topic/partition/offset/payload）；须 (a) Schema v4 增加 `wind_farm_id` 归属列并按 farm 过滤导出，或 (b) 账本按 farm 分库/分文件各自快照，或 (c) 全实例账本作为**独立备份工件**（独立授权边界与 manifest，绝不混入 farm-scoped taosdump）。Schema 变更须设计授权，本预检不改。
  2. **授权安全**：blocked_partitions.payload 为敏感原始载荷；备份 0600 权限 + manifest 声明 `scope=farm|instance` + 恢复侧校验 scope 匹配并拒绝跨 scope 恢复；恢复只经授权入口、不自动业务 Reload。
  3. **既有 SQLite 数据迁移**：v3→v4 backfill 从 `first_topic`/payload 解析 farm 归属；不可解析行保守保留并标记 unscoped（不得静默丢弃）；单事务 + `PRAGMA user_version` 校验 + 可回滚；迁移窗内预留磁盘余量（backfill 翻倍风险）。
  4. **重放安全**：record_id 主键幂等（同 ID 同内容幂等/异值冲突）语义不得因迁移破坏；恢复后重放同 prefix 必须仍命中身份围栏；迁移/清理与 `reserve_kafka_records` 互斥（`_mutex`）且不得与在途重放竞态。
  5. **恢复闭包**：manifest 必须同时覆盖 taosdump 文件清单 + 账本快照 + `PRAGMA integrity_check` + sha256；恢复后 blocked_partitions 保留 `expected_offset` 防跳过（ST-E2E-08）。

### 7.2 P1-B 身份账本容量有界性 —— **未关闭（仅观测，未证实）**

- 本轮交付仅补观测（压力事件+限流+不推进 offset），`kafka_record_identities` 仍是一行/记录的**无界增长**历史（跨重启幂等所需）。
- 安全实现约束：
  1. 清理的唯一安全依据 = **可证明的不可重放视界**：仅当该 (topic, partition, offset) 已低于所有消费者组的最小 active offset 且早于 topic retention 删除视界，对应身份行才可清理；**禁止 TTL 直接清**。
  2. `blocked_partitions` 不得自动清理（UNKNOWN/冲突责任保持至授权恢复，与"禁止自动清理 UNKNOWN"一致）。
  3. 清理事务化、与 reserve 互斥、先确认无未提交前缀覆盖该范围。
  4. **证实方法**：真实文件系统限制注入（稀疏文件/loop 设备）实测水位拒绝行为、清理后增长有界曲线、恢复后幂等重放零重复行；报告行数增长/清理阈值/磁盘占用实测曲线（A-4 阈值实证一并闭合）。

### 7.3 其余缺陷状态

| # | 缺陷 | 级别 | 状态 |
|---|---|---|---|
| N-2（上轮）`_discard` 不校验 token | P2 | **关闭**（cb3e2fa84/139ed3415 + test_15/16 实证） |
| N-3（上轮）消费者残余异常逸出 | P2 | **关闭**（88f58181a + 隔离契约测试） |
| P2 replay_starvation_alarm 死配置 | P2 | **关闭**（6e2f0fe28 等 + 饿死告警测试） |
| P2 A-5 无告警/指标 | P2 | **部分关闭**：容量压力事件+饿死告警已可观测；磁盘/WAL 量表与 runbook 仍缺 |
| P2 A-3 statvfs 估算 TOCTOU | P2 | 未关闭（保守估算已文档化，预留机制缺失） |
| P2 A-4 阈值零实证 | P2 | 未关闭（512B/64MB/5% 仍无测量；证实方法见 7.2-4） |
| N-4（上轮）ValueError 预写保守围栏 | P3 | 记录（安全方向精度让步） |
| 新观察：既有持久阻断冲突重试到底 | P3 | 记录（保守、有界退避、不击穿） |
| P0 系统级分项（静态归属/CLI TOCTOU/跨主机） | P0 | 未关闭（系统级责任，维持原归属） |

P0_OPEN = 1（系统级分项）｜P1_OPEN = 2（7.1/7.2，不可豁免）｜P2_OPEN = 3（A-3、A-4、A-5 部分）。

## 8. 交付回归判定

- 交付变更**未引入功能回归**：`.owner` 14 场景 + OutputQuota 12 例 + 台账 44 例全绿。
- 唯一测试侧扰动：`test_dispatcher_failure_releases_queued_buffer_and_closes_consumer` 与新隔离语义冲突（其注入的 RuntimeError 按任务 §3.2 本就应被隔离）。已按新契约改写：**致命路径**改由 BaseException 驱动（保留缓冲归零/消费者关闭/零提交断言），另增**分区隔离**用例（回卷原始前缀、仅暂停故障分区、调度器存活、零提交）。`kafka_retry` 30/30 全绿。
- SINK-TC-04 已补正式测试（6 例，判据：无数据不造 0、无分母不报 p99、UNKNOWN backlog 省略而非零、饿死告警锁存/清除/单次告警、状态面 DEGRADED、诊断只读且目标 ACK=NOT_RUN 分层），TC→nodeid 已入 `test_module_tc_ledger`（LEDGER）；残余 Watch RPC 流工况（首帧/Gap/慢消费/权限撤销/非法 Topic）登记为子集缺口 `SINK-TC-04/watch-stream-conditions`。

## 9. 模块验收裁决

```ini
FROZEN_DESIGN_UNCHANGED        = YES
DELIVERY_SAFETY                = PASS   # 逐文件审查+回归实证
SINK_FENCE_OWNERSHIP           = PASS   # 14 场景零回归 + 竞态新证（token/身份校验）
STORAGE_PARTITION_ISOLATION    = PASS   # 意外异常隔离不越前缀；致命路径资源收尾保留
ALARM_SEMANTICS                = PASS   # 饿死告警/容量事件/限流实证
SINK_TC_04                     = PASS(worker 面) / 缺口=watch-stream-conditions 子集
STATIC_CHECK                   = PASS   # 本轮新增=0；基线债 UNRELATED 独立分类
SINK_MODULE_TEST               = PASS   # 267/267
STORAGE_MODULE_TEST            = PASS   # 288 passed / 0 failed（80 开关项 NOT_RUN 不计 PASS）
REAL_ADAPTER_TEST              = PASS   # TDengine 28 实测 + Kafka/NATS/Redis 真实组

SINK_ACCEPTANCE    = NO   # 仅余 SINK-TC-04 Watch RPC 流工况子集（正式 TC 判据未全闭）
STORAGE_ACCEPTANCE = NO   # 2 个不可豁免 P1（备份闭包、容量有界性）
```

## 10. 能否正式进入 B8

```ini
READY_FOR_B8 = NO
```

**阻断问题（准确证据）**：
1. **P1-A 备份恢复闭包净交付为零**（回退证据：`31576077f`+24 与 `f6f1ac88d`−24 对消；`800859dab`+39 与 `2570e8907`−39 对消）——跨 Farm 泄露根因与安全实现约束见 §7.1，待 ChatGPT 按约束重做。
2. **P1-B 容量有界性未证实**——本轮仅观测（事件/限流/不推进 offset），增长无界性与证实方法见 §7.2。
3. SINK-TC-04 Watch RPC 流工况子集未闭（非阻断级正式 TC 缺口，随 Main gRPC 面测试补齐）。

其余各项（交付安全性、围栏归属、分区异常、告警、静态、模块回归、真实 Adapter）已全部独立验证通过。按任务书"不得因部分检查通过就声明阶段 B 完成或生产就绪"，阶段 B **未完成**，不可正式进入 B8；上述 1/2 项关闭后可快速复检放行。
