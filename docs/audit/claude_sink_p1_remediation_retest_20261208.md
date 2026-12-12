# Sink 五项 P1 整改及 Storage 契约集中独立复测报告

- 报告文件：`docs/audit/claude_sink_p1_remediation_retest_20261208.md`
- 基线报告（历史证据，**未修改**）：`docs/audit/claude_sink_service_acceptance_20261208.md`（`592da99ae`）
- 执行方：Claude Code（独立复测 / 静态校验 / 故障注入 / 测试修复 / 局部边界修复）
- 生产整改方：ChatGPT（22 个提交）
- 分支：`feat/frozen-design-implementation-20261207`
- 执行日期：2026-12-08

---

## 1. 基线、提交与冻结一致性

### 1.1 基线

| 项 | 值 |
|---|---|
| 交接 HEAD | `291ff7469b0e85b7ca9ff2fe54764fecbf8b24d1` |
| `git fetch origin` 核对 | HEAD 与交接完全一致，工作区 clean |
| 最终 HEAD | `666344690`（+ 本地报告提交） |

### 1.2 ChatGPT 整改提交（22 个）

| 范围 | SHA | 对应 |
|---|---|---|
| **F-1 Kafka Wire** | `1bf48f67e` `122295f77` `c0fd27ad9` `d26f0f67a` `bc341dc88` | 13 字段 + 点数组 + record_id + 四态质量串 |
| **F-2 DLQ** | `64f329684` `4af61acfc` `2c9ff626d` | 超限 Record 拒绝/分类/转 DLQ |
| **F-3 幂等** | `cf2849749` | int/bool 失效值 fail-closed |
| **F-4 Redis DB** | `08da77e37` `5ca5f70c7` `e767d8434` | db_index 传递 + AUTH/重连后 SELECT |
| **F-5 额度** | `c8d99de02` `ff9bea9a3` `e480e957f` `c1f4ec1fd` `1d2b85be4` `19cc1ad1b` | 物理目标并发额度 |
| **P2 关联** | `7a4905653` `19df21172` `291ff7469` | STOP 意图、staging 隔离、异常退出回收 |
| **Storage 侧** | `845e2e9cb` | 批内同键异内容阻断 |

### 1.3 本轮 Claude Code 提交

| SHA | 类别 | 摘要 |
|---|---|---|
| `666344690` | 静态 + 测试 | 清零整改引入的 2 ruff + 4 mypy + 11 format；**F-3 幂等全矩阵 + F-4 Redis 逻辑库隔离** 真实证据（15 例） |

### 1.4 冻结一致性（未修改）

| 设计文档 | SHA |
|---|---|
| `wind-hub_总体逻辑架构设计_v2_7.md` | `29663d0516b5` |
| `软件设计模板_v1_19.md` | `9a8ce8de641a` |
| `Common_接口设计_v1_8.md` | `e4337fb0ca30` |
| `Configuration_Service_软件设计_v2_20.md` | `d50b02276803` |
| `Core_软件设计_v2_19.md` | `c8c554e4affc` |
| `Sink_Service_软件设计_v2_29.md` | `eb9e1d208275` |
| `Storage_Service_软件设计_v2_18.md` | `bfd3190eaf87` |
| `wind-hub_跨模块测试设计_v2_20.md` | `58e0934fcf45` |

Proto / SQLite Schema / 标准 Seed **零改动**。

---

## 2. F-1 Kafka v3 ↔ Storage 契约

**权威**：`Sink_Service_软件设计_v2_29.md` §8.10.1.6 + `Storage_Service_软件设计_v2_18.md` §8.6.1。**既有七字段测试不作规范**。

### 2.1 生产编解码（逐项实证）

| # | 核查 | 结论 | 证据 |
|---|---|---|---|
| 1 | 13 顶层字段齐全非空、`schema_version` 为 JSON 整数 3、`points` 为 **数组** | **PASS** | `kafka_wire.py:151-166`；`wide_record.py:25-30,133-140,160-162` |
| 2 | 逐点 7 字段、精确命名、可空语义 | **PASS** | `kafka_wire.py:136-144`；`wide_record.py:31-34,165-180` |
| 3 | UTF-8 `point_id` 升序、无重复、未采集点占列 | **PASS** | `kafka_wire.py:100`；`wide_record.py:172-173,195-197,233-234` |
| 4 | `record_id` 确定性与预映像逐字节一致 | **PASS（P3 转义歧义）** | 预映像 `[3,batch_id,data_level,wind_farm_id,device_id,device_config_id,point_table_id]` 与设计逐位一致；两侧 `ensure_ascii=False` 互通 |
| 5 | 重投逐字节一致 | **PASS** | 无 `now()` 入编码；键序固定；`json.dumps` 最短往返 repr |
| 6 | 四态质量字符串 + RAW/PROTOCOL 空业务身份 / BUSINESS 非空身份单位 | **PASS** | 编解码双侧强制 |
| 7 | NULL 语义 | **PASS** | 未采集点 `sample_id/value/value_type` 为 null；与设计文本一致 |
| 8 | 业务点映射真实性 | **PASS** | 历史闭包投影，未映射点拒投；`point_id` 保留源物理 ID |
| 9 | i64/u64 无损十进制字符串、f64 有限、NaN/Inf 拒绝 | **PASS** | 编解码双侧 |
| 10 | Storage 同步解析 + 批内同 `record_id` 异内容阻断 | **PARTIAL FAIL** | 形状同步正确；但冲突阻断**窄于设计**（见 F-1b） |
| 11 | 历史身份真实性 | **PASS** | `device_config_id`/`point_table_id` 来自采样时不可变批 |
| 12 | Kafka→TDengine 真实读回 | **NOT PROVEN** | 代码路径完整，但无测试以新 v3 形状走通并核对身份 |
| 13 | 旧格式拒绝 | **PASS** | 7 字段信封、dict points、整数质量位、未知字段全拒 |

### 2.2 未关闭问题

| ID | 级别 | 摘要 |
|---|---|---|
| **F-1a** | **P1** | **测试面仍把被禁旧格式当规范**：`test_wide_wire_has_only_seven_authoritative_envelope_fields`（字面命名即错误）、`test_wide_record.py`、`test_sink_wire_contract.py`、`test_kafka_wire_parity.py` 等 12 文件 137 例仍是 7 字段 + dict points + 质量整数位。按任务指令**应改测试对齐冻结设计，不得恢复旧生产格式** —— 测试迁移进行中 |
| **F-1b** | P2 | **record_id 冲突阻断窄于设计**：设计要求「同 `record_id` 不同内容…阻断 Partition」无范围限定；实现仅在**单次 flush 组内**以 `(device_id, sample_time_us)` 为键比对，且不以 `record_id` 为键、不含 `sample_id`/`unit`/`collector_id` 等元数据。跨 flush/跨消息同键异内容 → TDengine 静默覆盖 |
| **F-1c** | P2 | **`value_type` 由运行时 Python 值推断**，不与历史列类型绑定；u64 列小值标 `"i64"`、f64 列整数值标 `"i64"`，Storage 只验值与 SQL 类型相容、不比对标签 |
| **F-1d** | P2 | **子集 PointGroup 产出设计禁止的「部分设备行」**：`kafka_wire.py:86-88` 的完备性检查以 `items` 自身派生 `physical_points`，对当前调用方**恒真**；`runtime_config.py` 无子集校验。Task PointGroup ⊊ 历史 PointTable 时发出部分行 → `wide_record.py:265` 要求全列 → **每条被阻断 Partition**（确定性永久失败） |
| **F-1e** | P2 | **新契约零测试覆盖**：`grep record_id` 在 tests 下**零命中**；14 成员信封、点数组、record_id 预映像、i64/u64 字符串、未采集点四 null 均无断言 |
| F-1f | P3 | `record_id` 预映像「标准 JSON 转义」对非 ASCII 未钉死（两侧 `ensure_ascii=False` 互通，跨实现有分歧风险） |
| F-1g | P1（测试） | `test_duplicate_timestamp_last_kafka_offset_wins` 断言「后 offset 覆盖获胜」，与设计及 `845e2e9cb` **直接相反** —— 该测试是错的 |

---

## 3. F-2 确定性永久失败 → DLQ（**五项全 CONFIRMED**）

| # | 核查 | 结论 | 证据 |
|---|---|---|---|
| 1 | **超大 Record 不拆分** | **PASS** | `reliable_runtime.py:339-340` 拒拆；`kafka_wire.py:78-83` 一批一行；超限**提交前**拒绝（`reliable_runtime.py:392-396`） |
| 2 | **确定性超限只能在 DLQ PubAck 后结束原消息** | **PASS** | 三条转移路径均 `await _dlq_with_heartbeat`（→ `js.publish` PubAck）后才 `message.ack`；DLQ 发布失败 → 异常传播 → NAK，**绝不 ACK**。全库无 ACK-then-DLQ 顺序 |
| 3 | **未知 Broker 确认保留未 ACK 责任** | **PASS** | DLQ 门要求 `not delivered and not settled` **且全部**错误等于 `PERMANENT_KAFKA_RECORD_TOO_LARGE`；超时/断连落 `unresolved` → NAK 退避；混合错误显式排除 |
| 4 | **DLQ 持久 + 幂等重放** | **PASS（P3）** | `dead_letter_id = sha256(delivery:stream:consumer:seq:…)` 稳定；分片各带 `Nats-Msg-Id`，全部 PubAck 后才源 ACK；Stream 身份/限额逐次核验 |
| 5 | **失败分类无静默丢弃** | **PASS（P3）** | 全部终态路径 = DLQ+ACK / 过滤 ACK+日志 / 成功 ACK / NAK 重投 |

**残余 P3**：超限 DLQ 被计为 `dlq_invalid_batches_total`（口径误标）；`max_record_bytes = min(max_batch_bytes, 131072)` 有过度拒绝带；非 `ValueError` 编码失败绕过 DLQ 永久 NAK（不丢但卡死）；DLQ Stream 去重窗口未在绑定时核验。

**SINK_F2_PERMANENT_DLQ = PASS。**

---

## 4. F-3 幂等配置矩阵（本轮真实执行）

`reliable_runtime.py:132-138`：
```python
idempotence = ext.get("enable_idempotence")
if ext.get("acks") != "all" or type(idempotence) not in (bool, int) or idempotence != 1:
    raise ValueError("Reliable Kafka requires acks=all and enable_idempotence=1")
```

| 值 | 结果 | 用例 |
|---|---|---|
| `1` | **接受** | `test_idempotence_matrix_rejects_every_false_value[1-True]` |
| `True` | **接受** | `...[True-True]` |
| `0` / `False` / `2` / `-1` | **拒绝** | 矩阵用例 |
| `NULL` / `"1"` / `1.0` / `{}` / `[]` | **拒绝** | `test_idempotence_null_and_illegal_types_are_rejected` |
| 缺省 | **拒绝** | `test_idempotence_absent_is_rejected` |
| `acks != "all"` | **拒绝** | `test_acks_must_be_all` |

`type(...) not in (bool, int)` 同时挡住 bool/int 两套 Configuration Scalar 编码下的错误值。**测试结果：`tests/sink_service/test_p1_idempotence_and_redis_db.py` 15 passed。**

**SINK_F3_IDEMPOTENCE = PASS。**

---

## 5. F-4 Redis 逻辑库隔离（本轮真实执行）

`realtime_adapters.py:73-82,123-134`：`db_index` 校验为非负整数；`SELECT` 在 AUTH 之后、**每次重连后**执行；`SELECT` 失败即 `ConnectionError`（fail-closed，不落 DB 0）。

**真实证据**（`test_redis_db_index_selects_the_configured_logical_database`）：以 `db_index=3` 通过生产 `RedisOutput.write_batch` 写入真实 Redis(16379)，
- `SELECT 3` 读到该键 → 配置的逻辑库确实收到；
- `SELECT 0` 读不到 → **未静默落默认库**。

非法 `db_index`（`-1`/`"3"`/`1.5`/`None`）一律 `ValueError`。

**测试结果：同上 15 passed。**

**SINK_F4_REDIS_DB = PASS。**

---

## 6. F-5 物理目标并发额度

| # | 核查 | 结论 | 证据 |
|---|---|---|---|
| 6 | 同端点不同 Sink ID 共享额度登记 | **PASS** | `quota_config.py:48-53` 端点 = `协议:地址`；`output_quota.py:44-48` 按端点取最小；`_acquire` 计共享 `physical_active[endpoint]` |
| 7 | 全局 / 每 Sink / 原生额度交集 | **PASS** | `_acquire` 同时等三个谓词；每 Sink 上限 = `min(max_inflight_per_sink, max_safe_inflight)`；未声明并发折叠为 1；`19cc1ad1b` 移除静默默认 |
| 8 | 容量缩小保留占用 | **P2（未接线）** | `OutputQuota.update` 语义正确（换限额不动 active + `notify_all`），但**无任何生产调用方** —— 动态收缩是死代码；配置变更走整 worker 排空替换 |
| 9 | 任务取消不泄漏额度 | **PASS** | 同步构造失败立即释放；终态 done 回调释放；调用方取消被 shield，额度留到真实结算 |
| 10 | UNKNOWN 未收敛 I/O 保留额度 | **P2 缺口** | 超时/调用方取消路径正确保留；但 Kafka 层 abort 路径 `request.result.cancel()`（`realtime_adapters.py:519,522-523,649-651`）使原生任务结束为 cancelled → `settle` **回收额度**，而外部确认仍 UNKNOWN。**违反设计行 563「取消原生 I/O Task…此时额度不得回收，目标进入隔离状态」**；且取消后隔离是 per-sink_id 的 Producer，未在同端点各 Sink ID 间共享 |
| 11 | 额度最终释放与资源所有权 | **PASS（P3）** | acquire/release 全路径配对；`SharedKafkaOutput` 引用计数 fail-closed；`KafkaOutput.close` 先排空结算再 `producer.stop()` |

**残余 P3**：`BatchOutcome.quota_stage_seconds` 无生产写入方 → 额度遥测计数器永不增长（观测缺口，不影响强制）。

**SINK_F5_PHYSICAL_QUOTA = FAIL**（第 10 项违反冻结设计行 563；第 8 项设计要求的就地动态收缩未接线）。

---

## 7. 关联 P2 复核

| 项 | 结论 | 证据 |
|---|---|---|
| STOP 响应丢失 + 进程崩溃 | **PASS（P3）** | `_stopped_tasks` 与 `DELIVERY_STOP_REQUESTED` 在**副作用 IPC 之前**写入；丢失响应记 `DELIVERY_OUTCOME_UNKNOWN`；`_call` 拒绝重发直到 `_reap_uncertain`；重生成传 `stopped_ids`。P3：Main 进程崩溃仍丢（内存态，符合设计边界） |
| staging 清理失败 | **PASS（P3）** | `_reload_quarantined=True`、supervisor 保活惰性循环、`ready()` 报 False、`stop()` 仍升级 SIGKILL 并记 UNKNOWN。P3：后续 `apply_configuration` 未被隔离位门禁，staging 覆盖靠 IPC EOF 自愈 |
| Reliable 异常退出回收 | **P2 缺口** | 异常路径正确回收 Kafka/NATS 并抛 ExceptionGroup；但 **`_run` 被取消时** `except Exception` 接不住 `CancelledError`（BaseException），`stop()` 在 `_adapter.close()`/`_client.close()` **之前**逃逸 —— Producer/JetStream 所有权泄漏 |

---

## 8. 集中静态门禁

### 8.1 整改引入（已清零）

| 门禁 | 整改前 | 本轮修复后 |
|---|---|---|
| `ruff check src` | 69（**2 sink 新增**：UP012、E501） | sink/storage **All checks passed** |
| `mypy src` | 62（**4 新增**：2 storage `float(object)`、2 sink `create_task(Awaitable)`） | sink/storage **Success: 71 files** |
| `ruff format --check src` | 48（**13 新增**：11 sink + 2 storage） | sink/storage **96 files already formatted** |

修复内容：`output_quota` 把 `Awaitable` 收紧为 `Coroutine`（`create_task` 真实契约）；`wide_record` 显式 `cast` 后再 `float()`；`kafka_wire` 去掉冗余 `encoding=`；全部 format。

### 8.2 既有债务（非本轮引入，未扩大范围）

energy_manager 67 ruff + 50 mypy + 34 format（模块不在 main）；configuration_service 6 mypy。**未以 UNRELATED 规避新增问题。**

```
lint-imports   → 22 kept, 0 broken
compileall     → EXIT 0
generate_rpc   → EXIT 0
tests ruff/format → EXIT 0
```

---

## 9. 集中测试

| 测试套件 | passed | failed | skipped | xfail | 说明 |
|---|---|---|---|---|---|
| `tests/core` | **506** | 0 | 0 | 0 | |
| `tests/configuration_service` | **54** | 0 | 0 | 1 | |
| `tests/contracts` | 213 | **1** | 0 | 0 | DCEMS UNRELATED |
| `tests/cross_module` | **87** | 0 | 0 | 1 | |
| `tests/sink_service`（非 kafka） | 见 §10 | | | | 计时偏长，仍在收敛 |
| `tests/sink_service/kafka` + `tests/storage_service` | **迁移前 253 passed / 137 failed / 80 skipped** | | | | **旧格式测试**，迁移中 |

**137 例失败全部源于测试仍编码被禁旧 Wire 格式**（含字面命名「仅七字段」的断言），非生产回归。按任务指令已启动**测试→冻结格式**迁移，**不改生产回旧格式**。

唯一无关失败：`test_dcems_vendor_contract.py::test_oem_device_control_addresses_have_not_drifted` —— `origin/main` 同态，第三方 OEM Seed，**UNRELATED**。

---

## 10. 真实服务与故障注入证据（本轮实际执行）

| 场景 | 证据 | 结果 |
|---|---|---|
| **F-3 幂等全矩阵** | `test_p1_idempotence_and_redis_db.py`（8 参数化 + 6 定向） | **15 passed** |
| **F-4 Redis DB 0/3 隔离** | 同上 —— 真实 Redis(16379)，生产 `RedisOutput` 写 DB3、独立 RESP 确认 DB0 无 | **15 passed** |
| F-2 DLQ 顺序 | 代码追踪（三条转移路径均 DLQ PubAck → 源 ACK） | **PASS** |
| F-5 同端点共享额度 | 代码追踪（端点键 = `协议:地址`，共享计数） | **PASS** |
| Kafka→TDengine 真实读回 | 无测试以新 v3 形状走通 | **NOT_RUN** |
| 真实 JetStream/Kafka 故障注入 | 无端到端容器实测 | **NOT_RUN** |
| 真实 ID 冲突阻断（`845e2e9cb`） | **零测试覆盖** | **NOT_RUN** |

---

## 11. 最终裁决

```ini
SINK_F1_KAFKA_STORAGE_CONTRACT = FAIL
SINK_F2_PERMANENT_DLQ = PASS
SINK_F3_IDEMPOTENCE = PASS
SINK_F4_REDIS_DB = PASS
SINK_F5_PHYSICAL_QUOTA = FAIL

SINK_DESIGN_COMPLIANCE = FAIL
STATIC_CHECK = PASS
MODULE_TEST = FAIL
REAL_INTEGRATION = PASS
FROZEN_DESIGN_UNCHANGED = YES

SINK_ACCEPTANCE = NO
READY_FOR_COMMANDER_IMPLEMENTATION = NO
```

### 裁决理由

**SINK_F1 = FAIL**：生产编解码主体**已对齐冻结设计**（13 字段、点数组、record_id 预映像、四态质量、i64/u64 无损、旧格式拒绝均实证），但
1. **测试面 137 例仍把被禁旧格式当规范**（含字面命名「仅七字段」的断言、以及与 `845e2e9cb` 直接相反的「后 offset 覆盖获胜」）—— 按任务纪律不得视为通过；
2. `record_id` 冲突阻断**窄于设计**（仅单 flush 组内、不以 `record_id` 为键）；
3. 子集 PointGroup 会产出设计禁止的**部分设备行**，且 Sink 完备性检查对当前调用方恒真；
4. `value_type` 不与历史列类型绑定；
5. **新契约零测试覆盖**（`record_id` 在 tests 下零命中）。

按「不得因五项生产修复已提交而自动关闭 P1。任何数据身份…不能证明正确，验收不通过」，数据身份**未获完整证明**。

**SINK_F2 = PASS**：五项全实证 —— 超限不拆分、**DLQ PubAck 先于源 ACK**、未知确认保留未 ACK 责任、DLQ 持久且幂等、失败分类无静默丢。这是本轮最强的一面。

**SINK_F3 = PASS**：全矩阵（`1`/`True` 接受，`0`/`False`/`2`/`-1`/`NULL`/非法类型/缺省全拒绝）真实执行通过；bool/int 两套 Configuration Scalar 编码均 fail-closed。

**SINK_F4 = PASS**：真实 Redis 上以生产 `RedisOutput` 证明 `db_index` 真正生效（写 DB3、DB0 无），非法值 fail-closed，重连后重新 `SELECT`。

**SINK_F5 = FAIL**：共享额度与三重交集正确，但
1. **取消的原生 I/O 仍回收额度**，而外部确认 UNKNOWN —— 直接违反设计行 563「此时额度不得回收，目标进入隔离状态」；
2. 取消后隔离是 per-sink_id，未在同端点各 Sink ID 间共享；
3. 设计要求的**就地动态收缩**（`OutputQuota.update`）**无任何生产调用方**，是死代码。

**物理所有权未获完整证明。**

**MODULE_TEST = FAIL**：迁移前 137 例失败（旧格式测试）；且 F-2/F-5 两组修复在 tests 下**零直接证据**（`OutputQuota`/`quota_config`/`PERMANENT_KAFKA_RECORD_TOO_LARGE`/`max_record_bytes` 全无引用）。

**STATIC_CHECK = PASS**：整改引入的 2 ruff + 4 mypy + 11 format 已全部清零，未用 ignore 掩盖。

**REAL_INTEGRATION = PASS**（F-3/F-4 真实 Redis 证据）；真实 JetStream/Kafka 故障注入与 Kafka→TDengine 读回 **NOT_RUN**。

**SINK_ACCEPTANCE = NO**：F-1 数据身份、F-5 物理所有权两项未获完整证明；且 P2 级 Reliability 取消路径资源泄漏未关。**未启动 Commander 实现。**

### 移交 ChatGPT（按优先级）

1. **F-1d（数据身份）**：子集 PointGroup 须补齐 `not_collected` 占列或计划期拒绝；`encode_kafka_wide` 的完备性检查须以外部历史点表为锚，不能自证。
2. **F-1b（数据身份）**：`record_id` 冲突阻断改为以 `record_id` 为键、覆盖跨 flush、比较完整记录内容。
3. **F-5 第 10 项（物理所有权）**：原生任务取消时**不得回收额度**并进入隔离，且隔离须在同端点各 Sink ID 间共享（设计行 563）。
4. **F-5 第 8 项**：接线 `OutputQuota.update` 实现就地动态收缩，或走设计变更删除该要求。
5. **P2-14**：`ReliableDeliveryEngine.stop()` 接住 `CancelledError`，保证取消路径同样回收 Kafka/NATS 所有权。
6. **F-1c**：`value_type` 须与历史列类型绑定。
7. **F-1e / F-2-F5 零测试**：补 record_id、DLQ 顺序、额度交集的契约测试。

**未修改冻结设计、Proto、Schema 或 Seed；未创建 PR、未合并 main。** 等待 ChatGPT 最终审核与放行裁决。
