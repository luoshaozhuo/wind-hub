# wind-hub 阶段 B Storage 最终代码独立复测

- 执行：Claude（独立复测：静态检查/测试/Fixture/真实 Adapter/故障注入/小范围修复）
- 日期：2026-12-09
- 分支：`feat/frozen-design-implementation-20261207`
- 起始 HEAD：`556fdac6efabed7111fd3182952287db17adc270`
- ChatGPT 交付 HEAD：`a38cc35f6b6f96ded5012d59843bd0e5949f34a5`（10 提交，6 文件 +338 行）
- 复测后工作树：含本轮 1 处生产小修复、静态收敛与 24 项新测试（3 文件）

```ini
FROZEN_DESIGN_UNCHANGED = YES

RECOVERY_ADMISSION = PASS
PHYSICAL_HISTORY_COMPARISON = PASS
KAFKA_GROUP_EMPTY_CHECK = PASS
KAFKA_OFFSET_FENCING = PASS
SEMANTIC_ARCHIVE_RECOVERY = PASS
IDENTITY_ARCHIVE_SAFETY = PASS

REAL_TDENGINE_RESTORE = PASS
REAL_KAFKA_RECOVERY = PASS
RESTORE_FAILURE_ISOLATION = PASS

CROSS_HOST_OWNER_FENCING = FAIL
PRODUCTION_RECOVERY_ACTIVATION = NOT_RUN
PRODUCTION_ROLLBACK = NOT_RUN

SINK_ACCEPTANCE = YES
STORAGE_ACCEPTANCE = NO

P0_OPEN = 1
P1_OPEN = 1
P2_OPEN = 1
P3_OPEN = 4

READY_FOR_B8 = NO
PRODUCTION_READY = NO
```

**裁决要点**：
1. **激活前核验（RECOVERY_ADMISSION/PHYSICAL_HISTORY_COMPARISON）以真实证据 PASS**：
   值级逐行比对（时间/NULL/质量位图/数值/TAG/Schema）12 场景全过，同数异值必拒
   （不以 COUNT 替代）、预算耗尽拒而不截断、比较期间源端写入可识别、连接全闭合、
   双侧空组检查与边界冻结无任何 Commit/Seek 副作用；真实 STAGED 集上
   `HISTORY_VERIFIED_OWNER_FENCE_REQUIRED` 证据链完整。
2. **P1-A 仍 OPEN 于生产激活闭包（§8 单独裁决）**：交付刻意止步于
   “OWNER_FENCE_REQUIRED”，受控激活/旧 Owner Fencing/跨主机唯一归属/失败原子性切换/
   回退均无实现；`require_empty_kafka_group` 的真实反例实证**空 Group 不是 TDengine
   写入围栏**。READY_FOR_B8=NO。
3. 本轮修复 1 处生产死路径（admission CLI 凭据换行守卫被写成无效字面量
   `"\${k}"`，换行凭据实际可入）+ 清零交付新增静态债（ruff 5 项、mypy 11 项）。

---

## 1. 基线、提交与 Docker 协议记录

### 1.1 交付提交清单（`556fdac6e..a38cc35f6`）

| 提交 | 文件 | 内容 |
|---|---|---|
| `37b741d50` | `identity_archive.py` +3 | 归档强制 `journal_mode=DELETE` |
| `b97179a88` | `metadata_store.py` +22 | 预约**提交后**归档 inode 复核再放行 ACK（上轮 F-2） |
| `2dc14832f` | `instance_recovery_admission.py` +276 | **新增**：激活前源/目标全量历史比对 + 空组检查 |
| `6c8d5ece5` | `instance_recovery_stage.py` | stage 标记与凭据按真实换行字节匹配 |
| `2987a1971`/`d712fd75d` | `instance_recovery_stage.py` | staging 前后双侧空 Group 检查 |
| `4ea19c1ef` | `instance_recovery_stage.py` +35 | `semantic-bindings` 全量复制入恢复根 + SHA-256 + 跨 Farm 冲突拒绝（§7） |
| `a26ddc96b` | `instance_recovery_stage.py` | 恢复行读回旁证 TAG 归属 |
| `9bd1c761c` | `instance_ledger_backup.py` +2 | 备份归档同样强制 DELETE 日志（自包含） |
| `a38cc35f6` | `tdengine_backup.py` +1 | 备份侧 taosdump `cwd=artifact`（上轮 P3-3） |

本轮实际修改（小修复+静态收敛+测试）：

| 提交 | 文件 |
|---|---|
| （本报告随附） | `instance_recovery_admission.py`（凭据守卫修复+I001+类型）、`instance_recovery_stage.py`（I001/B007/E501+变量遮蔽）、`metadata_store.py`（格式）、`test_instance_recovery_admission.py`（新 19 项）、`test_instance_recovery_stage_real.py`（+3）、`test_identity_archive_migration.py`（+2） |

### 1.2 冻结设计校验

```text
git diff --stat 556fdac6e..a38cc35f6 -- docs/design/  → 0
git status --short docs/design/                        → 0
```

**FROZEN_DESIGN_UNCHANGED = YES**。未改冻结 Proto、SQLite 主 Schema（user_version=3 七表）、
Configuration DTO 与对外配置契约；未设计任何独立跨主机所有权机制（§8 只做缺口分析）。

### 1.3 Docker 前后清理（强制门禁）

- 测试前：`docker ps -a` **0 条**（存档 `~/wind-hub-testdata/containers_before_admission.txt`）；
  镜像仅 wind-hub 测试四件套；无残留网络 → 专用测试环境成立；`container prune` 0 回收。
- 测试目录：`~/wind-hub-testdata/stage_b_admission_20261209/`；持久卷源（ext4）沿用
  `~/wind-hub-testdata/stage_b_final_20261209/vol-*`（userns bind-mount 方案，见前轮）。
- 测试后（先收证据）：`docker rm -f stage-b-adm-redis`、`docker container prune -f`
  **exit 0**、容器清单 **0**、无残留网络；r5 栈与 `stage-b-adm-*`/`stage-b-target-*` 容器
  均由夹具自清理；默认保留镜像与非本轮 Volume。

### 1.4 真实工具链

真实 Kafka 3.9.1（KRaft r5 栈）、生产 TDengine 3.3.6.13（r5）、独立空白 TDengine 3.3.6.13
目标容器、**比对用真实 TDengine 双实例**（冻结源/隔离目标各一容器）、真实 taosdump 3.3.6.13
（宿主提取工具链）、真实 SQLite（含归档卷）。

---

## 2. 逐文件审查

### 2.1 `instance_recovery_admission.py`（新增 276 行）

| 检查项 | 裁决 | 说明 |
|---|---|---|
| 模块职责/分层 | PASS | 基础设施层操作员离线核验；与 stage/ledger 同类；import-linter 22 KEPT |
| 值级比对（§5.6/5.9） | PASS | `zip_longest` 全行列元组比较（ts/NULL/质量位图/数值），无 COUNT 捷径、无抽样 |
| Schema/TAG 一致性（§5.2/5.4） | PASS | `DESCRIBE`/`SHOW TAGS` 双侧元组全等（六列 TAGS 实证） |
| 缺行/增行/覆盖（§5.8） | PASS | 任一侧提前耗尽（None 哨兵）即拒 |
| 比较预算（§5.10） | PASS | `rows_seen > max_rows` **拒绝**且不返回部分计数（实测断言 result 为 None） |
| 源≠目标（§5.1） | PASS | 同 host:port 拒绝 |
| 表标识/SQL 注入（§5.11） | PASS | `database.` 前缀 + `.[A-Za-z0-9]` 白名单；非法标识/不存在表/空表集 fail-closed |
| 连接资源（§5.11） | PASS | 双端 `finally: close()`；失败路径实测两端均闭 |
| 源端比较期间写入（§5.12） | PASS（P2-1） | 行集漂移 → 拒绝（fail-closed）；但错误文案统一为 “history differs”，不区分“源端在写→无法证明一致”（P2-1 归因建议） |
| 空组检查（§6.1-6.7） | PASS | 真实 `describe_consumer_groups`→`to_object()["groups"]` 结构实证；`error_code/group_id/group_state/members` 四元校验；未知组按“ambiguous”拒 |
| 非围栏自我声明 | PASS | 文档与结果均明示非物理围栏；§6.8 反例测试实证 |
| CLI | PASS（本轮修复） | `--secret-env` 凭据换行拒绝原为死路径（字面量 `"\${k}"` 被写坏），已修复并回归 |
| 变量/类型质量 | PASS（本轮修复） | 交付存在 11 项 mypy 债（Optional 回写、Path/流遮蔽、Any 迭代），已收敛 |

### 2.2 `instance_recovery_stage.py`（+35）

| 检查项 | 裁决 | 说明 |
|---|---|---|
| 空组双侧检查 | PASS | staging 前与 STAGED 发布前各一道；上轮 P1-A 九项回归全绿（兼容性实证） |
| semantic-bindings 复制（§7） | PASS | 0o600 O_EXCL+fsync+逐文件 SHA-256 对 manifest `archive_sha256`；跨 Farm 同名异值拒绝（本轮伪造工件实测）；缺失/篡改在预检层拒绝（回归绿） |
| 恢复行 TAG 旁证 | PASS | `_verify_restored_tables` 读回附带 TAG 归属校验 |
| 标记/凭据换行 | PASS | `b"STAGED_NOT_ACTIVATED\n"` 字节级；凭据换行拒绝 |
| 发布纪律 | PASS | 任何失败仅 `FAILED`；`STAGED_NOT_ACTIVATED` 仍是唯一成功态（禁激活） |
| taosdump 工作目录（§7） | PASS | stage 侧 `cwd=stage_root`、备份侧 `cwd=artifact`（本轮回归无污染） |
| 静态债 | PASS（本轮修复） | I001/B007/E501 + 变量遮蔽致 10 项 mypy，已收敛 |

### 2.3 `identity_archive.py` / `instance_ledger_backup.py` / `metadata_store.py` / `tdengine_backup.py`

| 检查项 | 裁决 | 说明 |
|---|---|---|
| 归档 `journal_mode=DELETE`（§7） | PASS | `open_archive` 与 `_check_archive` 双强制；WAL 归档实测拒绝（本轮新测） |
| 提交后 inode 复核（§7） | PASS | 预约 COMMIT 后再 `stat` 复核 `st_dev/st_ino/nlink`，变更即拒**且发生在 ACK 前**（本轮新测：COMMIT 瞬间换 inode → “changed during reservation”）；ROLLBACK 前先判 `in_transaction` 防二次掩盖 |
| 幂等性 | PASS | 提交后拒绝对调用方是异常，但身份行已持久、重试同内容幂等（既有测试覆盖） |
| taosdump cwd 隔离 | PASS | 备份工件自含 `dump_result.txt`（入文件闭包与哈希索引） |

---

## 3. 激活前历史数据核验（任务 §5，真实 TDengine 3.3.6.13）

测试：`tests/storage_service/lifecycle/test_instance_recovery_admission.py`（19 nodeid）。

| # | 验证点 | 裁决 | nodeid |
|---|---|---|---|
| 1 | 源≠目标 | PASS | `test_source_and_target_endpoint_must_differ` |
| 2 | 完整历史 Schema 一致 | PASS | `test_schema_mismatch_is_rejected`（目标多一列拒） |
| 3-4 | Supertable/Subtable、TAG/Device/PointTable/Farm 归属 | PASS | `test_tag_mismatch_is_rejected`（TAG 值漂移拒） |
| 5 | 时间戳及顺序一致 | PASS | 有序逐行比较（`ORDER BY ts ASC`）；时间保真由值级相等覆盖 |
| 6 | 全部物理列数值一致 | PASS | `test_same_row_count_with_different_value_is_rejected`（**同数异值拒**） |
| 7 | NULL/Quality Bitmap/等级 | PASS | `test_null_and_quality_bitmap_differences_are_rejected`；真实位图读回保真沿 P1-A 套件（解码 (GOOD,BAD,NOT_COLLECTED)） |
| 8 | 缺行/增行/错误覆盖 | PASS | `test_missing_and_extra_rows_are_rejected` |
| 9 | 不以 COUNT 替代 | PASS | 比对路径无计数捷径；同数异值实证 |
| 10 | 预算耗尽拒绝不截断 | PASS | `test_row_budget_exhaustion_rejects_instead_of_truncating`（result 恒 None） |
| 11 | SQL 异常/连接/超时/取消资源闭合 | PASS | `test_invalid_table_identifiers_and_sql_errors_fail_closed`、`test_comparison_closes_both_connections_on_any_path`（两端 close 实证） |
| 12 | 源端比较期间写入 | PASS（P2-1） | `test_source_write_during_comparison_is_detected`（注入真实写→拒）；归因文案笼统 |
| — | taosws 真实返回类型 | PASS | `test_identical_history_verifies_with_real_taosws_types`：ts=str（本地时区渲染）、DOUBLE=float、VARBINARY=bytes、NULL=None；游标可迭代、`SHOW TAGS` 六列可用 |

## 4. Kafka Owner 与恢复边界（任务 §6，真实 Kafka 3.9.1）

| # | 验证点 | 裁决 | nodeid |
|---|---|---|---|
| 1 | 空成员组返回结构/状态 | PASS | `test_empty_group_shape_and_retained_offsets_pass`（`error_code=0/group_id/Empty/members=[]` 实证，保留位点组可过） |
| 2 | 活动 Consumer 拒绝 | PASS | `test_active_consumer_is_rejected` |
| 3 | Rebalance 拒绝 | PASS | `test_rebalance_states_are_rejected_not_misjudged_safe`（双成员窗口零次通过、状态集不含 Empty） |
| 4 | 位点前后变化拒绝 | PASS | 边界双检（stage/admission 均双 `current_positions`）；集成测试真实推进位点后拒 |
| 5 | 两检之间加入不误判 | PASS | `test_rejoined_old_owner_is_caught_by_the_second_check` |
| 6 | 管理 API 异常 fail-closed | PASS | 未知组返回 error_code≠0 → “ambiguous” 拒 |
| 7 | 撤销后重入竞态 | PASS | 同 #5 |
| 8 | 旧 Owner 仍可写 TDengine 反例 | PASS（证据即边界） | `test_empty_group_is_not_a_tdengine_writer_fence`：空组判定后源端 TDengine 写入**成功**——证明空组≠物理围栏 |
| 9 | 无 Commit/Seek/新消费 | PASS | `test_check_has_no_commit_seek_or_membership_side_effects`（前后 committed 相等、成员为空） |
| 10 | 失败后 Group Offset 不变 | PASS | `test_activation_admission_rejects_marker_drift_and_active_group` 末段：全流程后位点断言 |

**五项区分（任务 §6 明示）**：Kafka Group 状态验证=PASS；Assignment Epoch/Fencing=不适用
（恢复边界不入消费组）；旧进程安全退出/旧 TDengine 写入终结/跨主机物理所有权撤销=**不由本
模块证明**（见 §7 审查与 §8 裁决）。

## 5. 隔离恢复与身份归档回归（任务 §7）

lifecycle 全目录（真实 Kafka+TDengine+taosdump+归档卷）**129 passed**（272s，0 failed）：

| 回归面 | 结果 |
|---|---|
| 真实三方恢复（P1-A 主链路） | PASS（上轮 9 项含新增 3 项全绿） |
| 双 Farm/历史 PointTable | PASS（双 Farm 恢复集含语义钉） |
| semantic-bindings 复制+SHA-256 | PASS（主链路覆盖复制；`test_stage_rejects_cross_farm_semantic_binding_conflict` 伪造同名异值实测拒绝） |
| 绑定缺失/篡改/跨 Farm | PASS（预检级回归绿 + 上述 stage 级冲突） |
| SQLite 主账本+归档一致 | PASS（P1-B 16 项 + 恢复回路） |
| 归档 journal_mode=DELETE | PASS（`test_archive_journal_mode_contract_is_enforced`，WAL 实测拒） |
| 归档 inode 提交前后变更 | PASS（`test_post_commit_archive_identity_change_is_rejected`：提交瞬间换 inode → 拒） |
| 归档缺失/换卷/硬链/损坏 | PASS（既有矩阵回归绿） |
| taosdump 工作目录隔离 | PASS（本轮回归无宿主污染；备份侧 cwd=artifact） |
| 恢复中断保持 FAILED | PASS（三路中断回归绿） |
| 仅 STAGED、不激活 | PASS（所有成功路径断言 `STAGED_NOT_ACTIVATED`/`OWNER_FENCE_REQUIRED`） |
| 空组检查对既有正常恢复的影响 | **无回归**（129 全绿兼容性实证；接口结构经真实探测确认） |

## 6. 集中静态检查与测试（任务 §9）

| 门禁 | 原始结果 | 分类 |
|---|---|---|
| `ruff check src tests` | 67 errors（全部 `src/energy_manager/*` 等） | 既有全仓债务；本轮文件 0 |
| `ruff format --check src tests` | 37 files would be reformatted（无 storage/lifecycle） | 既有全仓债务 |
| `mypy src`（CI 口径） | 58 errors / 11 files（energy_manager/configuration_service/windhub_entrypoint） | 既有基线 |
| `lint-imports` | **22 kept / 0 broken** | PASS |
| `compileall` | exit 0 | PASS |
| Proto 生成一致性 | `generate_rpc.py --check` exit 0、contracts/ 零 diff | PASS |
| 测试结构检查 | PASS（269 测试文件） | PASS |
| TC→nodeid 台账验证 | 本轮 24 新 nodeid 全部可收集、与 §3/§4/§7 表一一对应；129 全量执行 0 failed | PASS |
| Storage 模块（非真实组） | 328 passed / 16 skipped（skip=归档卷套件非挂载环境 NOT_RUN） | PASS |
| Sink 必要回归（真实 Redis:16379） | 268 passed / 7 deselected | PASS |
| 真实 Kafka/TDengine/NATS/Redis | r5 栈全程真实；NATS 随栈拉起；TDengine 双实例比对 | PASS |
| 真实联合恢复+故障注入 | §5 回归表 | PASS |
| 激活前数据一致性测试 | §3 全表 | PASS |
| 600 秒正式容量工况 | **NOT_RUN**（本轮不重复容量探索；沿上轮 20s 探测 244k 值/s 记录） | NOT_RUN |

## 7. 生产恢复激活闭包（任务 §8 单独裁决）

| 必须能力 | 裁决 | 生产代码真实实现/调用路径 |
|---|---|---|
| 旧 Owner Fencing | **不具备** | 仅有 Kafka 空组检查（`require_empty_kafka_group`）；**反例实证**：空组通过后旧进程仍可写 TDengine 并提交（§4#8）；TDengine 写路径无 epoch/租约校验 |
| 跨主机唯一归属 | **不具备** | 无归属宣告/仲裁/租约；`reconciliation.owner_instance_id` 仅为配置标识；本地 flock/文件锁单机有效但非跨主机物理围栏 |
| 激活前完整性 | **具备（本轮新增）** | `verify_activation_admission`：SQLite+归档+TDengine 全史+Kafka 边界+语义绑定/配置闭包值级核验，输出 `HISTORY_VERIFIED_OWNER_FENCE_REQUIRED` |
| 受控激活 | **不具备** | 无 STAGED→ACTIVE 编排与开闸入口（模块明示 “never grants ownership or activates a host”） |
| 失败原子性 | **阶段内具备 / 切换面 NOT_RUN** | staging/admission 标记纪律与失败隔离已实证；激活阶段不存在故切换原子性无法执行 |
| 回退 | **不具备** | 无回退状态机/切换面 |
| 配置协调 | **部分** | 操作员工具不绕过 Configuration CLI；但激活无部署契约（systemd/OCI/部署设计）挂钩 |

### 7.1 冻结设计缺口与建议（按任务 §8 五点）

1. **缺失的设计约束**：跨主机物理所有权契约（谁在何时被授权为唯一 Owner、宣告与撤销协议、
   旧 Owner 死亡/隔离的可信证明）；恢复切换面的“禁止半套历史可见”语义（当前只在 staging
   面成立）；激活/回退状态机（STAGED→ACTIVE/ABORT）及其失败语义。
2. **生产代码缺口**：无激活编排模块与入口；无 owner lease/epoch；TDengine 写路径无
   fencing token；无回退切换；无部署集成点。
3. **现成机制评估**：Kafka 空组仅是消费成员状态证据（本轮反例）；Kafka generation/epoch
   仅约束消费者协议内成员；`owner_instance_id` 是配置名；SQLite/文件锁单机——**均不满足
   跨主机强制 Fencing**，不得以本地锁、空组、环境变量或人工声明替代（任务明示）。
4. **最小必要设计补充建议**：(a) 部署权威的 Owner 租约/epoch（经 Configuration/部署契约，
   带过期与撤销）；(b) 激活编排器：复用 `verify_activation_admission` 证据 → 宣告 →
   旧租约撤销 → 开闸 → 观察 → 失败回退；(c) 旧 Owner 进程/主机死亡证明链（心跳/租约过期
   +隔离确认）；(d) TDengine 写路径 owner epoch 校验或以网络隔离强制单写者。
5. **是否需要用户批准设计变更**：**是**。跨主机所有权与激活协议超出冻结设计（Common/
   Storage/部署设计均无此契约），须正式设计变更授权后由 ChatGPT 实现；本报告不擅自设计。

## 8. 缺陷台账

| # | 级别 | 内容 | 状态 |
|---|---|---|---|
| P0 系统级分项（Configuration 静态归属 / CLI TOCTOU / 跨主机部署归属） | P0 | OPEN（沿既有归属，非 Storage 局部） |
| P1-A 生产恢复激活闭包（§7：Fencing/归属/受控激活/原子切换/回退） | P1 | **OPEN** |
| F-1 admission CLI 凭据守卫死路径（`"\${k}"` 坏字面量，换行凭据可入） | P2 | **本轮关闭**（修复+`test_cli_rejects_newline_credentials`） |
| F-2 交付静态债（ruff 5 / mypy 11：变量遮蔽、Any 迭代、B007/E501） | — | **本轮关闭**（收敛回基线） |
| P2-1 源端比较期间写入的归因文案笼统（fail-closed 正确，未区分“无法证明一致”） | P2 | OPEN（建议：漂移时输出专用错误码/文案，或预检源端只读性） |
| P3-1 admission/stage 对 manifest 第三次裸读（KeyError 面；端到端复检保完整性） | P3 | 记录 |
| P3-2 `_restore_dump` 累计超时可至 2×timeout_s | P3 | 记录 |
| P3-3 大库迁移 VACUUM 停机窗口无界 | P3 | 记录（runbook 项） |
| P3-4 硬预算不随卷容量变化重估（N-6 遗留） | P3 | 记录 |

## 9. 新增测试 nodeid 台账（24 项）

`test_instance_recovery_admission.py`（19）：
```text
test_identical_history_verifies_with_real_taosws_types
test_source_and_target_endpoint_must_differ
test_schema_mismatch_is_rejected
test_tag_mismatch_is_rejected
test_same_row_count_with_different_value_is_rejected
test_missing_and_extra_rows_are_rejected
test_null_and_quality_bitmap_differences_are_rejected
test_row_budget_exhaustion_rejects_instead_of_truncating
test_invalid_table_identifiers_and_sql_errors_fail_closed
test_source_write_during_comparison_is_detected
test_comparison_closes_both_connections_on_any_path
test_empty_group_shape_and_retained_offsets_pass
test_active_consumer_is_rejected
test_unknown_group_is_rejected_as_ambiguous
test_rebalance_states_are_rejected_not_misjudged_safe
test_check_has_no_commit_seek_or_membership_side_effects
test_rejoined_old_owner_is_caught_by_the_second_check
test_empty_group_is_not_a_tdengine_writer_fence
test_cli_rejects_newline_credentials
```
`test_instance_recovery_stage_real.py`（+3）：
```text
test_activation_admission_over_real_staged_history
test_activation_admission_rejects_marker_drift_and_active_group
test_stage_rejects_cross_farm_semantic_binding_conflict
```
`test_identity_archive_migration.py`（+2）：
```text
test_archive_journal_mode_contract_is_enforced
test_post_commit_archive_identity_change_is_rejected
```

## 10. 进入 B8 的裁决

**READY_FOR_B8 = NO**。唯一阻断为 P1-A 生产激活闭包（§7）：激活前核验已以真实证据闭合，
但受控激活、跨主机唯一归属、旧 Owner Fencing、失败原子性切换与回退均缺设计契约与实现，
按任务纪律不得以空组/本地锁/人工声明替代，也不得提前宣布生产 READY。P1-B/恢复 staging/
归档安全全部维持 PASS 且本轮零回归；激活闭包按 §7.1 建议经设计变更授权后由 ChatGPT 实现，
届时可集中复检快速放行。
