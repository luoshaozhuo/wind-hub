# wind-hub D6-R4 最终独立验收与合并准入

- **任务**：D6-R4 最终独立验收与合并准入（仅 D6-R4；不执行 D6-R5、生产容量长测或部署重构）
- **仓库**：`luoshaozhuo/wind-hub`
- **分支**：`feat/storage-wide-table-completion-20261125`（保持原分支，未创建 PR、未合并 main、未 rebase、未 force push）
- **测试目标 SHA**：`451988b8a1f169ec700b89e457dbf8a4b1d90599`
- **最终 HEAD**：见 §7（本报告与整改提交后的 SHA）
- **报告日期**：2026-12-01
- **裁决词汇**：PASS / FAIL / BLOCKED / NOT_RUN / NOT_EXECUTED；未执行项不判 PASS

## 总裁决

**MERGE_ADMISSION: FAIL（暂不准入，交由 ChatGPT 裁定结构性整改）**

静态六门禁、真实 SQLite 迁移、CLI last_json、真实 loopback gRPC + Bearer 专项通过。
但 `tests/system` 非 E2E 实测存在恢复/重载/运行时场景与现行配置仓库契约不一致的失败，
不能把“已执行”写为“全绿”。本轮保留失败证据，未恢复废弃 mTLS 或 Legacy Push/Apply，
未删测试、弱化断言或新增 skip。小范围修复已提交；结构性测试重表达交由 ChatGPT 决定。
合并冲突的解决建议只供后续使用，不表示已验证合并结果，也不授权本轮合并。

## 1. 静态门禁（§1）

全部在 `wind-hub` conda 环境（`python3 scripts/dev.py env` 校验通过）执行，证据
`docs/audit/d6_r4_final_acceptance_20261201_evidence/static_*.txt`：

| 门禁 | 命令 | 结果 |
|---|---|---|
| Ruff check | `ruff check src tests` | PASS（0 错误；修复 2 处 + E501 若干） |
| Ruff format | `ruff format --check src tests` | PASS（8 个文件格式收敛后） |
| mypy | `mypy src` | PASS（492 文件 0 错误） |
| import-linter | `lint-imports` | PASS（Contracts 22 kept） |
| Protobuf/RPC 一致性 | `python3 scripts/generate_rpc.py --check` | PASS（exit 0，无漂移） |
| pytest 全仓收集 | `python3 -m pytest --collect-only -q` | PASS（4495 items 无收集错误） |

最新静态门禁绑定整改提交，见 `final_sha_checks.txt`；修复含格式/类型/导入与陈旧夹具断言，无契约弱化。

## 2. Configuration Schema v2→v3 迁移（§2，真实 SQLite）

实现审计（`src/configuration_service/infrastructure/adapters/outbound/sqlite/schema.py`）：
`initialize_database` 按 `PRAGMA user_version` 分派 v0→v1→v2→v3；`_migrate_v2` 对四个已注册 Service
Schema 逐一比对“批准的旧定义身份”（`schema_ref`/`schema_json`/`header_definition_json`/`definition_sha256`
四项全等），任何一项篡改即 `RuntimeError("Service schema definition does not match approved legacy")` 且
`rollback()` 整体回滚；升级只**原地更新定义体**、`schema_ref` 外键身份永不改变；升级前
`_backup_before_schema_upgrade` 生成 `configuration.sqlite3.before-service-schema-v3.<uuid>.sqlite3`
（integrity_check + foreign_key_check + chmod 0600 + 文件与目录 fsync），仅在 `user_version==2` 触发一次。

验收测试 11 项全绿（`tests/configuration_service/integration/test_schema_v3_migration_acceptance.py` 8 项
+ `test_service_schema_compat_upgrade.py` 3 项，证据 `schema_v3_migration.txt`）：

| 验收项 | 用例 | 结果 |
|---|---|---|
| 全新库 v0→v1→v2→v3、db_meta/schema_migrations/user_version 三方一致 | `test_fresh_database_walks_v1_v2_v3_with_consistent_meta` | PASS |
| 存量 v2 库（四历史 Service Schema + 已发布版本/revision/YAML/活动选择）逐行不变 | `test_v2_history_survives_migration_unchanged` | PASS |
| 升级前备份完整、可恢复（恢复副本再初始化至 v3 且历史保持） | `test_backup_is_complete_and_restorable` | PASS |
| 旧定义被篡改→拒绝迁移、全部表事务完整回滚 | `test_tampered_legacy_definition_rolls_back_every_table` | PASS |
| 迁移后不可变触发器矩阵恢复（20 表 × UPDATE/DELETE 全在位 + 9 个有行表实测拒绝写） | `test_immutable_trigger_matrix_is_restored_after_migration` | PASS |
| 非 Service Schema 注册行为不变（幂等复用 / 异义 RepositoryConflictError） | `test_non_service_schema_registration_is_unchanged_by_migration` | PASS |
| 重复重启幂等：迁移记录唯一、无多余备份、定义体稳定 | `test_migration_restart_is_idempotent_without_extra_backups` | PASS |
| `security.recovery` 可正式发布并逐字节读回（完整 url/instance_id/证书/timeout 形状） | `test_security_recovery_publishes_and_reads_back` | PASS |
| 旧身份哈希全匹配升级成功 + schema_ref 保留 + 迁移后 register_schema 幂等复用 | `test_service_schema_v2_upgrade_preserves_versions_and_is_idempotent` | PASS |
| 未知旧定义拒绝且无部分变更 | `test_schema_upgrade_rejects_unknown_legacy_without_partial_mutation` | PASS |
| 非法 Schema 定义不可覆盖已注册身份（RepositoryConflictError） | `test_immutable_service_schema_registration_still_rejects_unapproved_changes` | PASS |

迁移前后数据校验：迁移前 dump 全部 `_DATA_TABLES`（db_meta/schema_migrations/config_schemas/
config_documents/config_versions/revisions/revision_members/revision_files/revision_manifests/
config_references/version_events），迁移后逐行比对——除 config_schemas 定义体三列合法更新外零变化，
`config_versions.schema_ref`、YAML 字节、活动选择、引用边全部保持；`PRAGMA integrity_check=ok`、
`foreign_key_check` 空。陈旧断言 `db_schema_version == 2 → 3` 两处（`test_cli_integration.py`、
`test_repository_rpc.py`）随迁移同步。

## 3. CLI last_json（§3）

**缺陷确认（修复前实证）**：旧 `last_json`（`tests/cli/e2e_util.py`）的截断守卫只检查
`line.lstrip().startswith("{")`，两个方向都可把**截断的最终响应误判为先前响应成功**：

1. PTY 提示符同行截断：`'{"ok": true}\nwind-hub> {"ok": false, "broken": '` → 误返回 `{"ok": true}`；
2. 截断外层内含完整嵌套：`'{"ok": 1}\n{"outer": {"inner": 2}, "cut": '` → 误返回内层 `{"inner": 2}`。

**修复**（fail-closed，不弱化任何契约）：选定对象后追加两道守卫——
(a) 对象后紧跟 JSON 延续符（`,`/`:`）即判“该对象是更大未完成信封的片段”，拒绝；
(b) 全输出扫描任何未被完整 JSON 覆盖、呈对象形态（`{"`/`{}`/`{`+EOF）且 `raw_decode` 失败的 `{` 片段
    （含提示符同行、多行、嵌套在外层内的截断尾部），拒绝并给出片段证据。日志大括号噪声
    （`{hit}`、`{100%}`）不匹配对象形态，不受影响。

**验收矩阵 8 项全绿**（`tests/cli/test_last_json_envelope.py`，证据 `last_json_acceptance.txt`）：
多行 JSON、嵌套对象、多个响应（取最后一个）、PTY 提示符同行截断（拒绝）、日志干扰（解析正常）、
截断尾部（拒绝）、截断外层含嵌套（拒绝）、无完整 JSON（拒绝，"no complete"）。
两个假成功探针修复后均正确拒绝。

**回归**：本轮 `tests/cli` 与配置迁移、CLI/RPC 集成合跑，325 passed / 13 skipped，
详见 `final_focused.txt`；13 项为 containerd/iSulad 环境条件跳过，不计对应环境验收 PASS。
前轮记录的真实存储 PTY 2 项没有可核对的原始测试日志，本轮不据此宣称通过（NOT_RUN）；
其文字记录保留在 `last_json_acceptance.txt`，不作为新证据。

## 4. Web↔Commander（真实 loopback gRPC + Bearer）

不恢复废弃 mTLS 兼容路径（`WIND_HUB_COMMANDER_CA_CERT/CLIENT_CERT/KEY` 保持废弃）。
现行契约：`add_insecure_port` + `authorization: Bearer` + `x-request-id` 关联。
验收载体 `tests/system/rpc/`（真实 Commander 栈 + 真实 Modbus 从站 + 真实 loopback gRPC），25 项全绿：

| # | 验收项 | 用例 | 结果 |
|---|---|---|---|
| 1 | 有效身份正常查询和控制 | `TestQueryRoundTrip`（status/verify_device 真实 Modbus 链路）+ `TestCommandRoundTrip`（写入落真实从站寄存器 200 float32 回读一致） | PASS |
| 2 | 缺失凭据拒绝 | `test_missing_token_refuses_construction`（RuntimeError, Bearer）+ 真实栈上同判 | PASS |
| 3 | 无效凭据 UNAUTHENTICATED | `test_invalid_bearer_is_unauthenticated` / `test_stranger_identity_is_unauthenticated`（真实 gRPC 状态码） | PASS |
| 4 | 权限不足 PERMISSION_DENIED | `test_query_only_identity_cannot_push_snapshot`（viewer 身份真实状态码） | PASS |
| 5 | 非 loopback 明文连接拒绝 | `test_commander_client_refuses_remote_plaintext`（ValueError, loopback） | PASS |
| 6 | Request-ID 保持传递 | **新增** `test_request_id_is_propagated_alongside_bearer`（真实 loopback 上服务端同时观察到 `authorization: Bearer` 与 `x-request-id`） | PASS |
| 7 | Legacy Push/Apply 按当前契约拒绝 | `test_legacy_push_apply_are_rejected_by_repository_contract`（FAILED_PRECONDITION）+ 陈旧 revision 乐观锁 | PASS |

`tests/system` 非 E2E 套件执行与陈旧层处置见 §6；Web/Commander 涉及面（tests/system/rpc、
tests/web_server、tests/commander）的回归结论一并在 §6。

## 5. 合并前核查（§5，只读；Claude 不执行合并）

分叉事实：merge-base `6246e96b6590f540e352912a8498a84950445aee`；基线分支领先 805 提交（整改提交额外累加），
main 领先 **22 提交**（`9a17dcc25` third_party/dc-ems 引入、`141ac2b78` ADS 符号导出、
`bda6ba27c`..`72face122` DCEMS 作用域集成含 Sink 修复）。证据 `merge_preflight.txt`。

**双边修改文件 8 个**（与任务点名面完全一致）：

| 文件 | 冲突 | 语义核查 |
|---|---|---|
| `.gitignore` | 文本冲突 | 两侧同一行 `*.tar`，仅 EOF 换行差；取分支侧（带换行） |
| `src/industrial_gateway/application/runtime.py` | 自动合并 | main=控制值 scale+float32 越界防护（UpdateVariables 转发段）；分支=configuration_lock + 重配置回滚（不同区段）；语义相容，合并后两者共存 |
| `src/industrial_gateway/.../grpc/data_server.py` | 自动合并 | main=读陈旧化（read_stale_after_ms→STALE/BAD）；分支=ExecuteSimulation 幂等重放+锁下校验、GetServiceInfo service_id 修正；不同区段，相容 |
| `src/sink_service/application/config.py` | 自动合并 | main=deliveries mapping 新增 `conversion: int01_to_bool` 校验；分支=linger_ms 放宽 0..10；不同函数，相容 |
| `src/sink_service/application/output_pool.py` | 自动合并 | main=每 Sink 自有在途任务集（release 只结算自己的写，兄弟 Delivery 不误伤）；分支=配额获取超时 `TimeoutError`→`BatchOutcome` 早退；相容（超时路径不注册任务，与 per-owner 集无交互） |
| `tests/industrial_gateway/component/test_grpc_gateways.py` | 自动合并 | main=新增 STALE 测试 + 导入；分支=service_id 断言 `"industrial_gateway"`→`"gateway"`（与 GetServiceInfo 生产修正配套）；相容 |
| `tests/src/unit/test_physical_models/conftest.py` | 文本冲突 | 两侧同构 sim-a 迁移，唯一分叉=`service_data-generator-sim_v1.3.1`（main）vs `v1.3.2`（分支） |
| `tests/src/unit/test_physical_models/test_point_table_contract.py` | 文本冲突 | 同上，SERVICE_PATH 版本 token 分叉 |

**物理模型夹具版本线裁定依据**：`v1.3.2` 是 `v1.3.1` 的严格后继（仅 file_version 与 permissions
增 `generation_manage`）；分支的 `deployment_sim-a_v2.0.1.yaml` 精确选择 1.3.2 线（1.3.2/1.10.1），
main 的 `deployment_sim-a_v2.0.0.yaml` 精确选择 1.3.1 线；两套文件名不同、合并后**共存且各自自洽**
（Deployment 契约“历史版本不可变、精确选择”）。分支侧另有 3 处消费方（
`tests/src/performance/test_physical_engine_rate.py`、`tests/system/e2e/full_chain/conftest.py`）
已引用 1.3.2。

**冲突解决配方（交 ChatGPT 执行）**：
1. `.gitignore`：取分支侧（`*.tar` + EOF 换行）。
2. `test_physical_models/{conftest.py,test_point_table_contract.py}`：取分支侧（v1.3.2 token）。
   保留双方 service/deployment 版本文件，不删除任何历史版本文件。
3. 自动合并的 5 文件：接受自动合并结果；合并后按 §6 回归范围实测验证（尤其 output_pool 的
   per-owner 结算 × 超时早退交互、Gateway scale × 回滚交互）。
4. `third_party/dc-ems/`：main 独有、分支零接触（实测 HEAD 不含、main 含），合并为纯新增，
   **不得修改**；ADS 符号导出（`141ac2b78`）同理保留。
5. 删除/修改冲突：0（分支删除的文件与 main 修改集无交集，已核对）。

## 6. 非 E2E 系统回归、遗留问题与移交

### 实际执行及限制

- `final_focused.txt`：配置迁移、配置 CLI/RPC、CLI 全量，325 passed / 13 skipped。
- `web_commander_final.txt`：`tests/system/rpc tests/web_server tests/commander` 已完成前 579 项原始结果（578 passed / 1 skipped），随后在模拟性能文件第二例停止；首例模拟 SQLite 性能已完成，但不作生产资格证据。剩余 3 项性能 NOT_RUN，不继续负载测试。
  其余 91 个功能 nodeid 从原收集列表续跑，**91 passed / 4 warnings**（`web_commander_remaining.txt`、`web_commander_remaining_nodes.txt`）。
  合计已完成 **669 passed / 1 skipped / 3 performance NOT_RUN**；其中首个模拟性能算入原始通过数，功能通过数为 668。现场 PLC 用例因无授权窗口跳过，不计现场资格通过。
  初次启用 pytest-timeout 的运行在 313 passed 后遇到仓库已有无参数 `@pytest.mark.timeout`
  与插件同名标记冲突，exit 3（`web_commander_regression.txt`），不计完整通过；
  后续以 `-p no:timeout` 执行，未删除测试或改 marker。
- `command_bearer_regression.txt`：真实 SQLite journal→生产 Web Commander 客户端→真实 Commander→
  真实 Modbus，6 passed。整改前 1 failed / 5 error 均为旧 mTLS fixture 未设置 Bearer。
- `system_non_e2e.txt`：执行 60 项非 E2E（排除 `tests/system/e2e`、根目录四个 `*_e2e.py`
  以及单独执行的 network）；原始结果 **34 passed / 13 failed / 13 errors**，不能判 PASS。
  其中命令幂等的 1 failed / 5 errors 已在后续最终 SHA 专项修复并验证；没有据此推算整套通过。
- `system_file_results.txt` 与 `system_*.txt`：为避免某个恢复用例阻塞后续文件，按文件隔离执行，
  每例 30 秒、每文件 100 秒外部上限；超时终止不算 PASS，该文件未跑到的测试记 NOT_RUN。
  network 原始 skip/deselect 与命名空间子进程输出均保留，不将 exit 0 等同完整资格通过。
- 不执行 D6-R5、生产容量长测、`tests/system/e2e`、根目录 Web E2E 或部署重构；Commander 自身系统回归中的真实 Modbus/JetStream 用例已执行。原轮遗留数小时的 pytest 已终止，
  没有可用结果，不计通过。

逐文件结果详见 `system_file_summary.md`，这是执行记录，不是全绿声明。

### 已确认遗留

1. **结构性陈旧契约（RELATED）**：`recovery/test_endpoint_change.py:68` 从设备
   `overrides.task.desired_state` 读取状态，实际现行版本化设备文档无该结构，真实失败为
   `KeyError: 'task'`（`endpoint_failure_diagnosis.txt`）。任务期望态应由 collector_tasks
   Instance 表达；继续沿用设备 overrides 或 Legacy Push/Apply 不成立。
   `reconnect_reload_race`、`reload_failure`、`resource_stability` 等涉及同类旧文档/写路径；
   必须使用正式配置仓库发布/激活与控制 RPC 重表达测试。不能以恢复退役接口解决。
2. **其他系统失败待逐项诊断（UNKNOWN）**：初轮 startup 5 项和 reload 3 项均为 authenticated Commander gRPC ready 超时；已定位并修复共享夹具的旧 mTLS 探针与子进程缺少 Bearer 身份。最终重跑 **7 passed / 1 failed**（`startup_reload_bearer_final.txt`）：剩余 overview 的 `runtime_running=False`，不能将整体启动验收判通过。以逐文件日志的实际 traceback 为准，
   尤其 protocol disconnect（恢复后 quality 实测 bad 而预期 good）、restart（引用不存在的旧模板文件）、runtime/reload 场景；不能直接认定全是同一夹具问题，
   也不能宣称与当前变更无关。runtime 的手动停止重启场景单文件通过、合跑失败，需诊断隔离或时序。超时与 teardown 问题保留原始线程栈。
3. **资源清理观察**：命令幂等测试虽通过，日志仍出现 `commander:audit` pending task 销毁提示；
   未据 exit 0 声称资源清理已经合格。需诊断 AuditDelivery 的测试生命周期。后续 91 项功能回归另有 4 个 NATS coroutine 在 event loop closed 时的 unraisable warning，也列入资源清理残留。初轮系统 pytest 生成最终摘要后仍未退出，残留 8 个 multiprocessing spawn 子进程；本轮仅清理该运行的进程树，见 `system_cleanup.txt`。
4. **合并未验证**：main 的 DCEMS、ADS 与 Sink 自有任务结算必须保留；本轮仅 merge-tree
   与双边 diff 审核，没有运行合并后的代码，自动合并不代表业务无冲突。

### 合并后的必要回归范围

先解决以上结构性残留或由 ChatGPT 明确裁决后，再由 ChatGPT 执行合并：

- 六项静态门禁、完整 SQLite v3 迁移与 CLI last_json 专项。
- `tests/system` 非 E2E 全部有效测试；Web、Commander 与命令幂等真实回归。
- Gateway runtime 控制 scale/float32 越界、热重配置锁及回滚；gRPC 陈旧数据质量、simulation
  幂等重放与 service_id；`tests/industrial_gateway/component/test_grpc_gateways.py`。
- Sink config 的 int01_to_bool 与 linger_ms；output_pool 的 per-owner 在途结算、兄弟 Delivery
  隔离、配额超时早退、stop-settlement 状态机；DCEMS main 新增相关回归。
- 物理模型单元/点表契约、版本化 Service/Deployment/CLI 夹具精确选择；历史版本全部保留。
- main 的 DCEMS 作用域准入测试、ADS 符号导出相关测试；不得删除第三方或独立工具工作。

## 7. 交付与版本

- 原始目标 SHA：`451988b8a1f169ec700b89e457dbf8a4b1d90599`。
- 第一轮整改提交：`f5f6af3bcb234290550d59229510dda60dca11e1`，迁移验收、last_json 截断拒绝、
  版本化快照/任务身份夹具、RPC Bearer 验收及格式修正。
- 第二轮代码/测试 HEAD：`782abba00996a75af177445f0c8920e3e946e09f`，补齐全表备份恢复
  比对及真实命令幂等 Bearer 夹具。该轮静态/专项绑定该 SHA；最终就绪夹具整改后再次执行静态与迁移/JSON 专项。
- 最终代码/测试 HEAD：`34be31b3dc5bc0fb0913f123bd8f2a49d98d0627`，就绪探针和子进程改用 Bearer；同步调整唯一 E2E 调用者的签名但未执行 E2E。静态六门禁与 19 项迁移/JSON 专项在该 SHA 通过（`final_sha_checks.txt`），启动/重载重跑 7 passed / 1 failed。
- 中间回归绑定 `f5f6af3bc`；之后仅强化备份验收与修改命令及就绪探针夹具，Web/Commander 生产代码没有变化。
- 文档交付 HEAD：包含本报告与证据的最终提交，可由
  `git log -1 --format=%H -- docs/audit/d6_r4_final_acceptance_20261201.md` 唯一查询；
  最终回复给出实际提交值。报告不能包含自身提交哈希（会改变哈希），因此与被测代码 HEAD 分列。
- 保持原分支，普通 push；未创建 PR、未合并 main、未 rebase、未 force push。

