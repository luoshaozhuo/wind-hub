# tests/storage_service 测试符合性审查记录

- 仓库：/home/luosh/wind-hub，分支 feat/frozen-design-implementation-20261207
- 审查对象：tests/storage_service/（38 个测试文件，369 个 nodeid；子目录 ingestion/lifecycle/quality/queries/replay/schema）
- 设计判据：docs/design/Storage_Service_软件设计_v2_18.md §10（STO-TC-001-01～011-01、§10.6 F01-F22 / TD01-TD12 / P1-P3）
- Scope 重判规则：unit=纯函数/类/状态机；module=完整业务模块（上下游可用契约替身）；cross_module=≥2 真实业务模块协作；e2e=完整真实链路。单业务模块+第三方（Kafka/TDengine/Redis/NATS）= 模块 Adapter 验证（module）；真实 Kafka Broker 消费、TDengine 落盘/独立 SQL 读回、Offset/commit 语义是 Storage 自身必测真实证据，不得 mock 自证。
- Marker 机制：tests/conftest.py 对 tests/storage_service 自动补 scope=module、objective=functional（目录无 performance/reliability 子目录）；下列「当前 marker」含隐式推断。369 个 nodeid 中 192 个无任何显式 scope/objective marker（靠推断），177 个显式声明 module（其中 12 个另声明 reliability、53 个 performance）。
- 执行证据（本审查实测，2026-12-09）：
  - 离线子集 `-m "not docker"`：263 passed / 80 skipped / 26 deselected，1.48s（80 skip 全部为 test_tdengine_wide_probe 的环境门禁 skip）。
  - 真实 TDengine（docker R5Stack）：test_backend_multitable_real + test_missing_wide_table_real 共 24 passed，88.7s。
  - test_kafka_real / test_storage_capacity_publisher 本次未执行（重容器操作，见各自记录）。
  - 设计文档 §10.2 各表「证据与结果」当前均为 **NOT_RUN**。

字段缩写：处置=保留/迁移/修复/补充/删除；证据=IMPLEMENTED/PARTIAL/MISSING（PARTIAL=仅部分判据、mock 层替代真实层、或环境门禁未跑）。

---

## 总体计数

| 子目录 | 文件数 | nodeids | 显式 marker 分布 |
|---|---:|---:|---|
| ingestion | 17 | 188 | 多数隐式 module/functional；real_service 106、docker 26、reliability 12、performance 53（含 probe 52） |
| lifecycle | 2 | 14 | 隐式 module/functional |
| quality | 2 | 16 | 隐式 module/functional |
| queries | 11 | 88 | 隐式（test_reconcile_unit 显式 module） |
| replay | 4 | 35 | module 显式（kafka_retry/partition_offsets） |
| schema | 3 | 17 | 隐式 module/functional |
| 合计 | 38(+config_factory) | 369 | |

---

## 逐文件审查表

### ingestion/

#### 1. test_tdengine_wide_probe.py — 80 nodeids
- 被测模块：无生产模块（原生 taosws/STMT2 能力探针，文件头声明 "No production adapter is exercised"）
- 当前 marker：pytestmark=[module, real_service]；52 个性能矩阵 [module,performance,real_service(+slow)]；test_td07_acknowledged_rows_survive_container_restart 另 [fault_injection,restart]。**Objective 推断 functional 的 27 个中含可靠性语义用例（td07 部分成功/重放）**。
- 实际 Scope：module（单模块 Adapter/第三方原生能力验证；非 unit）。
- Fixture：真实 TDengine 3.3.6.13 专用容器（WIND_HUB_TEST_TDENGINE_* 环境）+ wide_probe fixture（建库/清库）；docker inspect 守卫 windhub.d2.disposable 标签。
- Mock 对象：无（直接驱动 taosws）；但**不经过 TDengineBackend 生产 Adapter**。
- 实际断言（代表）：
  - test_td08_full_row_and_null_overwrite（TD08）：连续写 3 行后**无任何回读断言**（见问题 4-1）。
  - test_td02_td03_multitable_and_statement_reuse（TD02/TD03）：动态子表 + statement 复用后逐点回读 500 值+质量。
  - test_td11_wide_schema_and_quality[raw/protocol/business]（TD11）：DESCRIBE 502/503 列、类型、VARBINARY(125) 质量列，写后逐值回读。
  - test_td12_database_parameters / candidate_parameter_readback（TD12）：SHOW CREATE DATABASE 归一化包含全部参数。
  - test_td01_single_table_native_baseline / test_td01_td04_td05_td06_td10_capacity_matrix（TD01/04/05/06/10）：容量矩阵（vgroups 2/4/8、buffer 128/256/512、workers、并发读），record_property 记录吞吐/分位；仅 vgroups=4&buffer=256&workers=4&无并发读 一档断言 rows/s≥300。
  - test_td07_acknowledged_rows_survive_container_restart（TD07）：docker kill/start 后已确认行回读。
  - test_td07_partial_success_and_ordered_replay（TD07）：冲突子表注入后计数∈(0,1)，有序重放覆盖值正确。
  - test_td11_native_type_boundaries ×13（TD11）：13 种类型边界+NULL 绑定回读。
  - test_td11_reject_excessive_declared_row_width（TD11）：超宽行声明被拒。
  - test_td09_compression_measurement（TD09）：6000 行变化数据回读 + 原生存储元数据记录（不造比率）。
  - test_td13_*（扩展）：STMT2 阶段计时矩阵、SQL 对照、冲突 UNKNOWN+有序重放（replay 后全量回读）。
  - test_td14_production_five_tag_multitable_stmt2（扩展）：生产五 TAG 形状多表 STMT2+TAG 回读。
- 设计判据：TD01-TD12 原生能力与参数（§10.6.2）；注意 §10.6.2 属"技术验证与性能试验"，凡验收真实 Adapter 的判据须由生产 TDengineBackend 路径提供。
- 处置：**保留 + 修复 1 + 补充说明**。修复：test_td08 补回读断言（含 NULL 覆盖验证）。补充：在验收台账中把本文件证据限定为"原生能力探针"，TD01-TD12 的 Adapter 级 PASS 须由 test_backend_multitable_real 类真实 Adapter 测试承担；TD01 缺与 taosBenchmark 互校（设计明文）。
- 证据：PARTIAL（80 nodeid 全部受 `WIND_HUB_TEST_TDENGINE_WIDE_PROBE=1`（27 个）与 `WIND_HUB_TEST_TDENGINE_WIDE_CAPACITY=1`（52 个）/`WIND_HUB_TEST_TDENGINE_WIDE_RESTART=1`（1 个）门禁，缺省全部 skip——skip 不计 PASS；本次未跑真实容器）。

#### 2. test_backend_multitable_real.py — 10 nodeids
- 被测模块：TDengineBackend（生产 Adapter）+ WideIngestionService + MetadataStore
- 当前 marker：[module, real_service, docker]（显式）；Objective 隐式 functional（execute_timeout/UNKNOWN/连接丢失用例实际为 reliability 语义）。
- 实际 Scope：module（Storage 模块 + 真实第三方 TDengine）。
- Fixture：真实 TDengine 3.3.6.13（R5Stack docker）；真实 MetadataStore（SQLite）；_DriverProbe 透明代理真实 taosws（仅注入故障钩子）。
- Mock 对象：无业务替身；_Evidence 为 MetadataStore 语义复刻（reserve/block）、_Resolver 静态 schema 解析替身、_ObservedOffsets 观测包装。**Kafka 未参与**（KafkaRecord 由测试构造直送 service.process）。
- 实际断言（代表）：多设备单 execute 完整行+5 TAG 回读；farm/schema/等级绝不共享 execute；同键后 offset 覆盖；statement 每连接每 schema 一次 prepare、LRU 逐出只关最旧；双连接不共享缓存 statement；execute 超时/执行后失败/真实连接丢失→UNKNOWN 围栏、offset 零推进、连接清理、新设备走新连接；反复 open/close 线程归零。
- 设计判据：STO-TC-003-01（混合批写、部分失败不 ACK、重放无坏重复）、TC-002（TAG/身份精确对应）、TC-008（多 Farm 不共写）、F08-F13、F15（TDengine 部分成功/UNKNOWN）、TD02/TD03/TD07 Adapter 级。
- 处置：**保留**（核心真实证据文件）。
- 证据：IMPLEMENTED（本审查实测 10/10 passed）。缺口：断言的 offsets 为进程内 PartitionOffsets，非真实 Kafka commit；"未持久成功不得 Kafka ACK" 仅有进程内 confirm 断言。

#### 3. test_missing_wide_table_real.py — 14 nodeids（7 场景 × quality 2 参数）
- 被测模块：WideHistoryQueryService / WideGroupedHistoryService / TDengineBackend 验证 / MetadataStore
- 当前 marker：[module, real_service, docker]；Objective 隐式 functional。
- 实际 Scope：module（真实 TDengine + 真实 SQLite）。
- Fixture：真实 TDengine R5Stack、真实 MetadataStore；_TwoDeviceResolver 契约替身。
- Mock 对象：无（backend 为真实 TDengineBackend）。
- 实际断言（代表）：已登记无子表→空页不伪造；分组查询跳过缺失设备只回真实行；物理表无登记/CREATING 态/登记指纹不符/TAG 指纹不符→TDengineSchemaConflictError（冷验证）；replay 未就绪→HistoryReplayUnavailableError。
- 设计判据：STO-TC-002（历史闭包不可覆盖/冲突不提交）、TC-004（缺表不伪造零）、F06-F07、F12（不可覆盖历史）。
- 处置：**保留**；计数注意 quality 参数为同一场景的筛选变体，TC 覆盖记 7 个场景而非 14。
- 证据：IMPLEMENTED（本审查实测 14/14 passed）。

#### 4. test_semantic_refresh.py — 9 nodeids
- 被测模块：WideIngestionService（语义刷新路径）+ CurrentStorageResolver/MetadataStore/语义归档
- 当前 marker：[module]（显式）；Objective 隐式 functional。
- 实际 Scope：module（业务模块 + 契约替身）；最后 1 个用例为 unit/模块内真实 SQLite。
- Fixture：_FakeResolver/_FakeBackend/_FakeEvidence/_FakeMetrics 替身；最后一个用例真实 MetadataStore+CurrentStorageResolver（tmp_path 归档）。
- Mock 对象：TDengine 写入（_FakeBackend.inserts）、配置历史解析（_FakeEvidence 复刻 record_id 围栏语义）。
- 实际断言（代表）：新 device_config_id 自动刷新一次后续传；历史可解析不触发刷新；路由键不匹配不触发刷新（坏记录阻断）；刷新拒绝/运行时失败阻断且不假 ACK；刷新边界 offset 连续；确认前缀在后续刷新失败后保持；重 pin 加法保留旧绑定。
- 设计判据：STO-TC-002（重 pin/旧版本保留）、TC-001（不错误 ACK）、F06（未知设备主动获取）、F21。
- 处置：**保留 + 修复 1**。修复：test_offsets_advance_contiguously 断言 `sum(len(g) for g in backend.inserts) >= 1` 过弱，应钉死去重后的精确行集。test_old_historical_pins_are_retained_across_current_repins 与 test_semantic_repin.test_repin_retains_old_and_new_semantic_device_versions 场景重复（同一 MetadataStore+resolver 同断言），**删除或改写其一**（问题 7-2）。
- 证据：PARTIAL（全部 mock 后端；真实对应证据在 test_record_identity_fence/test_semantic_repin）。

#### 5. test_record_identity_fence.py — 12 nodeids
- 被测模块：MetadataStore（SQLite WAL+FULL 持久 record_id 围栏）
- 当前 marker：[module, reliability]（显式）。
- 实际 Scope：module（真实 SQLite 持久组件；非纯 unit）。
- Fixture：真实 MetadataStore（tmp_path SQLite）。
- Mock 对象：仅 monkeypatch os.statvfs 模拟磁盘水位。
- 实际断言（代表）：九场景——同 id 同内容幂等/异内容阻断/跨 flush、跨重启仍阻断/不同 id 同物理键放行/SQLite 预留无 TDengine 成功标记/崩溃后同内容可重放/元数据损坏 fail-closed/毒丸保留不被覆盖/retry 精确 offset 解锁且幂等；低水位拒写可恢复；容量耗尽不是永久身份冲突。
- 设计判据：红线"同 record_id 异内容阻断、SQLite 预留≠TDengine 持久成功"；STO-TC-001（身份冲突判别）、TC-003（重放无坏重复）、F12、F15。
- 处置：**保留**。
- 证据：IMPLEMENTED（离线实测通过）。

#### 6. test_wide_ingestion.py — 19 nodeids
- 被测模块：WideIngestionService（批处理编排：去重/分组/并发/确认/围栏）
- 当前 marker：隐式 module/functional（文件无 pytestmark；test_record_identity_fence 同名语义但此处无）。
- 实际 Scope：module（业务模块 + 契约替身）；test_ingestion_rejects_out_of_contract_stmt2_batch_limits 为 unit（构造校验）。
- Fixture：Mock backend/resolver/evidence/metrics；_Evidence.reserve_kafka_records 为 MetadataStore 语义复刻。
- Mock 对象：TDengineBackend（insert_wide_batch/ensure_wide_table AsyncMock）、schema resolver、MetadataStore 围栏、指标。
- 实际断言（代表）：同 batch_id 逐字节重放幂等合并；同 record_id 异内容阻断不提交；不同 record_id 同行键后 offset 覆盖；残缺记录阻断；写超时→UNKNOWN 不提交；确定性 schema 冲突≠UNKNOWN；字节预算拆批（不拆行）；单行超预算阻断；writer_count 限并发组峰值；失败组等待全部在途 IO 后不提交；取消清理全部已启动写；全成功后指标+连续确认顺序精确。
- 设计判据：红线"完整行不拆批、commit 不越 UNKNOWN、确定失败与 UNKNOWN 区别"；STO-TC-001/003 逻辑层。
- 处置：**保留**。
- 证据：PARTIAL（mock 后端；真实层证据由 test_backend_multitable_real/test_record_identity_fence 补齐）。

#### 7. test_kafka_real.py — 1 nodeid
- 被测模块：KafkaStorageConsumer（真实 broker 消费、commit、rebalance）
- 当前 marker：[module, real_service, docker, kafka, fault_injection, restart]；Objective 隐式 functional ——**实为 reliability**（问题 9-1）。
- 实际 Scope：module（Storage 模块 + 真实 Kafka Broker）。
- Fixture：真实 Kafka（R5Stack）、真实 MetadataStore、真实 KafkaStorageConsumer；_GatedIngestion 为下游替身（只 observe/confirm）。
- Mock 对象：ingestion 服务（不落 TDengine）。
- 实际断言：commit 超时（容器 pause 注入）→回卷原游标重放→恢复后 offset=1；真实 broker 重启→coordinator 重发现后 offset 推进到 2；第二成员 rebalance→旧 owner 停止后仅新 owner 消费 offset 2，旧 owner calls 不含 2。
- 设计判据：STO-TC-010-01（撤销/fencing/offset 连续）、TC-006（重放）、F14-F15、TD07 的 Kafka 侧。
- 处置：**保留 + 补充**。补充：重放边界为 offset 语义（stub ingestion），真实"消费→TDengine 落盘→commit 对账"链路仍缺（问题 3-1）；建议 objective 改标 reliability。
- 证据：IMPLEMENTED（docker 门禁；本次未执行，离线机器无故障）。

#### 8. test_storage_capacity_publisher.py — 1 nodeid
- 被测模块：无生产模块（独立 aiokafka 发布器容量实验，"不启动 Storage"；非 Sink 服务）
- 当前 marker：[module, performance, real_service, docker, kafka]。
- 实际 Scope：module（第三方 Kafka Adapter/容量佐证）；若认作"Sink→Kafka 阶段容量"则归属 sink_service/cross_module 台账（问题 1-3）。
- Fixture：真实 Kafka（R5Stack，每档独立栈+唯一 topic）。
- Mock 对象：无。
- 实际断言：300 台×600 周期×500 点全副本幂等 ACK；4 行严格抽检逐点核对；peak_pending≤max_inflight；rows/s≥2850（_MINIMUM_ROWS_PER_SECOND）。
- 设计判据：P 矩阵"发布速率"侧（§10.6.3 稳定窗口发布速率≥100% 目标）；不是 Storage 持久化容量。
- 处置：**保留 + 修复 1**。修复：2850 行/s 阈值来源未记录（testing.md 禁止无实测依据阈值）——须在测试内注明推导（如 P3 300 行/s × 安全系数）或改为 baseline 报告制。
- 证据：PARTIAL（docker 门禁；本次未执行）。

#### 9. test_sink_wire_contract.py — 6 nodeids
- 被测模块：sink_service.encode_kafka_wide ↔ storage WideRecord 解码（+ collector.BatchBuilder 1 例）
- 当前 marker：隐式 module/functional（conftest 强制 module；**声明 cross_module 会 UsageError**）。
- 实际 Scope：**cross_module**（sink_service+storage_service（+collector）≥2 真实业务模块协作；问题 1-1/9-2）。
- Fixture：无（纯进程内编解码）。
- Mock 对象：无。
- 实际断言：protocol/business/raw 三等级 wire 往返（含 BUSINESS 必须 verified projection、RAW 保留原始字节不可伪造、collector 驱动载荷穿透、旧 point record/engineering 等级拒绝、schema_version≠3 拒绝）。
- 设计判据：冻结 Kafka JSON v3 契约、红线"RAW 不伪造源载荷、跨等级不混写"。
- 处置：**迁移**至 tests/contracts/（或 tests/cross_module/）并改标 cross_module/functional；作为 Storage 上游契约替身的合法性依据保留在模块台账引用。
- 证据：IMPLEMENTED（离线通过）。

#### 10. test_sink_storage_wide_contract.py — 1 nodeid
- 同上（sink encode → storage 严格解码单例往返，含质量位图/NULL/列序）。
- 实际 Scope：cross_module（同问题 1-1）。
- 处置：**迁移**（与 #9 同去向）。
- 证据：IMPLEMENTED。

#### 11. test_no_legacy_history_paths.py — 13 nodeids
- 被测模块：StorageServicer gRPC 面 + 退役面守卫
- 当前 marker：隐式 module/functional。
- 实际 Scope：module（13 个中：过滤校验 7 个为 unit 级 servicer 方法测试；面存在性 6 个为静态守卫）。
- Fixture：SimpleNamespace/Mock servicer（_auth/_consumer/_jobs）。
- Mock 对象：鉴权、消费状态、导出 job 管理器。
- 实际断言（代表）：QuerySamples/QueryAggregates/CreateExport 非法 filter 拒绝（缺 filter/缺 level+UTC 区间）且导出三 API 零调用；servicer/proto 无 QueryWideRows/StorageSample 旧面；TDengineBackend 无退役方法；resolver 无 point-sample 兼容面；src/storage_service 无退役实现文本。
- 设计判据：迁移守卫（F22"配置清理后…测试引用完整"近似）、TC-004 非法过滤拒绝。
- 处置：**保留**（防回归守卫非废弃测试）。
- 证据：IMPLEMENTED。

#### 12. test_wide_backend_multitable.py — 3 nodeids
- 被测模块：TDengineBackend statement 生命周期（mock taosws 驱动）
- 当前 marker：[module]（显式）。
- 实际 Scope：module（Adapter 逻辑 + 全 mock 驱动）。
- Fixture：Mock taosws driver/connection/statement；真实 MetadataStore。
- Mock 对象：taosws 全部 I/O。
- 实际断言：多设备 statement 每连接一次 prepare、USE 一次、close 归一；UNKNOWN 多设备围栏全部子表；stage 汇总 256 次滚动有界。
- 设计判据：TC-003 statement 所有权/UNKNOWN 围栏逻辑。
- 处置：**保留**（真实对应见 #2）。
- 证据：PARTIAL（mock 驱动）。

#### 13. test_wide_stmt2.py — 6 nodeids
- 被测模块：wide_stmt2（bind_wide_columns/write_wide_stmt2 绑定与所有权）
- 当前 marker：隐式 module/functional —— **实为 unit**（纯绑定函数 + Mock 驱动；问题 9-3）。
- 实际 Scope：unit。
- Fixture：Mock 驱动/连接/statement。
- 实际断言（代表）：多设备完整五 TAG 绑定形；传入 statement 复用不 double-close；负 affected 关闭自有 statement；未验证设备先拒；>1000 行拒于驱动分配前；stage 计时不改绑定。
- 设计判据：TC-003 绑定完整性、TD02 形状（真实验证在 probe/#2）。
- 处置：**保留**（可改标 unit）。
- 证据：IMPLEMENTED（逻辑层）。

#### 14. test_wide_record.py — 14 nodeids
- 被测模块：WideRecord.from_kafka_json（领域解码/校验）
- 实际 Scope：**unit**（纯函数；当前隐式 module，问题 9-3）。
- Fixture/Mock：无。
- 实际断言：完整设备行按物理列序；缺点/多点不插值；重复 JSON 成员拒绝；坏 quality/NaN/非标量拒绝；NOT_COLLECTED 必须 NULL；schema_version 1/2/"3"/None 拒绝；engineering/PROTOCOL 别名/空 level 拒绝。
- 设计判据：TC-001 无效批次拒绝、红线 RAW/等级、F10。
- 处置：**保留**（改标 unit）。
- 证据：IMPLEMENTED。

#### 15. test_wide_row.py — 9 nodeids
- 被测模块：bind_wide_row（物理绑定/边界）
- 实际 Scope：**unit**（当前隐式 module）。
- 实际断言：完整行含 NULL 绑定；RAW hex→原始二进制；5 组越界/超宽在任何 IO 前拒；FLOAT/DOUBLE 无损整数拒绝。
- 设计判据：红线"完整行原子绑定"、F09-F10、TD11 类型边界（逻辑层）。
- 处置：**保留**（改标 unit）。
- 证据：IMPLEMENTED。

#### 16. test_wide_missing_table.py — 5 nodeids
- 被测模块：WideHistoryQueryService 缺表/冲突语义 + MetadataStore.require_ready_wide_table
- 实际 Scope：module（4 个 fake 后端逻辑 + 1 个真实 SQLite）。
- Mock 对象：_Backend（verify 抛错替身）。
- 实际断言：未建表→空页且零下推读取；冲突→阻断；元数据缺登记→WideTableNotCreatedError。
- 设计判据：TC-002/TC-004 缺表不伪造、F06-F07。
- 处置：**保留**。
- 证据：PARTIAL（真实对应 #3）。

#### 17. test_tdengine_decode.py — 5 nodeids
- 被测模块：TDengineBackend._datetime_us（时间戳解码）
- 实际 Scope：**unit**（纯静态方法；当前隐式 module）。
- 实际断言：带时区 us/十进制/毫秒+空格时区解码正确；naive/垃圾输入抛 TDengineSchemaConflictError。
- 设计判据：时标保真（TC-004 时间语义、TD11）。
- 处置：**保留**（改标 unit；注：naive 时间戳判 SchemaConflict 的分类是否符合"确定失败"语义可由设计裁定——当前按 fail-closed 记录）。
- 证据：IMPLEMENTED。

### lifecycle/

#### 18. test_reload_restart_decision.py — 7 nodeids（参数化 change×7）
- 被测模块：storage_main._reload_requires_restart（Reload 决策）
- 实际 Scope：**unit**（纯决策函数 + monkeypatch）。
- Fixture/Mock：monkeypatch current_storage_config；config 用 cast 占位对象。
- 实际断言：仅 Hash 变化不强制重启；farm/kafka/settings/config/data_root 变化要求 RESTART_REQUIRED。
- 设计判据：STO-TC-009-01 前半（RESTART_REQUIRED 明确）。
- 处置：**保留 + 补充**。TC-009 后半"活动 Hash 与实际运行资源一致"无测试（问题 3-4），需补 Reload 实际执行+资源核对用例。
- 证据：PARTIAL。

#### 19. test_tdengine_timeouts.py — 7 nodeids
- 被测模块：TDengineBackend 连接池/截止/故障隔离
- 实际 Scope：module（Adapter + 模拟驱动替身 _Driver/_Connection/_Statement；真实 MetadataStore）。
- Mock 对象：taosws 驱动（线程事件门控模拟阻塞）。
- 实际断言：查询超时丢弃迟到连接并有界替换；prepare/bind/execute/close 四阶段同一截止；连接错误丢弃重建；连接超时关闭迟到 socket。
- 设计判据：TC-003 超时语义、F20（资源有界）、TD03（连接失效重建的 Adapter 侧）。
- 处置：**保留**。
- 证据：PARTIAL（驱动为模拟件；真实连接丢失已在 #2 实证）。

### quality/

#### 20. test_quality_bitmap.py — 8 nodeids
- 被测模块：quality_bitmap（pack/unpack）
- 实际 Scope：**unit**（纯函数）。
- 实际断言：低位优先跨字节往返；500 点=125 字节；非法质量值拒绝；空/填充位校验。
- 设计判据：TD11 质量位图、F10。
- 处置：**保留**（改标 unit）。
- 证据：IMPLEMENTED。

#### 21. test_wide_quality_filter.py — 8 nodeids
- 被测模块：WideHistoryQueryService 质量筛选+游标契约
- 实际 Scope：module（AsyncMock 后端业务逻辑）。
- Mock 对象：backend.fetch_wide_history。
- 实际断言：筛选页不跳过首个合格 lookahead（游标按消费位推进）；游标绑定质量谓词不可重绑；非法质量谓词/重复/异点集拒绝；NULL+独立质量保留；游标不得达/越冻结 horizon。
- 设计判据：TC-004 质量筛选/分页、TC-005 质量语义。
- 处置：**保留**。
- 证据：PARTIAL（mock 后端）。

### queries/

#### 22. test_wide_query.py — 3 nodeids
- 被测模块：WideHistoryFilter 校验 + TDengineBackend._fetch_wide_history_sync 回读解码
- 实际 Scope：module（3 个中：filter 校验 1 个 unit；回读 2 个用 object.__new__ 半成品后端+Mock 连接——**非真实 SQL 回读**）。
- Mock 对象：TDengine 连接（query 返回手造行）。
- 实际断言：未知版本字段拒绝；质量位按全 schema 序解码且 SQL 含区间/质量列；UNKNOWN 写未结算时回读被阻断。
- 设计判据：TC-004 投影不混版本、红线"跨指纹不混写"。
- 处置：**保留**（质量位按序解码是关键断言；真实 SQL 字符串断言较弱，建议补真实库回读对应——#3 已有部分）。
- 证据：PARTIAL。

#### 23. test_wide_query_service.py — 9 nodeids
- 被测模块：WideHistoryQueryService 分页/游标
- 实际 Scope：module（AsyncMock 后端）。
- 实际断言：分页无重复时间戳（游标 after_time_us 精确）；游标绑定 schema 版本；后端乱序 fail-closed；5 种畸形物理行拒绝；他版本字段行拒绝。
- 设计判据：TC-004 分页一一对应（逻辑层）、F17。
- 处置：**保留**。
- 证据：PARTIAL。

#### 24. test_wide_aggregate.py — 15 nodeids
- 被测模块：WideAggregationService
- 实际 Scope：module（Mock history）。
- 实际断言：uint64 MAX 精确跨窗；签名聚合游标稳定不可重绑；大无符号 AVG 拒有损浮点；快照游标页大小变更拒绝；replay 期缓存快照围栏；7 种非法物理值聚合拒绝；BAD/UNCERTAIN/NOT_COLLECTED 不入 good_count；质量谓词只作用于有效子集+诊断计数保留；有符号 64 位边界 MIN。
- 设计判据：STO-TC-005-01（四质量/NULL/64 位边界、非法精度拒绝、可复算）。
- 处置：**保留 + 补充**。"COUNT/MIN/MAX/AVG 与独立高精度参考一致"须补真实 TDengine 聚合 SQL 对照用例（现为手造期望值）。
- 证据：PARTIAL。

#### 25. test_d5_explicit_quality_aggregate.py — 4 nodeids（quality×operation 参数 2×2）
- 被测模块：WideAggregationService（D5 冻结契约：显式质量替代默认 GOOD）
- 实际 Scope：module（Mock history）。
- 实际断言：显式非 GOOD 质量参与聚合且 good_count=0。
- 设计判据：TC-005 质量筛选聚合。
- 处置：**保留**。
- 证据：PARTIAL。

#### 26. test_wide_export.py — 8 nodeids
- 被测模块：export_grouped_wide_history（导出产物）
- 实际 Scope：module（Mock history + 真实文件系统产物）。
- 实际断言：CSV zip（manifest+分组 CSV、语义列/质量/CSV 注入转义/指纹）；JSON 原样质量与 NULL；配额失败零残留；跨页 schema 指纹不一致拒；跨页重复时间戳拒；质量值不一致拒；目录 fsync 失败回滚；replay 门禁阻断最终产物。
- 设计判据：TC-004 导出（原子性、受理与文件完成独立）、F17。
- 处置：**保留 + 补充**。TC-004"导出受理与文件完成独立判定"（CreateExport job 受理≠完成）在 servicer/job 层无测试（问题 3-3）。
- 证据：PARTIAL。

#### 27. test_wide_active_query_metrics.py — 2 nodeids
- 被测模块：WideHistoryQueryService 活动查询计量
- 实际 Scope：module（Mock 后端）。
- 实际断言：in-flight 计数升/降；错误路径释放配额。
- 设计判据：F20/TC-011 连接占用有界的一部分。
- 处置：**保留**。
- 证据：IMPLEMENTED（逻辑层）。

#### 28. test_wide_rpc_contract.py — 2 nodeids
- 被测模块：storage_service_pb2 生成契约
- 实际 Scope：**unit**（proto 描述符断言）。
- 实际断言：QuerySamples 注册且消息全名精确、无 QueryWideRows；uint64/NULL/质量字节 protobuf 往返保真。
- 设计判据：TC-004 RPC 契约、F17 类型保真。
- 处置：**保留**（可归 tests/contracts；module 台账引用即可）。
- 证据：IMPLEMENTED。

#### 29. test_wide_rpc_handler.py — 1 nodeid
- 被测模块：StorageServicer.QuerySamples
- 实际 Scope：module（servicer + Mock 子组件）。
- Mock 对象：_auth/_point_tables/_grouped_query/_consumer。
- 实际断言：鉴权 require 精确调用；组/列/指纹/业务名/单位/u64/NULL/质量位映射全对。
- 设计判据：TC-004 gRPC 输出保真、权限断言。
- 处置：**保留**。
- 证据：PARTIAL（mock 子组件；真实链路属 cross_module/e2e）。

#### 30. test_wide_rpc_physical_bounds.py — 26 nodeids
- 被测模块：StorageServicer.QuerySamples 物理边界序列化
- 实际 Scope：module（servicer + Mock 子组件）。
- 实际断言：18 组越界值（含 NaN/Inf/10**500/中文超宽/VARBINARY 超长）拒绝为 TDengineSchemaConflictError 且无部分成功；7 组合法边界值正确 oneof 字段；指纹不匹配拒绝。
- 设计判据：TC-004/TC-005 边界拒绝、F09。
- 处置：**保留**。
- 证据：PARTIAL。

#### 31. test_reconcile_unit.py — 9 nodeids
- 被测模块：**tests/e2e/reconcile.reconcile_persisted（测试助手，非生产代码）**
- 当前 marker：[module]（显式）——实际 **unit**。
- 实际 Scope：unit（纯函数）。
- 实际断言：对账算法覆盖率/重复/身份-质量-时间-值全要素匹配/容差有界。
- 设计判据：TC-004/007"独立对账"的**验证器自检**，非 Storage 行为。
- 处置：**迁移**（问题 1-2）：移至 tests/e2e/ 或 tests/support/ 并注明"对账器自检"；不得计入 Storage 模块 TC 覆盖分母，避免与真实对账证据重复计数（问题 7-3）。
- 证据：IMPLEMENTED（但归属错位）。

### replay/

#### 32. test_kafka_retry.py — 27 nodeids
- 被测模块：KafkaStorageConsumer（退避/提交/分区隔离/代际/预取缓冲）
- 当前 marker：[module]（显式）。
- 实际 Scope：module（消费者编排 + 假 broker _Consumer 替身）。
- Mock 对象：AIOKafkaConsumer（monkeypatch 整体替换）、ingestion、Metadata（_Metadata 复刻围栏 API）。
- 实际断言（代表）：退避序列与 max_attempts；无限重试封顶+成功清零；commit 失败/超时回卷原游标；重试回卷到最早未确认（非批尾）；处理/提交中 revoke 阻断旧代 commit/seek；旧代失败不复活重试计数；STOP 打断退避；assignment 恢复 committed 位置、拒绝 bootstrap/retention OFFSET_GAP；schema 冲突分区隔离+retry 恢复连续前缀；durable 拒绝 retry 不恢复；三分区 FIFO+跨分区并行；阻断分区不暂停他人；预取重叠 poll、rebalance 丢弃旧代队列、连续合并/缺口不合批、STOP 冲刷已受理行、致命错误释放缓冲、优雅停止排空、预取批等 worker 期间代际/游标重检、行背压封顶、关库排空截止为校验过的配置。
- 设计判据：STO-TC-001/006/010 逻辑层、红线"commit 不越过 UNKNOWN"、F20。
- 处置：**保留**（覆盖面广、断言精确）。
- 证据：PARTIAL（假 broker；真实 broker 对应 #7）。

#### 33. test_partition_offsets.py — 4 nodeids
- 被测模块：PartitionOffsets（状态机）
- 实际 Scope：**unit**（纯状态机；当前 [module] 显式——可改 unit）。
- 实际断言：连续确认才推进；缺口/乱序/未投递拒绝；撤销代不能确认/变更/再撤销；非法初值/陈旧代拒绝。
- 设计判据：红线"offset 连续无错误重复"、TC-010。
- 处置：**保留**（改标 unit 供台账精确）。
- 证据：IMPLEMENTED。

#### 34. test_kafka_replay_gate.py — 1 nodeid
- 被测模块：KafkaStorageConsumer.recovering 可见性门
- 实际 Scope：unit（object.__new__ 裸状态断言）。
- 实际断言：空 assignment 不宣称历史就绪。
- 设计判据：TC-006"不读过时 snapshot"入口门。
- 处置：**保留**。
- 证据：IMPLEMENTED（逻辑层）。

#### 35. test_replay_visibility.py — 3 nodeids
- 被测模块：replay 可见性（consumer.recovering + WideHistoryQueryService.read_available）
- 实际 Scope：module（AsyncMock 后端）。
- 实际断言：未结算不放行查询且零下推；读中 replay 开始→结果作废抛 HistoryReplayUnavailableError；recovering 与 assignment/目标联动。
- 设计判据：STO-TC-006-01"不读过时 snapshot"。
- 处置：**保留 + 补充**。TC-006"恢复用时实测"无任何测量用例（问题 3-2）。
- 证据：PARTIAL。

### schema/

#### 36. test_semantic_repin.py — 3 nodeids
- 被测模块：CurrentStorageResolver.pin_current + MetadataStore + 语义归档
- 实际 Scope：module（真实 SQLite+文件归档）。
- 实际断言：加法重 pin 新旧绑定共存；无效候选不部分提交（零登记、归档目录不建）；跨 farm/重复表拒绝。
- 设计判据：STO-TC-002-01（重 pin、历史不可覆盖、失败不落半态）、F02-F05。
- 处置：**保留**（注意与 #4 最后一例重复，删其一）。
- 证据：IMPLEMENTED。

#### 37. test_wide_ddl.py — 6 nodeids（3 参数 + 3）
- 被测模块：wide_ddl（stable_ddl/subtable_ddl）
- 实际 Scope：**unit**（纯 DDL 生成）。
- 实际断言：STABLE 单行时间戳+全列+质量列、无退役列；子表五 TAG 身份（等级 1/2/3+指纹）；TAG 引号转义不拼接；不可信库标识符拒绝。
- 设计判据：TC-002 物理 DDL 契约、F02-F05、TD11。
- 处置：**保留**（改标 unit）。
- 证据：IMPLEMENTED。

#### 38. test_wide_schema.py — 8 nodeids
- 被测模块：WideSchema.build（身份/类型/宽度）
- 实际 Scope：**unit**（纯构造）。
- 实际断言：列序按 UTF-8 point_id 非输入序且指纹稳定；身份/类型/等级变化→4 个不同表族、子表名含设备；500 点=125 字节质量+声明行宽公式；超宽 RAW 拒不拆；4 种非法 SQL 类型拒绝。
- 设计判据：TC-002 指纹/表族、红线"跨指纹不混写"、TD11。
- 处置：**保留**（改标 unit）。
- 证据：IMPLEMENTED。

---

## 问题类别清单

### 1 归属错误
- **1-1**（P1）test_sink_wire_contract.py（6）+ test_sink_storage_wide_contract.py（1）：真实 sink_service/collector/storage 三方编解码协作，按 Scope 规则属 cross_module，位于 tests/storage_service 被 conftest 强制 module（声明 cross_module 直接 UsageError）。→ 迁移 tests/contracts/ 或 tests/cross_module/。
- **1-2**（P1）test_reconcile_unit.py（9）：被测对象是 tests/e2e/reconcile.py 测试助手，不是生产模块；计入 storage_service 台账会虚增 TC-004/007 覆盖。→ 迁移 tests/e2e/ 或 tests/support/，标注"对账器自检"。
- **1-3**（P2）test_storage_capacity_publisher.py（1）：独立发布器容量（不启动 Storage、非 Sink 服务），既非 Storage 持久化容量（TC-007）也非 Sink 模块证据；建议归属 sink_service/cross_module 台账或在 TC-007 下明确记为"发布阶段佐证（非合格性）"。

### 2 违反冻结设计
- 未发现测试断言与冻结红线直接冲突（不拆行、不越 UNKNOWN、RAW 不伪造、指纹不混写、确定失败≠UNKNOWN 均有针对性断言）。
- **2-1**（P2 观察）test_wide_ingestion/semantic_refresh/missing_table 中 `_FakeEvidence.reserve_kafka_records` 等在测试侧复刻 MetadataStore 冻结语义（三处同构代码），存在与真实实现漂移后假绿的风险；建议改为共享 helper 并与 MetadataStore 单测交叉引用。
- **2-2**（P2 观察）test_storage_capacity_publisher 的 `_MINIMUM_ROWS_PER_SECOND = 2850` 无出处记录，与 testing.md"不要无实测依据预置阈值"张力（见 4-3）。

### 3 未覆盖 TC / 异常分支（缺口按编号）
- **STO-TC-001-01**：缺"真实 Broker 消费 → 真实 WideIngestionService → 真实 TDengine 落盘 → offset 与物理行逐一对账"的单模块组合用例（现为三段分离：假 broker 逻辑 / 真 broker+stub ingestion / 真 TDengine+进程内 offsets）。§10.1 明文要求真实 Broker 消费+落盘读回不得 mock 自证。**P1**
- **STO-TC-004-01**：缺超大时间窗口拒绝（max_range_days=31 无任何测试）；缺"导出受理与文件完成独立判定"（job 生命周期）；缺独立 SQL 与 gRPC 分页/导出结果一一对应的模块级对账（若划 cross_module/e2e 须在台账注明去向）。**P1（窗口/受理判定）**
- **STO-TC-005-01**：缺 COUNT/MIN/MAX/AVG 与独立高精度参考（真实 SQL）对算；缺非数值列聚合拒绝的显式分支。**P2**
- **STO-TC-006-01**：缺恢复用时实测基线（注入-检测-恢复时标记录）；缺备份/恢复（backup/restore）全部用例（UC-03/F17 工况明列"备份/恢复"，tests/storage_service 零覆盖）。**P1（备份恢复）**
- **STO-TC-007-01**：缺 Kafka→Storage 阶段 30×500×10Hz（P3）持续吞吐/积压有界/不提前 ACK 的整体工况测试；现有 80 个 probe 为裸库原生（默认 600 周期≈60s），1 个为发布器侧；P1（10 台）/P2（12 台）工况名目不存在；"稳定窗口≥目标 95%、lag/缓冲斜率"判定未实现为测试。**P1**
- **STO-TC-008-01**：缺"查询 farm-a 不可见 farm-b 行"的显式读隔离断言（仅写路径分库证据）。**P2**
- **STO-TC-009-01**：缺 Reload 实际执行后"活动 config_hash 与运行资源一致"核对；缺失败保留旧活动配置/在途代际（F16 整体原子切换）。**P1**
- **STO-TC-010-01**：缺恢复用时实测（同 006）；旧 owner 禁确认有真实证据（#7）。**P2**
- **STO-TC-011-01**：**整体缺失**——分页/导出/聚合 P50/P95/P99、超时取消有界占用均无测试。**P1**
- **F 缺口**：F01（空库启动不预建表显式断言）、F18-F19（参数回读仅 probe 级；保留缩小授权、重启核验映射缺失）、F22（配置清理后闭包完整性缺失）；F20 RSS 无持续增长无门禁断言。**P2**
- **TD 缺口**：TD01 缺与 taosBenchmark 互校（设计明文）；TD01-TD12 的 Adapter 级证据仅部分（#2 覆盖 500 点写/读/TAG/UNKNOWN，但 TD04/TD05 参数矩阵、TD06 阈值并行度、TD09 压缩率、TD10 并发读均为原生 probe 级）。**P2**
- **P 缺口**：P1-P3 仅"裸库"阶段（probe，环境门禁）+ "发布器→Kafka"（非 Sink 服务）；"Kafka→Storage""Sink→Kafka""完整链路"三阶段未测。**P1**

### 4 断言不足
- **4-1**（P1）test_tdengine_wide_probe.py::test_td08_full_row_and_null_overwrite：写 3 行（含 NULL 首点后覆盖）后**无任何回读断言**即结束，docstring 声称的"后完整行覆盖含 NULL"从未被验证。→ 修复：补 `_assert_row`（覆盖后 base=200、首点 NULL）。
- **4-2**（P2）test_semantic_refresh.py::test_offsets_advance_contiguously：`assert sum(len(g) for g in backend.inserts) >= 1` 弱断言，未钉死去重后的精确行集。
- **4-3**（P2）test_storage_capacity_publisher.py：2850 行/s 硬阈值无推导记录；仅 4 行严格抽检（容量测试可接受，但须与"最终回读"判据分工写明）。
- **4-4**（P3）test_wide_record.py::test_invalid_point_value_or_quality_is_rejected：4 类违例循环共享裸 `pytest.raises(ValueError)`，无错误消息区分。

### 5 Mock/Fake 冒充真实确认
- 未发现"mock TDengine/Kafka 却声称持久化/ACK 成功"的红线违规：mock 层测试均只断言调用/逻辑，真实证据由 #2/#3/#7/#15 单独提供。
- **5-1**（P2 关注）test_tdengine_wide_probe 明文"not system acceptance"，但 TD01-TD12 细目在 §10.6.2 属模块验收分母——若台账以 probe PASS 直接核销 TD01-TD12 即构成"无 Adapter 证据计入验收"；须限定为原生能力证据。
- **5-2**（P3）test_semantic_refresh/_FakeBackend.inserts 以列表充当"已写入"，断言语义停留在编排层；文档已注明替身性质，保持即可。

### 6 无执行证据计入验收
- 设计 §10.2 四表"证据与结果"仍为 **NOT_RUN**，与 369 nodeid 的存在不矛盾（测试实现≠执行证据）。
- **6-1**（P1）test_tdengine_wide_probe 全部 80 nodeid 为显式环境门禁 skip（PROBE/CAPACITY/RESTART 三开关）；按 testing.md skip 不计 PASS——任何 TD/P 细目核销不得引用这些 nodeid 为已执行 PASS。
- **6-2**（P2）26 个 docker nodeid 依赖 daemon；test_kafka_real/test_storage_capacity_publisher 本次未执行。本审查实测证据：离线 263 passed（1.48s）+ 真实 TDengine 24 passed（88.7s）。
- **6-3**（P3）test_kafka_real 在 docker 缺失时 `pytest.skip("NOT_RUN…")`，而 #2/#3 同条件用 fixture `assert docker_available()` 直接 ERROR——同目录两种环境缺失语义不一致（skip 合规 vs error）。

### 7 同一 TC 重复计数
- **7-1**（P2）test_missing_wide_table_real 的 quality 参数 2 倍化 7 场景→14 nodeid，TC 覆盖应按 7 场景计。
- **7-2**（P2）test_semantic_refresh::test_old_historical_pins_are_retained_across_current_repins 与 test_semantic_repin::test_repin_retains_old_and_new_semantic_device_versions 为同一场景两份实现（同 MetadataStore+resolver+断言族）→ 删/并其一。
- **7-3**（P2）test_reconcile_unit 的对账断言与 TC-004/007 的真实对账证据同 TC 编号双计风险（随 1-2 迁移消除）。
- **7-4**（P3）test_tdengine_wide_probe 单测打包多细目（test_td01_td04_td05_td06_td10_capacity_matrix 一名含 5 细目、test_td02_td03 含 2）；台账须按 TD 编号去重核销，防"一测多计"或"多测重复计"。

### 8 废弃测试 / fixture
- 未发现废弃测试：test_no_legacy_history_paths 为退役面防回归守卫（保留）；config_factory 明确取代已退役 load_storage_config（现行契约，保留）。
- **8-1**（P3 观察）tests/storage_service 无自有 conftest，跨文件 fixture（stack/driver/real_wide）不共享重复搭建，尚可接受。

### 9 marker 不一致
- **9-1**（P2）test_kafka_real：工作语义为 reliability（rebalance/恢复），Objective 推断/隐式 functional——应显式 `reliability`；同类：test_tdengine_wide_probe::test_td07_acknowledged_rows_survive_container_restart（fault_injection/restart 但 objective functional）。
- **9-2**（P2）#9/#10 cross_module 实质被强制 module 标记（与 1-1 同源）。
- **9-3**（P2）一批纯 unit 文件（test_wide_record/test_wide_row/test_wide_schema/test_wide_ddl/test_quality_bitmap/test_tdengine_decode/test_partition_offsets/test_reload_restart_decision/test_reconcile_unit/test_wide_stmt2 主体）被推断/声明为 module；按重判规则应 unit（conftest 允许声明 unit）。
- **9-4**（P3）192/369 nodeid 无显式 scope/objective marker（依赖 conftest 推断）；运行时满足"恰一个 scope+一个 objective"，但显式化不足、不利台账核查。

### 10 CI 选择问题（仅记录）
- **10-1** docker 型测试（26 nodeid）在默认全量跑 `tests/storage_service` 时无差别执行，80 个 probe 在无开关环境空 skip；建议 CI 以 `-m "not docker"` 为快速档、docker 档单独触发（性能类 marker 已由 scripts/ci_gate.py 单独触发的先例）。
- **10-2** fixture 环境缺失语义不一（6-3）会影响 CI 结果分类（error vs skip）。

---

## TC 覆盖缺口汇总（处置视角）

| TC | 现有证据 | 缺口 | 级别 |
|---|---|---|---|
| 001 | 解码拒绝/围栏/消费者逻辑/真 broker offset（#5/6/7/14/32） | 真 broker→真写→真库组合对账 | P1 |
| 002 | 重 pin/指纹/TAG/DDL（#3/4/36/37/38/2） | 冷启动重 pin 后旧数据真实读回（部分有） | P2 |
| 003 | 真 TDengine 混批/UNKNOWN/重放（#2/probe） | 真实 Kafka ACK 环节（组合缺口同 001） | P1 |
| 004 | 分页/游标/导出/过滤拒绝（#22-30/11/3） | 超大窗口拒绝、导出受理≠完成、独立 SQL×gRPC 对账 | P1 |
| 005 | 聚合精度/质量/边界（#24/25/20） | 真实 SQL 高精度对算、非数值聚合拒 | P2 |
| 006 | replay 门/重放隔离（#32-35/7） | 恢复用时实测、备份/恢复全缺 | P1 |
| 007 | 裸库 probe+发布器（#1/8） | Kafka→Storage P3 工况、积压有界、不提前 ACK | P1 |
| 008 | 写路径分库（#2） | 读隔离显式断言 | P2 |
| 009 | 重启决策（#18） | Hash-资源一致、原子切换/失败保留 | P1 |
| 010 | 真 rebalance+状态机（#7/32/33） | 恢复用时实测 | P2 |
| 011 | —（仅活动计数 #27） | 查询性能分布、超时取消有界 | P1 |
| F01/F18/F19/F22 | 无/零散 | 启动不预建表、授权缩小、重启映射、清理闭包 | P2 |
| TD01-TD12 | 原生 probe 齐（#1）+ Adapter 部分（#2） | taosBenchmark 互校；probe 门禁执行证据 | P2 |
| P1-P3 | 裸库 60s 级 + 发布器 | 三阶段完整工况、600s 稳态、判定阈值 | P1 |

## 处置分布

- 保留：31 文件（含 6 处建议改标 unit/reliability）
- 迁移：3（test_sink_wire_contract、test_sink_storage_wide_contract、test_reconcile_unit）
- 修复：5 处（test_td08 缺断言、semantic_refresh 弱断言、publisher 阈值出处、semantic_repin 重复删除、kafka_real objective）
- 补充：TC 缺口新增用例若干（001 组合链、004 窗口/导出受理、006 备份恢复+用时、007 P3、009 Reload 执行、011 全部）
- 删除：0（1 处重复与 semantic_repin 合并时删除）
