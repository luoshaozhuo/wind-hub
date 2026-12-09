# wind-hub Sink/Storage 第三轮生产整改独立复测与验收报告

- 报告文件：`docs/audit/claude_sink_third_remediation_retest_20261209.md`
- 执行方：Claude Code（独立审查 / 静态校验 / 测试 / 故障注入 / 夹具修复 / 小范围生产修复）
- 生产整改方：ChatGPT（18 个提交）
- 分支：`feat/frozen-design-implementation-20261207`
- 执行日期：2026-12-09

---

## 1. Git 基线与提交

| 项 | 值 |
|---|---|
| 第三轮起始 HEAD | `f69be7c7f319dfc779a93c9638af20671a73773c` |
| 第三轮整改 HEAD | `97eed18b83b2db8731dd192b66bcf82507ea975a` |
| `git fetch origin` 核对 | 本地与远端一致，工作区 clean |
| 最终 HEAD | `da3a95ced` |

**ChatGPT 18 提交（8 生产文件，+241/−76）**：

| 范围 | SHA |
|---|---|
| **P0 Config 静态归属** | `f8aa7172d` `4eca6407f` `94bffc0ce` `95efe5822` `c6b49f935` |
| **P0 CLI 部署门** | `a17da26ea` `daad0b80c` `97eed18b8` |
| **P1 `.owner` 物理端点键** | `2ab2b609a` `4f2a78e73` `6a0eba479` `5d3f12c42` `4fa40cdde` |
| **P1 磁盘水位** | `2e40300ce` |
| P2 修复 | `dc6a3f4c9` `efef82fd6` `8edb38e7e` `18c2263a5` |

**Claude 本轮新增（均已 push）**：

| SHA | 摘要 |
|---|---|
| `02bcc1d45` | 清本轮新增静态漂移（`tuple[str,...]` 注解 + 2×C401 + 2 format） |
| `c046b02b3` | 修陈旧夹具（`inst_sink` 缺 `hostname`/`ip`/`port`/`enabled`，ext 表缺 `bootstrap_servers`） |
| `ed640cde8` | **P0 归属契约 12 例**（含别名绕过、Topic 过宽两处缺口如实钉住） |
| `829aedfbc` | 修 IPC 夹具缺必填额度字段 |
| `da3a95ced` | **磁盘水位故障注入 2 例** |

### 冻结设计 Blob SHA（前后一致，**未修改**）

`29663d0516b5` / `eb9e1d208275` / `bfd3190eaf87` / `d50b02276803` / `e4337fb0ca30` / `c8c554e4affc` / `58e0934fcf45` —— 七份全部不变。Proto / SQLite Schema / Seed 零改动。**未恢复旧 Kafka Wire。**

---

## 2. P0 跨实例物理目标唯一所有权 —— **六项子裁决全部 FAIL**

**纪律遵守**：未把 Configuration/CLI 检查记为运行时 fencing；未把残留 `.owner` 的永久阻断记为安全恢复；未把磁盘水位保护记作容量有界。

```ini
CONFIG_STATIC_OWNER_UNIQUENESS = FAIL
CLI_DEPLOYMENT_OWNER_GATE = FAIL
RUNTIME_SINGLE_WRITER = FAIL
CROSS_CONTAINER_OWNER_SAFETY = FAIL
CROSS_HOST_OWNER_SAFETY = FAIL
PHYSICAL_IO_FENCING = FAIL
```

### 2.1 CONFIG_STATIC_OWNER_UNIQUENESS = FAIL

新增 `src/configuration_service/sink_ownership.py`，接入两处：`mutations.py:98`（每次 UpdateResources 事务末尾、`db.commit()` 前、`BEGIN IMMEDIATE` 串行化，异常整事务回滚）与 `sqlite_repository.py:505-506`（Sink 运行 DTO 组装前，fail-closed）。

**成立面**（本轮 Claude 补 12 例契约测试实证）：同 Service 多 Delivery 共享端点允许；两 Service 同 Redis/Modbus 端点拒绝；同 Kafka broker 集合拒绝且**顺序无关**；停用目标不占归属；非法 brokers / 无地址目标拒绝；同目标 hostname+ip 双别名同时占住；Mutation 制造冲突整事务拒绝。

| 场景 | 结论 |
|---|---|
| hostname vs IP 真实别名 | **FAIL（P1）** —— 仅字符串比较（`sink_ownership.py:49-58`），无 DNS 解析。Service A 用 `redis.local`、Service B 用同机 `10.0.0.5` → 不同键 → **不报冲突** |
| Kafka 部分重叠 | **FAIL（P2）** —— 集合串不等即不同键，子集/部分重叠绕过 |
| 不同集群同地址表示 | **FAIL（P2）** —— 无任何可信 cluster.id，同表示被并为一目标（误封）、同集群异表示被拆开（漏放） |
| Restore 引入冲突 | **FAIL（P2）** —— `backup.py:35-50 _check_db` 不含归属校验，restore 照样 `restored=True` |

**七问明答**：①是，仅字符串比较；②不能证明同集群；③不能证明异集群；④同集群不同 Topic 被拒**符合物理归属契约**（行 563 明确身份不含 Topic），但多租户共享集群会被过度拒绝（P3）；⑤检查本身不误伤，但**强制是全域 fail-closed**（任一处冲突令所有 Sink DTO 读与所有 mutation 停摆，无关 Service 被连坐）；⑥可绕过（别名/NAT/端口转发/gateway 键用 host:port 而非 gateway_id）；⑦**是，运行时约束仍缺**。

### 2.2 CLI_DEPLOYMENT_OWNER_GATE = FAIL

**check-then-act 无原子性**（`main.py:390-392`）：预检（数秒 docker ps/inspect + gRPC）与 `docker compose up` 是两次独立动作，两个进程可双双过检双双启动 —— **TOCTOU 成立，P0 由此敞开**。另：只查带 `com.docker.compose.service=sink` 标签的**运行中**容器，裸 `docker run`/改名服务不可见；`docker restart` 策略与 `service compose start` 不过门；跨主机零机制。

**判定：LOCAL IMPROVEMENT（拦住常见误配），非完整物理 fencing。** 唯一全 PASS 项是 docker 查询失败时 fail-closed。

### 2.3 RUNTIME_SINGLE_WRITER = FAIL

进程内单写者完备（串行 owner、物理端点配额、整端点隔离、死进程不复活、IPC 代际围栏），但**跨进程/跨实例零运行时强制**：Kafka **无 `transactional_id`/epoch**（`realtime_adapters.py:342-348`）、Redis **无租约**、`.owner` 是 spawn 期建议且**写点从不回读**（已全仓验证）。

### 2.4/2.5 CROSS_CONTAINER / CROSS_HOST_OWNER_SAFETY = FAIL

`.owner` 按容器独立卷互不可见；唯一跨容器屏障是 CLI 预检（TOCTOU / `docker compose -p <other> up` / `docker run` 即双双运行）。跨主机：docker ps 本机限定、fence 本机限定、静态检查单库限定（模块自述「独立 Configuration 库需要外部部署级唯一性检查」）。

**注意**：总体架构「实例仅执行本地显式配置，不需要知道其他实例数量及拓扑」是设计允许的部署模式 —— 缺口应记为**设计指定的部署层职责（行 563/2368）未被任何组件兑现**，而非要求 Sink 运行时做集群协调。

### 2.6 PHYSICAL_IO_FENCING = FAIL（分项）

| 目标 | 写点强制 | 判定 |
|---|---|---|
| **Gateway** | 服务端租约：`ClaimTargets` 发 `token_urlsafe(32)`，写点整批围栏（令牌活跃 + principal + 变量集 ⊆ 持有集），活跃期二主 `TARGET_CLAIMED`、迟到写 `LEASE_LOST`、TTL 为受信转移边界 | **PASS** |
| **Modbus TCP Server** | 内核 `bind` 排他（同 host/IP:port 二绑 EADDRINUSE）+ 只读镜像拒外部写 | **PARTIAL**（别名/NAT/跨主机残余） |
| **Kafka Producer** | `acks=all` + idempotence，**无 epoch fencing**，broker 接受任何 producer | **FAIL** |
| **Redis** | Lua CAS 按 sample_time 单调 + sample_id 幂等（防旧值覆盖/重复），**非单写者** | **FAIL** |

`.owner`、Config 静态检查、CLI 预检**均未被计为协议侧 fencing**。

---

## 3. P1 `.owner` 异常恢复 —— **FAIL（P1×6）**

`.owner` 从 `service_id:role` 改键为物理端点身份，解决了证据颗粒度与跨 Service 互斥 —— **排除协议工整**（O_EXCL+O_NOFOLLOW、逐文件 fsync+目录 fsync、标记先于 spawn、释放仅在 SHUTDOWN ACK + join + exitcode 0 后）。**但整个协议只有「排除」没有「解消」**：任何非洁净路径都进入永久阻断且无任何恢复/可信释放路径。

**这正是本轮要规避的陷阱**：把保留 `.owner` 造成的永久阻断误当作安全恢复。冻结设计 **L2040 明文「异常退出时仅重建故障角色」、表 4-4 明文「确认旧 PID 终止后按期望状态恢复」**（本轮已核对原文），代码完全缺失该行为；且标记内容仅 `role:config_hash`（`runtime.py:115`），**不含 PID** —— 「确认旧 PID 终止」在证据上根本不可执行。

| ID | 级别 | 摘要 |
|---|---|---|
| **N1** | **P1** | Worker 死亡后**永不重建**，违反表 4-4 / L2040 强制恢复；无可执行的「确认旧 PID」机制 |
| **N2** | **P1** | 旧格式 `.owner` 被检出（`5d3f12c42`）但**零释放路径**（旧键永不进 `_fence_owned`）→ 旧标记 = 该角色永久死刑；`service_id` 变更又使其隐身（两头都坏） |
| **N3** | **P1** | spawn 前的**纯预约标记**（零 I/O、无 PID）与真实 UNKNOWN 同等永久保留；设计的 PID 确认恢复在此场景平凡可得却不实现 |
| **N4** | **P1** | `_unsafe_roles` 粘性：角色一旦 unsafe，后续**已确认干净的 SHUTDOWN + exit 0** 也无法释放标记 —— 可信释放路径被自身状态机封死（已实证 `runtime.py:135-136`） |
| **N5** | **P1** | 一次失败 Reload 的候选代 `_claim_fence` 失败即污染 `_unsafe_roles`，回滚恢复旧代即 `WORKER_RESTORE_FAILED`；候选部分标记泄漏反噬旧代同端点 —— **一次失败 Reload 永久杀死健康角色** |
| **N6** | **P1** | `exitcode 0`（worker 自证已 `require_safe_shutdown`）被忽略，等同 SIGKILL 处理 |
| N7 | P2 | 换地址/别名/停用 delivery 后旧端点证据不可见 → 泄漏 + 同设备别名双重写入窗口 |
| N8 | P2 | 部分认领/部分 unlink 的 `_fence_owned`/磁盘/`_unsafe_roles` 三方簿记不一致 |
| N9 | P2 | 标记内容无 PID/service_id，「确认旧 PID 终止」不可核证、跨 Service 持有者不可审计 |
| N10–N12 | P3 | 子路径挂载卷重建即证据清零；`_supervise` 的 except 元组不含 `RestartRequiredError`；畸形目标使 `__init__` 抛出致重启循环 |

**16 场景**：3/16 PASS（哈希碰撞不可行、Reload 代际切换安全侧、一角色 UNKNOWN 另一正常）；其余均为「安全侧 PASS / 恢复侧 FAIL」或直接 FAIL。**无 crash-loop、无受信前接管**（这两项本轮已修），但**恢复能力完全缺失**。

**判定**：不接受为设计符合的安全恢复实现。**P1×6 未关闭，移交 ChatGPT。**

---

## 4. P1 Storage 身份围栏容量 —— **FAIL（水位保护 ≠ 容量有界）**

**纪律遵守**：明确区分「磁盘剩余空间保护」与「容量有界」，未把前者当作后者的解。

**本轮实测**（承接上轮 20 000 行测量）：

| 指标 | 实测 |
|---|---|
| 单行空间（含主键索引） | **250.5 B** |
| 批量事务吞吐 | **508 752 行/s** |

| 速率 | 日增长 | 30 日 | 1 年 | 3 年 |
|---|---|---|---|---|
| 300 行/s | 6.5 GB/日 | 195 GB | 2.4 TB | **7.1 TB** |
| 900 行/s | **19.5 GB/日** | 584 GB | 7.1 TB | **21.3 TB** |

**水位保护（`2e40300ce`）本轮实证**（`test_record_identity_fence.py` 2 例故障注入）：
- `safety_reserve = max(64 MB, capacity // 20)`；`free_bytes <= safety_reserve + len(records)*512` → `RuntimeError`
- **容量不足走可重试路径（NAK），不被误判为「同 record_id 异内容」的永久冲突丢进 DLQ** ✓（任务点名检查项，实证通过）
- 空间恢复后同一记录可正常预留 ✓

**但水位保护自身有 5 处缺陷（深审实证）**：

| # | 缺陷 | 级别 |
|---|---|---|
| A-1 | **水位拒绝 = 整个 Storage 进程崩溃**：`RuntimeError` 经 `kafka_consumer` re-raise → `ExceptionGroup` → `main.py:285` 的 `except (ValueError, OSError, RuntimeError…)` **接不住 ExceptionGroup** → 全部分区 + 管理面 gRPC 一并死亡。违反 §8.5 表 8-3「暂不可用应有界退避、缓冲背压」 | **P1** |
| A-2 | **并发突破预算**：检查在 `self._mutex` **之外**，多分区并发 `_flush` 可同时通过检查后串行写入 | P2 |
| A-3 | **statvfs 与写入之间的 TOCTOU**：检查非真正预留，只按 `len*512` 估算 | P2 |
| A-4 | **阈值零实证**：`512 B/条`、`max(64MB, 5%)` 无任何测量/测试/文档支撑；WAL 帧放大未计入 | P2 |
| A-5 | **无告警、无指标、无 runbook**：水位拒绝与普通 `RuntimeError` 无法程序化区分；`metrics.py` 无磁盘/WAL 量（违反 §8.7.1） | P2 |

**磁盘水位保护只是延缓耗尽**：`kafka_record_identities` 纯追加、全库无 `DELETE`/TTL/归档。按代码常数 512 B/条估算：

| 速率 | 日增长 | 3 年 |
|---|---|---|
| 单等级 300 行/s | 13.3 GB/日 | **14.5 TB** |
| 三等级 900 行/s | **39.8 GB/日** | **43.6 TB** |

（本轮实测单行 250.5 B 是不含 B-tree 碎片的下界；真实占用 250–512 B+，索引随随机 hex 主键恶化。）设计容量规划（Storage §1614）只算了 TDengine（3 年 60.31 TB），身份库仅一句「额外考虑 WAL/索引/元数据」而无预算。

**STORAGE_IDENTITY_CAPACITY = FAIL。**

**五方案重新评估**：
1. **Kafka 最大重放窗口 + 保留期护栏** —— 推荐主方案。清理条件须可验证：仅当记录早于 `Kafka retention + 最大重放窗口` 才可删，且删除须留下可审计证明（范围 + 累计哈希）。
2. **紧凑定长二进制身份存储** —— `record_id` 64 hex → 32 字节 BLOB，`payload_sha256` 同理，可省约 **35%**；`first_topic/partition/offset` 仅为诊断用途，可拆出。
3. **可验证分区归档** —— 按 `record_id` 前缀哈希分表，清理即整表 DROP，配合滚动哈希链使删除可审计。
4. **有界历史冲突检测** —— 保留期内精确比对，出期转归档表（只留 hash 不留 payload）。
5. **备份/恢复身份闭包一致性** —— **F-1b-4 仍未关**：BACKUP 清单不含 `kafka_record_identities`，从备份恢复历史时保护栅栏消失。

**未擅自添加任何未经证明安全的自动 DELETE。**

---

## 5. P2 复核

| 项 | 结论 | 级别 |
|---|---|---|
| STOP 半收敛状态 | **已修**（`8edb38e7e`，报 STOPPING） | 关闭 |
| 单 Worker 不安全影响健康角色 | **已修**（`dc6a3f4c9`/`efef82fd6`，控制面与健康角色存活） | 关闭 |
| SHUTDOWN 超时保留 UNKNOWN | **已修**（`4fa40cdde`，任何失败的关闭 IPC/超时/释放失败均持久 UNKNOWN） | 关闭 |
| SQLite 异常安全退避 | **仍在** —— `sqlite3.Error` 全链路无捕获，穿透 `_flush` 致整进程死亡 | **P2→P1** |
| TDengine 暂态失败升级为永久阻断 | **仍在** —— `RuntimeError/TimeoutError/OSError` 一律转 `TDENGINE_WIDE_IO_UNKNOWN` 持久阻断，消费者层有界重试对该类错误**不可达** | **P2→P1** |
| OutputQuota 异常释放所有权 | **仍在** —— `settle` 只隔离「被取消」任务，**异常结束（含 Timeout/OSError = 远端效果未决）直接释放 permit 且不隔离**。违反 Sink 设计 3054/3087/3189「取消、**超时**、STOP/Reload 不提前释放锁和 Future 所有权」 | **P2→P1** |
| Storage 备份遗漏身份围栏 | **仍在** —— taosdump manifest 含 `historical_configuration`/`wide_schema_ownership`，**不含 `kafka_record_identities` 与 `blocked_partitions`**，恢复后同 ID 异内容冲突检测归零 | **P2→P1** |
| `replay_starvation_alarm_seconds` 告警 | **仍为死配置**（全库无消费点），Durable 饿死无显式告警 | P2 |

---

## 6. 静态检查

| 命令 | 退出码 | 结果 |
|---|---|---|
| `ruff check`（sink/storage/cli/config + tests） | **0** | All checks passed |
| `ruff format --check` 同范围 | **0** | 448 files already formatted |
| `mypy`（sink/storage + `sink_ownership.py`） | **0** | Success: 72 files |
| `lint-imports` / `compileall` / `generate_rpc --check` | 0 | 全绿 |

本轮引入的 2 ruff C401 + 1 mypy（`tuple[str,...]` 注解）+ 2 format **已全部清零**。既有债务（energy_manager 67 ruff + 50 mypy、configuration_service 6 mypy）来源已在此前各轮登记，非本轮引入，未扩大范围。

---

## 7. 测试计数

| 套件 | passed | failed | skipped | xfail |
|---|---|---|---|---|
| `tests/core` | **506** | 0 | 0 | 0 |
| `tests/configuration_service` | **66** | 0 | 0 | 1 |
| `tests/contracts` | 213 | **1** | 0 | 0 |
| `tests/cross_module` | **87** | 0 | 0 | 1 |
| `tests/storage_service` | **287** | 0 | 80 | 0 |
| `tests/sink_service/kafka` | **113** | 0 | 0 | 0 |
| **本轮新增** | **14** | 0 | 0 | 0 |

**Storage+Sink Kafka = 400 passed / 80 skipped —— 基线保持**。本轮新增 14 例 = 归属契约 12 + 水位故障注入 2。

任务要求保持的既有基线全部复核通过（56 例）：围栏九场景、异常分类十场景、幂等矩阵、IPC 三场景、真实 NATS→Redis、热重建、归属契约。**未新增任何 skip/xfail。**

唯一失败 `test_dcems_vendor_contract.py` 为 `origin/main` 同态第三方 OEM，**UNRELATED**。

---

## 8. 真实集成与 NOT_RUN

**本轮实际执行**：真实 SQLite（WAL+FULL）水位故障注入（`statvfs` 注入 + 空间恢复）、真实批量事务吞吐测量、真实 NATS→Redis、真实 Redis `db_index`、幂等矩阵。

**NOT_RUN（不冒充 PASS）**：
- **两个真实 Sink 实例竞争同一物理目标**（P0 的直接证据，需双实例部署）
- Worker SIGKILL / Main SIGKILL 实机故障注入
- Docker 自动恢复与 Compose 并发启动（TOCTOU 实证）
- Kafka→TDengine 真实读回、完整 SampleBatch→TDengine 端到端
- 30 台 × 500 点 × 10 Hz 工况

---

## 9. 六视图设计符合性

| 视图 | 结论 |
|---|---|
| 功能 | **PASS** |
| 模块 | **PASS**（Configuration/CLI/Sink/Storage 职责划分清晰，模块自述「独立 Configuration 库需外部部署级唯一性检查」诚实） |
| 运行 | **FAIL**（N1–N6：恢复能力完全缺失，用永久阻断冒充安全恢复） |
| 数据 | **PARTIAL**（身份/类型/Offset 全 PASS；容量 F-1b-1 P1） |
| 接口 | **PASS** |
| 物理 | **FAIL**（P0 六项全 FAIL） |

**协调一致性**：新增 Configuration 归属检查与「实例仅执行本地显式配置，不需要知道其他实例数量及拓扑」**相协调** —— 它是单库内的静态校验，未要求实例感知拓扑；跨实例唯一性由部署层保证（行 563）。**但该部署层职责至今无任何工具兑现**（CLI 预检 TOCTOU、直连 docker、跨主机全裸）。另：Gateway 静态层一律拒绝同端点多 Service，比租约规则（允许不相交变量集）更严 —— 可能误封设计允许的部署模式（P3，需契约裁定）。

---

## 10. 最终裁决

```ini
CONFIG_STATIC_OWNER_UNIQUENESS = FAIL
CLI_DEPLOYMENT_OWNER_GATE = FAIL
RUNTIME_SINGLE_WRITER = FAIL
CROSS_CONTAINER_OWNER_SAFETY = FAIL
CROSS_HOST_OWNER_SAFETY = FAIL
PHYSICAL_IO_FENCING = FAIL

SINK_F1_KAFKA_STORAGE_CONTRACT = PASS
SINK_F2_PERMANENT_DLQ = PASS
SINK_F3_IDEMPOTENCE = PASS
SINK_F4_REDIS_DB = PASS
SINK_F5_PHYSICAL_QUOTA = PASS

SINK_THREE_PROCESS = PASS
SINK_IPC_SAFETY = PASS
SINK_RELOAD_ATOMICITY = PASS
SINK_RESOURCE_OWNERSHIP = FAIL
SINK_COMMON_RPC = PASS

STORAGE_RECORD_IDENTITY = PASS
STORAGE_IDENTITY_CAPACITY = FAIL
STORAGE_BATCH_TRANSACTION = PASS

SINK_DESIGN_COMPLIANCE = FAIL
STATIC_CHECK = PASS
MODULE_TEST = PASS
REAL_INTEGRATION = PASS
FULL_CHAIN_E2E = NOT_RUN

P0_OPEN = 1
P1_OPEN = 12
P2_OPEN = 8

FROZEN_DESIGN_UNCHANGED = YES

SINK_ACCEPTANCE = NO
READY_FOR_COMMANDER_IMPLEMENTATION = NO
READY_FOR_PRODUCTION_DEPLOYMENT = NO
```

### 阻断原因

**P0 = 1（六项子裁决全 FAIL）**：跨实例物理目标唯一所有权未闭合。Config 静态校验 + CLI 预检拦住了「相同拼写、同一 Configuration 域、经 CLI 启动」的常见误配，但至少四条残余路径仍可复现「两个实例各自 claim、各自写」：**跨目标地址别名**、**CLI 预检 TOCTOU / 直连 docker**、**独立 Configuration 域**、**跨主机**。Kafka/Redis 写点无任何协议侧 fencing（仅 Gateway 有真租约）。按纪律「不允许以本地文件存在替代可信物理 fencing」「把 Configuration/CLI 检查误当作运行时强制 fencing」均属禁止，判 FAIL 并移交。

**P1 = 12**：
- **N1–N6（`.owner` 恢复，6 项）**：Worker 死亡永不重建、旧格式标记永久死刑、纯预约标记等同 UNKNOWN、`_unsafe_roles` 粘性封死可信释放、失败 Reload 杀死健康角色、exit code 0 被忽略。**用永久阻断冒充安全恢复**，违反 L2040 与表 4-4 的强制恢复行为；且标记不含 PID，「确认旧 PID 终止」不可执行。
- **F-1b-1（容量）**：磁盘水位保护**不等于容量有界**，3 年 14.5–43.6 TB 增长不变。
- **A-1（水位拒绝路径）**：容量不足触发的是**整 Storage 进程崩溃**（`ExceptionGroup` 穿透 `main` 捕获元组），而非 §8.5 要求的有界退避与背压。
- **C-1 升级（SQLite 异常无退避）**：`sqlite3.Error` 全链路无捕获 → 整进程死亡，磁盘满/IO 错即全服务停摆。
- **C-2 升级（TDengine 暂态 → 永久阻断）**：瞬时写失败被转成持久 `blocked_partitions`，需人工 `RetryBlockedPartition`，消费者层自动重试对该类错误不可达。
- **OutputQuota 升级（异常释放所有权）**：远端效果未决（超时/OSError）时释放 permit 且不隔离端点，违反 Sink 设计 3054/3087/3189 的物理所有权规则。
- **F-1b-4 升级（备份遗漏围栏）**：`kafka_record_identities`/`blocked_partitions` 不在备份清单，恢复后身份冲突检测归零。

**P2 = 8**：Config 别名/部分重叠/集群身份、Restore 不校验归属、N7/N8/N9、饥饿告警死配置、水位 A-2/A-3/A-4/A-5（并发突破预算、TOCTOU、阈值零实证、无告警）。

### 达标面（可作复测基线）

SINK_F1/F2/F3/F4/**F5** 五项全 PASS；三进程、IPC、Reload 原子性、Common RPC PASS；STORAGE_RECORD_IDENTITY、STORAGE_BATCH_TRANSACTION PASS；**P2 中 3 项本轮已修**（STOP 半收敛、单角色影响、SHUTDOWN 超时 UNKNOWN）；水位保护的错误分类语义正确（容量不足 → 可重试，非永久冲突）。

### 移交 ChatGPT（按优先级）

1. **P0**：需给出**部署层机械强制**（Configuration/CLI 拒绝跨实例同物理端点，且预检须原子化消除 TOCTOU）**或协议侧写入点 fencing**（Kafka `transactional_id`/epoch；Redis 显式声明「仅静态归属」并纳入部署门禁）。别名解析与可信 Cluster 身份需契约裁定。
2. **P1 N1–N6**：建立设计要求的恢复路径 —— 标记须含 PID/代际，实现「确认旧 PID 终止 → 核对端口/租约/Durable → 按期望状态恢复」；为旧格式标记与纯预约标记提供受信解除；`_unsafe_roles` 需可信释放出口；候选代认领失败不得污染旧代。
3. **F-1b-1**：按 §4 五方案实施（保留期护栏 + 紧凑二进制 + 分区归档 + 可审计删除证明），并把 `kafka_record_identities` 纳入 BACKUP 清单。
4. **P2**：饥饿告警接通、`sqlite3.Error` 有界退避、TDengine 暂态不得升级永久阻断、OutputQuota 异常结算隔离、Gateway 静态层过度拒绝的契约裁定。
5. **补 `.owner` 恢复与运行时写点的自动化测试**（本轮运行时标记逻辑零测试变更）。

**未修改冻结设计、Proto、SQLite Schema 或 Seed；未恢复旧 Wire；未擅自添加未经证明安全的自动清理；未创建 PR；未合并 main；未进入 Commander。**

**Claude 的 PASS 是独立验收建议，最终放行与是否进入 Commander 由 ChatGPT 审核裁决。**
