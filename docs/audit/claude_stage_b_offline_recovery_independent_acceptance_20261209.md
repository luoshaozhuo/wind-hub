# wind-hub Storage P1-A 停机恢复集中独立验收

- 执行：Claude（独立审查/静态/测试/Fixture/小范围修复）
- 日期：2026-12-09
- 分支：`feat/frozen-design-implementation-20261207`
- 起始 HEAD：`ca975b455ae20d68f6e5af84130286688005338b`
- ChatGPT 交付 HEAD：`fa491775df24fabc2e70504396e655bd78fcd179`（12 提交，2 文件 +342 行）
- 复测后工作树：含本轮 3 处小范围生产修复（2 项 P1 缺陷闭合）、1 项静态收敛、4 项新测试（`test_offline_recovery_chain_real.py`）

```ini
FROZEN_DESIGN_UNCHANGED = YES

OFFLINE_RECOVERY_INSTALL = PASS
STARTUP_RECOVERY_GUARD = PASS
REAL_TDENGINE_RESTORE = PASS
REAL_SQLITE_ARCHIVE_RESTORE = PASS
OLD_IO_DRAIN = PASS
KAFKA_REPLAY_ORDER = PASS
KAFKA_OFFSET_SAFETY = PASS
RECOVERY_QUERY_ISOLATION = PASS
RESTORE_FAILURE_ISOLATION = PASS
RESTORE_ROLLBACK_SAFETY = PASS

SINK_ACCEPTANCE = YES
STORAGE_ACCEPTANCE = YES

P0_OPEN = 1
P1_OPEN = 0
P2_OPEN = 2
P3_OPEN = 5

READY_FOR_B8 = YES
PRODUCTION_READY = NO
```

**裁决要点**：
1. **真实停机恢复端到端闭合（阶段 A-F）**：旧实例真实启动消费→安全停机（未确认不提交、
   尾部留 Kafka、挂起 I/O 产生持久阻断围栏）→备份→隔离恢复→离线发布
   （PREPARING→READY）→**正式 Storage 从恢复目录经真实 Configuration DTO 启动**→
   Kafka 有序重放（同 ts 1500→1600、同内容幂等）→恢复窗口查询 UNAVAILABLE→
   完成后查询恢复→SQL/RPC/Offset/归档一致→重启仍可用。§八 10 项全数满足，
   **STORAGE_ACCEPTANCE=YES，READY_FOR_B8=YES**（阶段 B 关闭）。
2. 本轮发现并以最小修复闭合 **2 项 P1 生产缺陷**（详见 §5）：taosdump 恢复丢库参数
   致恢复后首写被拒；STMT2 千行上限 vs 两千行摄取批致同设备积压回放即阻断。
   两项均以真实反例复现、最小修复、链路复测闭合，**建议 ChatGPT 复核修复形态**。
3. P0 系统级分项（Configuration 静态归属/CLI TOCTOU/跨主机归属）维持既有归属单独跟踪，
   按本轮最小设计原则**不阻断**单实例停机恢复验收与 B8 准入。

---

## 1. Git 起止 HEAD 与变更清单

### 1.1 ChatGPT 交付（`ca975b455..fa491775d`，2 文件 +342 行）

| 提交 | 内容 |
|---|---|
| `767bc51e2` | `instance_recovery_install.py`（新增 327 行）：失败闭合的离线发布入口 |
| `cebe71277` | `main.py`：发布不完整时拒绝服务启动（启动守卫） |
| `8f87d327c` | 发布前核验物理历史与语义摘要 |
| `2cfa88880`/`fa491775d` | 风格整理 |
| `d39fcde7c`/`dd0cf49dd` | 发布标记换行字节修正 |
| `62fd87e4e`/`706414a67`/`f113cb730` | `recovery_target_endpoint` 绑定与启动端点一致性守卫 |
| `19199e9cd` | CLI 预期失败面净化 |
| `984930880` | 灾难恢复不依赖源库在线（仅复检恢复目标） |

### 1.2 本轮修改（小修复+测试）

| 提交 | 文件 | 内容 |
|---|---|---|
| fix | `tdengine_backup.py` | 备份捕获 `SHOW CREATE DATABASE` 全参数 DDL 入 manifest（+兼容校验） |
| fix | `instance_recovery_stage.py` | 恢复前按 manifest 原始 DDL 预建库（taosdump 导入 `IF NOT EXISTS` 空操作保真） |
| fix | `tdengine_backend.py` | `insert_wide_batch` 按 ≤1000 物理行序贯 STMT2 分片 |
| fix | `instance_recovery_install.py`/`main.py` | SIM102/变量遮蔽（本轮新增静态债清零） |
| test | `test_offline_recovery_chain_real.py` | 4 项链路测试（阶段 A-F、守卫、故障矩阵、停机超时） |

## 2. 冻结设计 Blob SHA 校验

```text
git diff --stat ca975b455..fa491775d -- docs/design/  → 0
git status --short docs/design/                        → 0
```

**FROZEN_DESIGN_UNCHANGED = YES**。未改冻结 Proto、SQLite 主 Schema、正式配置 DTO；
本轮最小设计原则（无跨主机热备/无分布式租约/无全局 Epoch）得到遵守——交付与修复均未
引入被禁机制；`require_empty_kafka_group` 仅作补充证据（其文档明示非物理围栏，§4 反例）。

## 3. 逐文件代码与设计符合性审查

### 3.1 `instance_recovery_install.py`（新增 327 行）

| 检查项 | 裁决 | 说明 |
|---|---|---|
| 接口可真实调用 | PASS | CLI/API 双路径实测（含 `--secret-env` 换行拒绝） |
| Stage→Install→Startup 文件契约 | PASS | `recovered_identity.sqlite3`→`storage_metadata.sqlite3`；`identity_archive/records.sqlite3`→同构；`semantic-bindings` 集合逐一 SHA-256 对 manifest `archive_sha256`；`recovery_target_endpoint` 字节精确 |
| PREPARING/READY 顺序与持久化 | PASS | O_EXCL 0o600 PREPARING+目录 fsync **先于任何复制**；READY 为最后持久动作（kill 中途实测残留 PREPARING） |
| 失败不得变可启动实例 | PASS | `except BaseException: 回写 PREPARING`（kill 无法执行除外——由 PREPARING 预写兜底，实测） |
| 主库/归档/绑定匹配 | PASS | 三组 SHA-256（账本/归档/逐绑定）+ 端到端复检 |
| 归档独立持久卷 | PASS | `_check_install_root`：仅允许空 `identity_archive` 挂载点且 st_dev 不同 |
| endpoint 与 Configuration 一致 | PASS | 链路实测启动守卫匹配通过/错配拒绝 |
| 旧普通目录不受影响 | PASS | `recovery_state` 不存在→守卫直接放行（守卫测试三态矩阵） |
| 异常/权限/符号链接/TOCTOU/fsync | PASS | O_NOFOLLOW/O_EXCL/0o600/目录 fsync/复制后复算摘要；故障矩阵 7 路全拒 |
| 发布后启动死路径/重启 | PASS | 主链阶段 D 真实启动+消费+查询+**重启再查询**均过 |

### 3.2 `main.py` 启动守卫（+15）

`recovery_state` 存在⇒必须 `b"READY\n"`；`recovery_target_endpoint` 必须与
`config.tdengine.endpoint` **字节相等**；符号链接拒；无标记普通目录零影响。
真实子进程三态拒绝（PREPARING/GARBAGE/端点错配）各 rc=1 + 净化日志实证。

### 3.3 既有六文件回归审查（stage/preflight/admission/ledger/identity_archive/kafka_consumer）

空组检查/语义绑定复制/journal_mode/提交后 inode 复核/双侧边界复检行为与既有 133 项
回归**零冲突**；`require_empty_kafka_group` 双侧调用（发布前后）无副作用（§4.9 证据）。

## 4. 阶段 A-F 真实证据（真实 Kafka 3.9.1 / TDengine 3.3.6.13 / taosdump 3.3.6.13 / SQLite）

测试：`tests/storage_service/lifecycle/test_offline_recovery_chain_real.py`（4 nodeid，退出码 0）。
环境：r5 栈 + 隔离目标容器 + 宿主提取 taosdump 3.3.6.13 + **真实 Configuration**
（Seed 副本 + 生产 `ConfigurationRpcService`）+ **真实 `storage_service.main.serve` 子进程**
（`CONFIGURATION_ENDPOINT=configuration:<port>`，`GRPC_DNS_RESOLVER=native`+hosts 覆盖）。

### 阶段 A：旧服务安全停机（`test_old_instance_drain_timeout_never_claims_safety` + 主链）

| 验证点 | 裁决 | 证据 |
|---|---|---|
| 停止接收新数据 | PASS | SIGTERM 后 LeaveGroup、无新消费（日志） |
| 原生 TDengine I/O 明确终结 | PASS | 干净停机 rc=0 后行集稳定；挂起 I/O 写超时→UNKNOWN |
| UNKNOWN 不被误认成功 | PASS | 挂起写**零确认**（committed=0）+ 持久 `blocked_partitions` 围栏=1 |
| 连续提交位点可信 | PASS | 仅确认记录推进（committed=1 于 off0 持久确认后） |
| 未提交记录保留 Kafka | PASS | 主链停机后 committed=1 < end=1003（尾部 1002 条留存） |
| 停机超时不宣布安全恢复 | PASS | 挂起场景：rc∈{0,1} 且日志含 fail-closed/blocked，绝无成功宣称 |
| 停止后无残余写入任务 | PASS | 停机后 SQL 行集不变（主链断言） |

### 阶段 B：隔离恢复

完整实例级备份（主库+身份归档）+ 多 Farm 真实 taosdump + 真实 Kafka checkpoint
（committed=1/end=1003）+ 联合预检 + 独立空白 TDengine 原生恢复 +
独立 SQL 核对（值/时间/质量/TAG，含 3000 行积压独立 ts）+ `STAGED_NOT_ACTIVATED`。
**原库不可访问场景**：`install_offline_recovery` 仅依赖不可变工件与恢复目标可读
（`984930880`），主链备份后未再访问源库值级比对即完成发布（灾难恢复路径）。

### 阶段 C：离线发布（主链 + `test_install_fault_matrix_never_publishes_partial_history`）

| 验证点 | 裁决 | 证据 |
|---|---|---|
| 目标目录必须为空 | PASS | 目录冲突注入拒绝 |
| 独立持久归档卷 | PASS | 同设备子目录（卷丢失）拒绝；挂载点空目录通过 |
| PREPARING 先发布 | PASS | kill 中途实测残留 `PREPARING\n` 且无端点文件 |
| 完整复制+SHA-256+权限+持久化 | PASS | 三组摘要+fsync；篡改账本拒绝 |
| 恢复目标仍可读 | PASS | 发布前 `_verify_restored_tables`；目标停机拒绝 |
| 再查 Kafka/工件 | PASS | 双侧 `check_group`；位点漂移拒绝 |
| 全过才 READY | PASS | READY 为最后持久写；kill 后 READY 根自证完整（文件集+绑定+端点） |
| 不改 Offset/不启消费 | PASS | 发布前后 committed=1 不变 |

故障注入 7 路全拒（复制中断/账本篡改/目录冲突/卷丢失/位点漂移/目标失联/kill -9 中途），
任何失败状态恒为 `PREPARING\n` 或不存在；**弃用目标重新恢复**成功（回退安全 §5.F）。

### 阶段 D：正式 Storage 启动（主链）

真实 Configuration DTO 驱动 `serve()` 子进程：恢复目录启动、消费可用、
历史语义绑定未被清除（`semantic-bindings/<dev>.binding` 原样保留）、
**重启后身份归档仍可用**（二次启动+查询 1600 断言）；Common 状态/RPC/消费态一致。
启动守卫负例三态全拒（独立测试）。

### 阶段 E：Kafka 有序重放与查询恢复（主链）

| 验证点 | 裁决 | 证据 |
|---|---|---|
| 重放按 Offset 顺序 | PASS | 同 ts 异值 1500(历史)→1600(尾部) 最终 **1600**（后到大 offset 优先） |
| 同内容重复消费幂等 | PASS | off1 同 record_id/内容副本→行值仍 1600、行数不变 |
| UNKNOWN 未终结不竞争重写 | PASS | 阶段 A 围栏+启动 `interrupt_unfinished()` 语义（既有 10 项 fence 套件回归绿） |
| Offset 仅真实持久确认后提交 | PASS | 连续前缀推进至 3003/3004，逐段确认 |
| 未达恢复边界查询 UNAVAILABLE | PASS | 真实 RPC `UNAVAILABLE`（与连接拒绝严格区分）恢复窗口实证 |
| 完成后查询恢复 | PASS | settle 后 QuerySamples OK |
| SQL/RPC/Offset/归档一致 | PASS | SQL 值/质量/TAG 读回 + RPC 行 + committed 3004 + 归档幂等断言 |
| 设备级 FIFO/跨分区无错误覆盖 | PASS | 同分区单设备顺序+同 ts 单行断言；跨分区证据沿 P1-A 套件 |

### 阶段 F：中断与回退

PREPARING 失败隔离可弃用 ✓；READY 前无部分查询可见（守卫+查询隔离）✓；
READY 后启动失败不推 Offset（守卫 rc=1 时零消费）✓；未消费前可废弃重来 ✓；
已确认新写入后**无任何自动回退代码**（无回退即无危险回退；操作员纪律入 §10）。

## 5. 本轮发现并闭合的 P1 生产缺陷（复现与最小修复）

| # | 缺陷 | 复现 | 最小修复 | 验证 |
|---|---|---|---|---|
| F-1 | **taosdump 恢复丢库参数**：taosdump 3.3.6.13 转储 `dbs.sql` 仅保留 REPLICA/DURATION/KEEP/PRECISION/MINROWS/MAXROWS/COMP，导入后 VGROUPS 4→2、WAL_LEVEL 2→1、WAL_FSYNC_PERIOD 0→3000（服务器默认填充）→ 恢复后首写被 `_reconcile_database_retention` 参数对账拒绝 → **全部回放永久阻断**（TDENGINE_WIDE_IO_UNKNOWN） | 双容器 dump/restore 后 `SHOW CREATE DATABASE` 字节对比（实测） | 备份把 `SHOW CREATE DATABASE` 全参数 DDL 记入 manifest（`historical_configuration.database_ddl`，校验兼容新旧键集）；stage 在 taosdump 导入前按该 DDL **预建库**——导入的 `CREATE ... IF NOT EXISTS` 空操作保真 | 预建后恢复 DDL 全参数一致（实测）；主链阶段 E 全通 |
| F-2 | **STMT2 千行上限 vs 摄取批两千行**：`write_wide_stmt2`/`bind_wide_columns` 硬拒 >1000 物理行，而摄取批 `batch_max_rows` 合法上限 2000 且缓冲 10000——**同设备积压回放 >1000 行单 flush 即 ValueError→UNKNOWN→分区阻断**（重放死锁） | 3000 行同设备积压回放：offset 501 起 `TDENGINE_SCHEMA_CONFLICT` 阻断（账本证据） | `insert_wide_batch` 按 ≤1000 物理行序贯 STMT2 分片（顺序保持；任一分片失败仍整批 UNKNOWN 围栏） | 3000 行积压一次回放全通 |

两项均为真实反例驱动的最小修复（合计 ≈45 行/3 文件），不动任何冻结契约；
**建议 ChatGPT 复核**（尤其 F-1 的 manifest 字段扩展）。

## 6. 代码复杂度与回退审查（任务 §六）

- **未发现过度设计**：交付严格遵守最小设计原则——无跨主机 Owner 假设、无分布式租约、
  无全局 Epoch、无独立激活编排器；`require_empty_kafka_group` 文档明示仅为补充证据。
- **分层预检不冗余**：stage/install/admission 各自的 `verify_recovery_set` 复检分别关闭
  不同时间窗的 TOCTOU（复制间/发布间/启动间证据漂移），属"必须保留"的完整性证据链，
  不作删除。
- **必须保留项全数在位**：身份归档与幂等冲突保护、UNKNOWN I/O 隔离、Kafka 连续确认、
  完整备份与物理恢复证据、不完整恢复禁止启动、恢复期查询隔离——回归 133 项零删减。
- 可选清理（未动）：`_restore_dump` 累计超时 2× 上限（P3）、大库 VACUUM 窗口（P3）。

## 7. 集中静态门禁与回归（原始结果）

| 门禁 | 原始结果 | 分类 |
|---|---|---|
| `ruff check src tests` | 67 errors（全 `src/energy_manager/*`） | 全仓历史债；本轮文件 0 |
| `ruff format --check src tests` | 37 would-be-reformatted（energy_manager 等） | 全仓历史债；本轮文件 0 |
| `mypy src` | 58 errors / 11 files | 既有基线 |
| `lint-imports` | 22 kept / 0 broken | PASS |
| `compileall` | exit 0 | PASS |
| Proto 一致性 | exit 0、contracts/ 零 diff | PASS |
| 测试结构 | PASS（270 文件） | PASS |
| **Storage lifecycle 全套（unshare+taosdump）** | **133 passed / 0 failed / 0 skipped**（342s，退出码 0） | PASS |
| Storage ingestion/replay/query/backup | 生命周期目录 133 项含全部四面（ingestion×20/replay×…/queries/backup）；模块非真实组 328 passed/18 skipped（skip=卷挂载 NOT_RUN） | PASS |
| Sink 必要回归（真实 Redis） | 268 passed / 7 deselected | PASS |
| 真实 Kafka/TDengine/SQLite 集成 | r5 栈+目标容器+真实 Configuration+真实 serve 全程 | PASS |
| 真实停机恢复端到端 | 阶段 A-F（§4） | PASS |
| 600 秒正式容量工况 | **NOT_RUN**（本轮未运行；20s 探测 241k 值/s 仅作记录） | NOT_RUN |

## 8. 测试 nodeid 与环境证据

```text
tests/storage_service/lifecycle/test_offline_recovery_chain_real.py::
  test_full_offline_recovery_chain_a_to_e                       # 阶段 A-E 主链
  test_startup_guard_rejects_incomplete_and_mismatched_roots    # 阶段 D/F 守卫三态
  test_install_fault_matrix_never_publishes_partial_history     # 阶段 C/F 故障矩阵
  test_old_instance_drain_timeout_never_claims_safety           # 阶段 A 排空超时
```

真实环境：Kafka 3.9.1（KRaft）、TDengine 3.3.6.13×2（源/隔离目标）、taosdump 3.3.6.13、
SQLite（含独立归档卷 bind-mount）、Seed 迁移副本+生产 ConfigurationRpcService、
`storage_service.main` 真实子进程。Kafka Offset 证据：边界 committed=1/end=1003→
重放连续前缀 3003→幂等副本 3004；TDengine SQL 证据：同 ts 1600 终值、质量位图、TAG 集、
3001 行计数、恢复 DDL 全参数；SQLite 证据：blocked=1 围栏、archive 行、READY/PREPARING 标记。

## 9. P0/P1/P2/P3 遗留台账

| # | 级别 | 内容 | 状态 |
|---|---|---|---|
| P0 系统级（Configuration 静态归属/CLI TOCTOU/跨主机部署归属） | P0 | OPEN（系统级责任维持原归属；按本轮最小设计不阻断 B8） |
| F-1 taosdump 恢复丢库参数 | P1 | **本轮关闭**（DDL 捕获+预建，待 ChatGPT 复核） |
| F-2 STMT2 千行上限回放阻断 | P1 | **本轮关闭**（序贯分片，待 ChatGPT 复核） |
| P2-1 源端比较期间写入归因文案笼统 | P2 | OPEN（沿上轮） |
| P2-2 启动期 SIGTERM 排空悬挂（TDengine 无响应于 backend.open 时信号不退出） | P2 | OPEN（停机活性缺口；运行期停机语义已证安全） |
| P3-1 admission/stage manifest 三次裸读（KeyError 面） | P3 | 记录 |
| P3-2 `_restore_dump` 累计超时 2× 上限 | P3 | 记录 |
| P3-3 大库迁移 VACUUM 停机窗口 | P3 | 记录（runbook） |
| P3-4 硬预算不随卷容量重估（N-6 遗留） | P3 | 记录 |
| P3-5 `recovery_state` 标记文件写入未收紧权限（umask 0644） | P3 | 记录 |

## 10. B8 准入裁决

**READY_FOR_B8 = YES**。§八 10 项验收条件全数以真实证据满足（§4）；无新开 P0/P1
（本轮两项 P1 已闭）；单实例停机恢复流程完整覆盖 Stage→Install→Startup→Replay→Query。
附注：(1) F-1/F-2 修复建议 ChatGPT 复核确认形态；(2) 系统级 P0 单独跟踪不入本模块准入；
(3) 旧实例停机恢复期间禁止重启竞争消费、已确认新写入后禁直接回退过时库——为操作纪律，
由部署 runbook 承载（无自动回退代码可误用）。阶段 B 关闭，进入 B8 继续完成冻结
《跨模块测试设计》全部真实测试；PRODUCTION_READY 保持 NO，不提前宣布。
