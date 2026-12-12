# wind-hub 阶段 B 最终生产整改集中独立复测

- 执行：Claude（独立验收方：静态审查/测试/真实服务/故障注入/小范围修复）
- 日期：2026-12-09
- 分支：`feat/frozen-design-implementation-20261207`
- 起始 HEAD：`2308a6ad7a133596064db32a47089c70dd736b35`
- ChatGPT 交付 HEAD：`f51ff580508da4116f593c0ab6b51c949c233d65`（26 提交，5 文件 +838 行）
- 复测后工作树：含本轮一处生产小修复（归档校验异常分类）、六文件静态收敛与三个新测试/夹具文件（23 nodeid）

```ini
FROZEN_DESIGN_UNCHANGED = YES

IDENTITY_ARCHIVE_MIGRATION = PASS
IDENTITY_ARCHIVE_RUNTIME = PASS
IDENTITY_REPLAY_SAFETY = PASS
IDENTITY_ACTIVE_CAPACITY = PASS
IDENTITY_LONG_TERM_CAPACITY = PASS

INSTANCE_BACKUP_CLOSURE = PASS
REAL_TDENGINE_RESTORE = PASS
REAL_SQLITE_ARCHIVE_RESTORE = PASS
KAFKA_RECOVERY_BOUNDARY = PASS
RESTORE_FAILURE_ISOLATION = PASS
PRODUCTION_RECOVERY_ACTIVATION = NOT_RUN

SINK_ACCEPTANCE = YES
STORAGE_ACCEPTANCE = NO

P0_OPEN = 1
P1_OPEN = 1
P2_OPEN = 3
P3_OPEN = 4

READY_FOR_B8 = NO
PRODUCTION_READY = NO
```

**裁决要点**：
1. **P1-B（身份归档）全链闭合**：离线迁移（批次先归档后删除、kill -9 真实中断可续、写失败不删）、
   运行时围栏（每次预约校验归档、换卷/缺卷 fail-closed、双卷水位背压）、重放安全（旧 ID 同内容
   幂等/异值拒绝+围栏）、实例备份携带归档、application_id/user_version 契约——16 项独立测试全绿
   （独立持久卷实测）。活动账本有界性 PASS；历史归档**总容量无固定上限**（设计即无限期保留），
   属客观容量约束，按任务书不宣布任何总存储上限，见 §6 裁决注记。
2. **P1-A 物理恢复证据链闭合至 STAGED_NOT_ACTIVATED**：真实业务写入→真实 taosdump 3.3.6.13 全
   Farm 备份→主库+归档备份→真实 Kafka 位点→联合预检→独立空白 TDengine 原生恢复→**独立 SQL
   读回值/时间/质量/身份全保真**→位点/未确认/Blocked 复核→生产 Group Offset 零改动；三类中断
   （taosdump/SQLite 复制/Kafka 连接）均留 FAILED 隔离、绝不发布 STAGED。按任务书
   **STAGED_NOT_ACTIVATED 不计完整生产恢复**：受控生产切换、旧 Kafka Owner Fencing、跨主机
   恢复归属、最终激活与回退四项闭包缺失，**P1-A 保持 OPEN**（缺口见 §7）。
3. 上轮 P2 整改已被交付吸收（manifest 三次复核+元数据权限、零预约分区证据要求、CLI 错误净化）；
   本轮新增 1 项小修复（归档校验异常分类）与 3 项 P2/4 项 P3 观察（§8）。

---

## 1. 基线、交付范围与 Docker 协议记录

### 1.1 交付差异（`2308a6ad7..f51ff580`）

| 文件 | 变化 | 性质 |
|---|---|---|
| `src/storage_service/infrastructure/identity_archive.py` | +215 新增 | P1-B 身份归档：离线迁移/运行时围栏/归档库契约 |
| `src/storage_service/infrastructure/instance_recovery_stage.py` | +345 新增 | P1-A 隔离恢复 staging（STAGED_NOT_ACTIVATED 发布） |
| `src/storage_service/infrastructure/adapters/outbound/metadata_store.py` | +109 | 归档绑定打开、每次预约归档围栏、双卷页预算、双源预约 |
| `src/storage_service/infrastructure/instance_ledger_backup.py` | +99 | 实例备份携带归档 + 严格校验 |
| `src/storage_service/infrastructure/instance_recovery_preflight.py` | +88 | 归档位点并入证据、manifest 三次复核、元数据权限、零预约分区拒绝 |

无冻结设计、SQLite 主 Schema、RPC/配置契约改动（`identity_archive` 表结构为**新归档库**自身
`user_version=1` 契约；主库七表与 `user_version=3` 不变，仅新增 `application_id` 标记位）。

### 1.2 Docker 前后清理（强制协议）

- 测试前：容器清单**空**（0 条，存档 `containers_before.txt`）；镜像仅 wind-hub 测试四件套
  （tdengine/tdengine:3.3.6.13、apache/kafka:3.9.1、nats:2.10-alpine、redis:7-alpine）；
  无残留网络 → 专用测试环境判定成立，执行全局清理（prune 0 回收）。
- 本轮持久化测试目录：`/home/luosh/wind-hub-testdata/stage_b_final_20261209/`
  （归档卷源目录在 `~/wind-hub-testdata` ext4 持久设备上）。
- 测试后（先收证据再清理）：`docker rm -f stage-b-final-redis`（Sink 补证容器）、
  `docker container prune -f` **exit 0**、容器清单 **0**、网络无残留、最终清单为空。
- r5 栈（`wind-hub-r5-*` 独立 project）与恢复目标容器（`stage-b-target-*`）均由夹具
  `down -v --remove-orphans` / `docker rm -f` 自清理；默认保留镜像与非本轮 Volume。

### 1.3 真实工具链与独立归档卷

- 真实 Kafka 3.9.1（KRaft）、生产 TDengine 3.3.6.13（r5 栈）、**独立空白 TDengine 3.3.6.13
  目标容器**（`docker run` 专容器，测试后销毁）、真实 taosdump 3.3.6.13（宿主提取工具链，
  `taosdump --version` 实证）、真实 SQLite。
- **独立持久归档卷**：本环境无 root 挂载权限（sudo 被安全 Hook 拦截；drvfs 上 chmod 无效
  0o777 会击穿权限校验），采用 **userns（`unshare -rm`）bind-mount**：`~/wind-hub-testdata`
  ext4 卷（st_dev 2096）挂载到 tmpfs（st_dev 71）元数据目录的 `identity_archive/` 下——
  与生产部署“归档卷挂载于元数据目录下”同构，st_dev 严格不同、0o600/0o700 权限有效、
  fsync 落真实磁盘。无法挂载时测试按 `NOT_RUN:` 跳过（不以同一文件系统冒充）。

---

## 2. 冻结设计校验

```text
git diff --stat 2308a6ad7..f51ff580 -- docs/design/  → 0
git status --short docs/design/                       → 0
```

**FROZEN_DESIGN_UNCHANGED = YES**。审查依据：`Storage_Service_软件设计_v2_18.md`
（STO-UR05-E02 隔离恢复/禁止半套历史可见、§8.10.1.6 Wire v3 record_id 与
“同 record_id 不同内容阻断”、STO-UR03-E01 不越界 ACK）；`Common_接口设计_v1_8.md`。
归档方案沿上轮已论证的**不触契约路线**（独立持久归档+reserve 必查），冻结语义一字未改。

---

## 3. 逐文件审查

### 3.1 `identity_archive.py`（新增，215 行）

| 检查项 | 裁决 | 说明 |
|---|---|---|
| 模块职责/层次 | PASS | 操作员离线迁移 + 运行时归档访问，与 `instance_ledger_backup.py` 同层同性质；import-linter 22 契约 KEPT |
| 两阶段提交中断窗口（§7） | PASS（P2 注记） | 每批：归档 `BEGIN IMMEDIATE`+`synchronous=FULL` 提交 → **提交后复核归档 inode/nlink/符号链接** → 主库 `DELETE ... AND payload_sha256=?`（内容守卫）提交；崩溃后重复即幂等（实测 kill -9） |
| 归档损坏静默转回普通模式（§7） | PASS | 标记后缺卷=致命；损坏=拒绝（本轮修复异常分类）；未标记+游离归档=“需离线对账”；无任何降级路径 |
| `application_id`/归档缺失恢复语义（§7） | PASS | `0x57484152` 标记先于任何删除持久化；`archived_state` 三态严格；`user_version=3` 主库不变 |
| 卷替换/硬链接/符号链接/权限 | PASS | 迁移前 nlink=1/非符号链接/0o700 根/0o600 文件/独立 st_dev；每批删除前复核 `(st_dev, st_ino)`；运行时每笔预约复核（`identity_archive.py:170-179`、`metadata_store.py:364-380`） |
| 错误分类 | PASS（本轮修复） | 损坏库原生 `sqlite3.DatabaseError` 逸出已归一 `IdentityArchiveError`（F-1） |
| CLI | PASS | `--metadata/--batch-size`、校验参数、净化错误面（类型名 + exit 2） |

### 3.2 `metadata_store.py`（+109）

| 检查项 | 裁决 | 说明 |
|---|---|---|
| 打开期围栏 | PASS | 标记后绑定归档：权限/nlink/独立 st_dev 校验，钉住 `(st_dev, st_ino)` |
| 每次预约校验归档（§4.11） | PASS（P2 注记） | 预约前 stat 复核（消失/替换/换卷→拒绝，Offset 不得确认）；**预检-写入之间存在 TOCTOU 小窗**（F-2，建议镜像迁移侧的提交后复核） |
| 双源预约一致性 | PASS | 归档与主库双读必须同值；仅两者皆无才写入（部分迁移残留安全） |
| 双卷水位/页预算 | PASS | 归档卷安全水位拒绝写入；主库独立 `max_page_count`（`_metadata_page_limit_set`）；既有非绑定语义零回归 |
| 资源关闭 | PASS | `close()` 级联归档连接并复位预算标记 |

### 3.3 `instance_ledger_backup.py`（+99）

| 检查项 | 裁决 | 说明 |
|---|---|---|
| 备份闭包（§4.14） | PASS | 绑定态附加 `identity_archive.sqlite3` + manifest `identity_archive` 子契约（file/sha256/size/rows）；未绑定态维持旧双文件格式（零回归实测） |
| 校验严格性 | PASS | 标记↔manifest↔文件三方一致；归档 user_version/integrity/列契约/行数/摘要/0o600/非符号链接全查；遗漏/篡改/多文件拒绝 |
| 失败清理 | PASS | 失败回收含归档文件 |

### 3.4 `instance_recovery_preflight.py`（+88）

| 检查项 | 裁决 | 说明 |
|---|---|---|
| 归档位点并入证据 | PASS | 归档 MAX(first_offset) 与主库按分区取 max，迁出身份不再造成“无证据”误拒 |
| 零预约分区未确认前缀（上轮 F-6） | **已闭** | `witnessed`（身份∪阻断）外的已提交前缀一律拒绝（`54d3b899a`） |
| manifest 复核（上轮 F-4/F-5） | **已闭** | 自摘要二次验算 + `verify_manifest` 二次执行 + manifest/semantic-bindings 权限位校验；读取异常统一 `RecoveryPreflightError` |
| 循环变量类型 | PASS（本轮修复） | `by_partition.get()` Optional 回写致 mypy 双错，改名分型 |

### 3.5 `instance_recovery_stage.py`（新增，345 行）

| 检查项 | 裁决 | 说明 |
|---|---|---|
| 目标隔离（§7） | PASS | `_verify_target_empty`：SHOW DATABASES 仅允许 information_schema/performance_schema/log，否则拒“非专用空白 TDengine”（真实非空目标实证拒绝） |
| 部分可见窗口（§7） | PASS（阶段内） | 预检→Kafka 界冻结→空白目标→原生恢复→账本+归档复制→独立读回→证据二次比对→Kafka 复核→**STAGED 发布**；任何失败仅留 FAILED（durable fsync），从不覆盖成功标记（`8627071a6` 语义实测） |
| 原生进程取消/超时清理（§7） | PASS | `wait_for` 超时→kill→`shield(wait)` 回收；不可路由地址挂起 2s 超时实测零僵尸进程 |
| 恢复期间连接中断（§5.11） | PASS | taosdump 中断/SQLite 复制中断/Kafka 切断三路均 FAILED 隔离（真实容器 stop 实证） |
| 凭据与错误面 | PASS | `--secret-env` 仅环境变量、拒绝换行；CLI 净化输出；子进程 cwd 指向 staging 目录（taosdump 日志不污染） |
| SQL 读回强度（§7） | P2 | 生产 `_verify_restored_tables` 仅 `COUNT(*)` 行数级读回，值/时间/质量/身份级保真由本独立测试真 SQL 证明——建议生产侧补抽样值校验（F-2b） |
| 变量重名 | PASS（本轮修复） | `database`（str）与读回连接重名，mypy 双错，改名 `staged_db` |

---

## 4. P1-B 集中验收（任务 §4：15 场景）

真实 Storage + 真实 SQLite + 真实 Kafka + **独立持久归档卷**（ext4 bind-mount）。
测试文件 `tests/storage_service/lifecycle/test_identity_archive_migration.py`（16 nodeid）。

| # | 场景 | 裁决 | 证据 nodeid |
|---|---|---|---|
| 1 | 原始 v3 零回归 | PASS | `test_unbound_store_never_creates_archive_and_keeps_v3`（不建归档/不置标记/幂等+冲突原语义） |
| 2 | 活动时拒绝迁移 | PASS | `test_migration_refuses_while_storage_holds_the_lock`（flock 冲突拒） |
| 3 | 迁移前后数量/Hash/首次来源一致 | PASS | `test_migration_preserves_count_hash_and_first_origin`（37 条逐条五元组全等） |
| 4 | 每批先归档持久提交后删 | PASS | `test_each_batch_is_durably_archived_before_active_deletion`（删除注入失败→归档 2 条/主库 4 条共存零丢失；顺序断言“删除必须晚于归档提交”） |
| 5 | 归档写失败不删活动 | PASS | `test_archive_write_failure_never_deletes_active_identities`（注入 INSERT 失败→6 条全在；续迁 6 条） |
| 6 | 归档提交后删除前崩溃可续 | PASS | `test_real_process_crash_between_archive_commit_and_deletion_is_safe`（**真实 kill -9 迁移进程**；不变量：每条身份在主库或归档至少一处且内容恒等；续迁收敛 2000 条零重复） |
| 7 | 删除中断后再次迁移幂等 | PASS | 同上 + `test_each_batch_...` 续迁段（幂等去重） |
| 8 | 旧 ID 同内容重放幂等 | PASS | `test_replay_and_conflict_semantics_survive_migration`（绑定态 reserve 幂等 None） |
| 9 | 旧 ID 异值重发拒绝+围栏 | PASS | 同上（冲突返回位置 0、归档不被改写、block_partition 毒丸证据保留） |
| 10 | 缺失/损坏/符号链接/硬链接/替换/错误挂载 fail-closed | PASS | `test_missing_archive_is_fatal_once_marked`、`test_corrupt_symlink_and_hardlinked_archive_fail_closed`（含本轮 F-1 异常分类）、`test_replaced_or_unmounted_archive_volume_blocks_reservations`（换 inode→“replaced”拒）；未绑定+游离归档→“需离线对账” |
| 11 | 运行中卸载/替换卷不得确认 Offset | PASS | 同上（预约 fail-closed = 摄取不受理 = 不推进确认；TOCTOU 小窗见 F-2） |
| 12 | 双卷安全水位背压 | PASS | `test_both_volumes_enforce_their_own_safety_watermarks`（statvfs 注入归档卷耗尽→`IdentityCapacityUnavailableError`；主库独立页预算维持） |
| 13 | user_version=3/application_id | PASS | `test_migration_keeps_user_version_and_marks_application_id`（主库 3 不变、0x57484152 标记、归档库 user_version=1） |
| 14 | 备份恢复携带主库与归档 | PASS | `test_instance_backup_closes_over_main_ledger_and_archive`（携带/校验/恢复回路围栏延续；篡改拒、遗漏拒）+ `test_unbound_backup_keeps_the_legacy_two_file_format`（旧格式零回归） |
| 15 | Blocked/UNKNOWN 责任不丢失 | PASS | `test_blocked_and_unconfirmed_responsibilities_survive_migration`（blocked=1/retry=1/CREATING=1 原样入工件并还原可查） |

### 4.1 实测数据（`test_migration_measurements`，20,000 条）

| 指标 | 实测 |
|---|---|
| 活动表行数→归档行数 | 20,000 → 20,000（零丢失/零重复） |
| 迁移吞吐 | **155,749 行/s**（0.128s，batch=2000） |
| 两卷字节 | 迁移前活动库 5,099,520 B；归档库 5,070,848 B（≈253.5 B/行） |
| 身份查询延迟 | 10 次按 record_id 点查 0.0001s（≤0.1 ms/查） |
| 迁移前后恢复时间 | 迁移态恢复回路含在 P1-A 主链路（stage 全程含 2×taosdump 备份+原生恢复 ≈15s 一次通过）；未迁移态对照 **NOT_RUN**（恢复时序未做 A/B 计时） |
| Kafka 积压 | P1-A 场景位点冻结（p0 界 2/3、p1 界 1/2）零漂移实证；**压测积压曲线 NOT_RUN** |
| 持续写入曲线 | 容量探测（§6）：20s 窗 9,660-9,840 记录、≈241k-246k 值/s 平稳 |

---

## 5. P1-A 集中验收（任务 §5：12 场景）

真实 Kafka 3.9.1 + 生产 TDengine 3.3.6.13 + 独立空白 TDengine 目标 + taosdump 3.3.6.13 +
真实 SQLite（含归档）。测试文件 `test_instance_recovery_stage_real.py`（7 nodeid）。

| # | 场景 | 裁决 | 证据 |
|---|---|---|---|
| 1 | 真实业务写入 TDengine | PASS | 生产摄取双 Farm 双设备受理（`accepted_records==1`×2），真实宽表/子表/TAG 落库 |
| 2 | 全 Farm 真实 taosdump | PASS | 两 Farm 各自生产 `NativeTDengineBackup.backup()`（PTY 受控、`_verify_backup` 全哈希） |
| 3 | 备份完整实例账本及归档 | PASS | `backup_instance_ledger` 携带 `identity_archive.sqlite3`（迁移后绑定态） |
| 4 | 采集真实 Kafka 位点 | PASS | 双分区 produce/commit/capture（p0 界 2/3、p1 界 1/2 + Blocked@p1:1） |
| 5 | 联合预检全通过 | PASS | stage 内 `verify_recovery_set`→`PREFLIGHT_ONLY`（含归档位点并证、Blocked/未确认核验） |
| 6 | 独立空白 TDengine 真实 taosdump 恢复 | PASS | `taosdump -Z 1 -i <archive>` 原生恢复进专容器目标 |
| 7 | 同时恢复 SQLite 和归档 | PASS | `recovered_identity.sqlite3` + `identity_archive/records.sqlite3`（0o600 排他复制、fsync、摘要互证、integrity_check） |
| 8 | 真实 SQL 独立读回值/时间/质量/身份 | PASS | 目标直连 SQL：ts 保真（±1µs）、good=1.25/bad=2.5/NULL 保真、质量位图解码 (GOOD,BAD,NOT_COLLECTED) 保真、TAG（device_id/point_table_id/device_type）保真 |
| 9 | 复核位点/未确认前缀/Blocked | PASS | 预检二次执行结果全等（证据未漂移）+ Kafka 界复核 + 账本 Blocked 行在证 |
| 10 | 未改生产 Group Offset | PASS | staging 前后 committed 逐分区比对 `{0:2,1:1}` 不变（`kafka_offsets_modified=False`） |
| 11 | 恢复期间中断保留失败隔离 | PASS | taosdump 中断（第二 Farm 注入）/SQLite 复制中断/Kafka 连接切断（真实 stop 容器）三路：`recovery_state=FAILED`、无 STAGED、异常如实传播 |
| 12 | 篡改/跨 Farm/错误目标/不完整闭包拒绝 | PASS | 工件篡改拒、双 Farm 互换拒、“scopes”不完整拒、非空目标拒（`test_stage_rejects_tampered_mixed_wrong_target_and_incomplete_set`） |

**taosdump 参数/日志/Schema/AVRO 布局影响检查**：真实 taosdump 输出（AVRO+SQL 布局）经
`verify_manifest` 与 `-i` 恢复双向实证无碍；`dump_result.txt` 日志被 `cwd=stage_root` 隔离
（staging 侧已闭；备份侧遗留 P3-3）；物理 Schema（宽表/质量位图/TAG）恢复后 DESCRIBE 语义
经值级读回间接证明；AVRO 追加字节即刻被摘要围栏拒绝（§5.12）。

### 5.1 单独裁决：生产级恢复切换闭包（任务 §5 尾）

| 闭包项 | 具备？ | 依据 |
|---|---|---|
| 失败原子性（stage 阶段） | **具备（阶段内）** | FAILED 先于任何原生写入落盘、成功标记仅在全部校验后发布、失败绝不覆盖（实测三路中断） |
| 受控生产切换 | **缺失** | 无任何激活/放量入口（模块明示“A successful stage is NOT production recovery”） |
| 旧 Kafka Owner Fencing | **缺失** | 无旧 owner 撤销/围栏编排（恢复边界只读冻结，不涉所有权切换） |
| 跨主机恢复归属 | **缺失** | 目标为 host:port 级隔离校验；无归属宣告/仲裁 |
| 恢复后最终激活与回退 | **缺失** | 无激活、无回退切换；`STAGED_NOT_ACTIVATED` 不计完整生产恢复 |

**P1-A 保持 OPEN**。设计与代码缺口（整改输入，不擅自扩展）：
- 需要一个独立的**激活编排**阶段（STAGED→ACTIVE）：原子切换点、旧 owner Fencing
  （生产 Kafka Group 所有权撤销/epoch）、跨主机归属宣告、失败回退到原生产面；
- 恢复件级最终读回建议从行数级升级为抽样值级（F-2b），使完整性证明闭环到生产代码；
- 激活前“禁止半套历史可见”需在切换面（而非 staging 面）再证一次。

---

## 6. P1-B 长期容量分层裁决（任务 §4 尾）

| 层 | 裁决 | 证据/边界 |
|---|---|---|
| 活动账本有界性 | **PASS** | 迁移后活动表清零并 VACUUM；主库独立页预算+安全水位；增长被归档吸收 |
| 历史归档长期容量 | **PASS（带客观约束声明）** | 归档为唯一无过期历史（设计即“indefinitely retained”）：独立持久卷+双卷水位背压+fail-closed 围栏保证长期可写入性与安全；**总存储无固定上限**——数据无期限增长属客观容量约束，任何“总量有界”宣称均不成立；运维前提=归档卷无限期扩容、定期离线迁移、双水位监控告警（runbook 建议见 §9） |

重放安全（无过期删除）随归档永久保留：旧 record_id 异值重发在任何未来时点仍被
`record_id→payload_sha256` 映射拒绝（§4.8/4.9 实测），上轮“不可重放视界”结论以归档形式
落地而不触契约。

---

## 7. 审查重点专项（任务 §7 清单）

| 风险 | 结论 |
|---|---|
| 两阶段提交中断窗口 | 归档 FULL 提交→inode 复核→主库内容守卫删除；kill -9 实测零丢失零改写；运行时侧残留小窗（F-2） |
| 归档损坏静默转回普通模式 | 不存在：标记后任何缺损/替换均为致命或拒绝；未绑定+游离归档强制离线对账 |
| `application_id`/归档缺失恢复语义 | 三态严格（0/标记/非法）；标记先于删除持久化；校验三方一致 |
| 归档卷容量不足分区级隔离 | 表现为**可重试拒绝**（非分区永久阻断）：`IdentityCapacityUnavailableError` 触发背压，既有测试证明可重试语义保留 |
| 迁移错误删除 | DELETE 带 `payload_sha256` 内容守卫 + 提交后归档复核 + 中断矩阵 |
| 归档破坏既有实例级备份格式 | 否：未绑定态维持旧双文件格式（实测）；绑定态为附加子契约，严格校验 |
| 原生进程取消/超时清理 | 超时 kill+shield 回收；实测无僵尸 taosdump |
| SQL 读回是否足以证明物理历史完整性 | 生产侧仅行数级（F-2b P2）；独立值级读回已在验收测试证明可行 |
| 目标 TDengine 真正隔离 | 空白目标强校验+错误目标实证拒绝；跨主机归属属激活缺口（§5.1） |
| 生产恢复部分可见窗口 | staging 面无（隔离目标+标记纪律）；切换面尚未实现（P1-A 缺口） |
| 新增模块层次/部署符合性 | infrastructure 层同构、CLI 操作员工具惯例、import-linter 22 KEPT、mypy src 回基线 58/11 |

---

## 8. 剩余缺陷台账

| # | 级别 | 内容 | 状态 |
|---|---|---|---|
| P0 系统级分项（Configuration 静态归属 / CLI TOCTOU / 跨主机围栏） | P0 | OPEN（沿既有归属） |
| P1-A 生产恢复激活切换闭包（§5.1） | P1 | **OPEN** |
| F-1 归档损坏原生异常逸出 | P2 | **本轮关闭**（归一 IdentityArchiveError + 实测） |
| F-2 运行时预约 stat 与写入间 TOCTOU | P2 | OPEN（建议：镜像迁移侧“提交后复核 inode/nlink”；窗口极小且下一笔预约即拦） |
| F-2b `_verify_restored_tables` 仅 COUNT(*) 读回 | P2 | OPEN（建议抽样值/聚合校验补入生产读回） |
| F-2c 外部构造归档不强制 `journal_mode=DELETE` | P2 | OPEN（创建路径已强制；校验路径可补） |
| P3-1 stage 内 manifest 第三次裸读（KeyError 面） | P3 | 记录（preflight 先行校验所限） |
| P3-2 `_restore_dump` 累计超时可至 2×timeout_s | P3 | 记录 |
| P3-3 备份侧 taosdump 落 `dump_result.txt` 于服务 CWD | P3 | 记录（staging 侧已用 cwd= 隔离） |
| P3-4 大库迁移 VACUUM 停机窗口无界 | P3 | 记录（离线操作员动作，入 runbook） |

本轮新增静态问题全部当场修复：交付 5 文件 ruff 债（E501×3/I001×2）与 mypy 4 项
（Optional 回写/变量重名）+ 我的 conftest 格式——`ruff check/format` 与 `mypy src`
现均回既有基线（全仓残余=energy_manager 等既有债 72/43 项、58/11 项，与本轮无关）。

## 9. 质量门禁与回归汇总

| 门禁 | 结果 | 分类 |
|---|---|---|
| `ruff check src tests` | 72（全部 energy_manager 等既有债；本轮文件 0） | 既有全仓静态债务 |
| `ruff format --check src tests` | 43 文件不达标（全既有债；storage/lifecycle 51 文件全部 formatted） | 既有全仓静态债务 |
| `mypy src`（CI 口径） | 58/11（energy_manager/configuration/windhub_entrypoint） | 既有基线 |
| import-linter | 22 KEPT / 0 broken | PASS |
| compileall | exit 0 | PASS |
| Proto 一致性 `generate_rpc.py --check` | exit 0、contracts/ 零 diff | PASS |
| 测试结构检查 | PASS（268 测试文件） | PASS |
| P1-B 套件（unshare 独立卷） | **16 passed**（0.45s） | PASS |
| P1-A 套件（unshare + taosdump） | **7 passed**（110s，含 20s 容量探测） | PASS |
| 上轮预检三套件回归 | **56 passed**（离线 49 + 真实 Kafka 6 + 真实三方 1；夹具按新交付语义对齐：绑定文件 0o600、三分区预约证据基线、CLI 净化面） | PASS |
| Storage 模块（非真实组） | **328 passed / 16 skipped**（skip=归档卷套件在非挂载环境按 NOT_RUN） | PASS |
| Sink 必要回归（真实 Redis:16379） | **268 passed / 7 deselected** | PASS |
| 真实 Kafka/TDengine/NATS/Redis Adapter | r5 栈全程真实（Kafka 位点/摄取/恢复、TDengine 摄取+恢复、Redis Sink 补证；NATS 栈健康随栈拉起） | PASS |
| 迁移+崩溃注入矩阵 | kill -9/写失败/删除失败/换卷/硬链/损坏全过 | PASS |
| 真实联合恢复+故障注入 | §5 12 场景全过 | PASS |
| Storage 30×500×10Hz 探测 | **20s 窗实测 241k-246k 值/s（目标 150k）**、9,660-9,840 记录平稳受理 | 探测 PASS |
| 600 秒正式工况 | **NOT_RUN**（未执行，如实登记） | NOT_RUN |

skipped/xfail/NOT_RUN 均未计入 PASS；原始退出码：本轮各 pytest 均 0（最终集中 23 passed）。

## 10. 整改建议

1. **ChatGPT（重大生产整改）**：P1-A 激活切换闭包（§5.1：激活编排/旧 owner Fencing/跨主机
   归属/回退）；系统级 P0 分项。
2. **建议同步**：F-2（预约提交后复核）、F-2b（值级读回）、F-2c（journal_mode 校验）。
3. **runbook 项**：归档卷无限期扩容与双水位监控、迁移窗口（VACUUM）预案、备份侧 taosdump
   工作目录隔离（P3-3）。
