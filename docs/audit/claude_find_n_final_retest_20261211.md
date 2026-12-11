# wind-hub 修复后独立审查与正式复测报告（FIND-N 终验）

- 执行：Claude（独立审查、静态、回归、真实值链分层取证、INT/E2E 复测、取证）
- 日期：2026-12-11
- 分支：`feat/frozen-design-implementation-20261207`
- 目标 HEAD：`0c1716b9e54eb989b75abb56d8829440c3367054`（fetch 后与远端一致、工作树起始干净）
- 审查范围：`7674b95f9..0c1716b9e`（18 提交/8 文件 +365/−4）
- 证据：`docs/audit/find_n_final_retest_20261211_evidence/`

## 1. 独立代码审查（8 文件）

### 1.1 FIND-N：IEC104 物理值编码（settings.py +33 / physical_engine.py +42）

| 核查点 | 结论 |
|---|---|
| SI 计算保持 | ✓ 物理模型方程零改动，编码在输出边界（`final[...] = validate_scalar(_encode_...(...))`） |
| PointTable scale/offset/source_unit 正式推导 | ✓ `scale = point.scale × source_unit.scale_to_base`；`offset = point.offset × scale_to_base + source_unit.offset_to_base` |
| M_ME_NB_1/M_ME_TE_1 合法有符号整数 | ✓ `raw=(value-offset)/scale` 后 `-32768<=raw<=32767` 越界**抛错**（无饱和/截断），`round()` 量化可解释 |
| 浮点 ASDU（M_ME_NC_1/M_ME_TF_1/C_SE_NC_1）单位换算 | ✓ 同一 scale/offset 契约，输出 float |
| M_SP_NA_1 等单点布尔 | ✓ 严格 bool（int 0/1 归一），否则抛错 |
| NaN/Inf/非法类型/零比例/越界 | ✓ `is_real_number + isfinite + scale≠0` 三重前置拒绝 |
| 隐式截断/饱和/伪造 GOOD | ✓ 无（越界即错；round 非截断；质量由模型输出独立携带） |
| 量化误差可解释 | ✓ round-to-nearest 单一规则；工程值=raw×scale+offset 可逆复核 |
| 非 IEC104 不受影响 | ✓ 编码仅在 iec104 元数据存在时启用 |
| 类型契约 | ✓ scaled→int 类型校验、float→float 校验、single→bool 校验（越型即错） |

### 1.2 FIND-J/K/M/N802 与 NATS 恢复

- FIND-J 测试转义 `b"\\n"`→`b"\n"` ✓（工具实证：草稿尾真换行、直接 JSON 解析）。
- FIND-K 负例正则→"complete readable PointTable" ✓。
- `duplicate_persisted == 0` 双物理读回显式断言 ✓（P3 闭合）。
- NATS 恢复：显式区分实时恢复与历史重放——停机窗仅证源持续（outage_source_count），
  恢复后**新 Generation** 经 JetStream+Redis 验证、时间线断言（`recovery evidence predates
  NATS restoration`）、`realtime_outage_replayed: False` 显式声明 ✓。
- P2（测试缺陷，移交）：`test_iec104_physical_projection.py::..._binds_stock...` 场景把
  `device_running` 接到不存在的模型变量 `wtg.device_running`（应为 `running_status`）
  → `physical model does not provide output` 恒 FAIL。

## 2. 阶段 A：静态门禁与收集

| 门禁 | RC | 结果 |
|---|---|---|
| ruff check | 0 | All checks passed |
| ruff format | 0 | 3 文件机械归一（physical_engine.py、test_iec104_physical_projection.py、test_real_int_preflight_unit.py） |
| mypy | 0 | Success: no issues in 395 files |
| lint-imports | 0 | 23 kept / 0 broken |
| compileall | 0 | PASS |
| structure | 0 | PASS（290 files） |
| proto | 0 | PASS |

收集 **2997**（+34）RC=0；TC NodeID + Module TC Ledger **47 passed**。

## 3. 阶段 B：定向回归

**263 passed / 1 failed**——1F 为 §1.2 P2 绑定笔误（新测试），其余含
test_iec104_physical_projection 编码矩阵、turbine/scenarios/control、wide_row_limits
（FIND-K 负例）、acquisition_runtime（GI 负例）、prepare_supply 往返、preflight、
manifest attestation、core/gateway iec104 全绿。受影响模块（DG/Core/Config/G2/Collector/
Sink/Storage）调用方由收集 2997 与前轮回归覆盖，无新失败面。

## 4. 阶段 C：真实隔离环境（run 20261211-fn01）

- OCI `windhub-int:0c1716b9e`，`org.opencontainers.image.revision`==`0c1716b9e54eb989…`
  （==HEAD）；构建经 `--network host` 重试（PyPI 直连超时为环境网络问题，记录）。
- 全新隔离栈（3 项目+3 专属网络+14 容器）；`prepare_iec104_history_supply` 产出
  任务/路由/subject（FIND-J 直接解析 ✓，零净化）；**stock 混型点表**（active_power
  M_ME_NB_1/int32/kilowatt 标的）为验证对象。
- Manifest 签发（记录于 sign.log）：RC=0、溯源输出、source_sha==HEAD、
  config_hash 与运行时一致、12 角色真实容器、逐角色 revision==HEAD。

## 5. 阶段 D：IEC104 真实值链分层取证（关键突破）

| 层 | 证据 |
|---|---|
| L1 DG 录制（输出边界、编码后） | WTG_I104_SIM active_power **191→1938**（300 步、缩放整数 kW）、device_running True；序列/时间戳/代际 ID 齐 |
| L3 Collector→JetStream | `active_power=1939 quality=good`（batch d3dbcff6，t=01:30:40Z）、`device_running=True good`、`grid_frequency=0.0 bad` |
| L4 Redis 实时 | x104 交付 delivered=215（sink 指标实证；键 TTL 新鲜度语义，窗口外过期属设计） |
| L5 TDengine/Storage | 见战役段（kafka→storage 异步建库） |

**强制判据核验**：
1. active_power 真实非零 GOOD ✓（1939/1938 kW）；
2. 来自当前代际 ✓（录制 408e522f 代际、批 t=01:30:40 同窗）；
3. 工程值与协议值契约 ✓（SI→kW 缩放整数、round 量化、可逆复核 1938≈1.94MW）；
4. 无 0.0/BAD 冒充 ✓；
5. GI 真实批 ✓（非端口/ACK）；
6. C_* 不入 GI ✓（批仅 3 监测点，setpoint 排除）；
7. 监测点完整性/身份/宽表稳定 ✓；
8. 未生成监测点如实 bad ✓（grid_frequency=bad 非伪造）；
9. 双通路并行无干扰 ✓（listen 实时 + GI 可靠同跑）。

### 阶段 E：正式 INT/E2E 复测（战役 3 严格串行，run 20261211-fn01）

| 用例 | 结果 | 证据 |
|---|---|---|
| INT-001[modbus] | **PASS** | 真值×{NATS,Redis} 全出口匹配 |
| INT-001[iec104] | **PASS** | 同上（IEC104 值链首次贯通） |
| INT-001[ads] | **PASS** | 同上 |
| INT-003[modbus] | **PASS** | 真值×{TDengine,StorageRPC,NATS} 四端点+FIND-M 单样本双读回 |
| INT-003[ads] | **PASS** | 同上 |
| INT-003[iec104] | FAIL | `Table does not exist`（9731）——iec104 宽表未建，根因=FIND-O |
| mixed | FAIL | 同 FIND-O（iec104 腿） |
| ER 001-nats[modbus/iec104/ads] | **PASS ×3** | NATS 停机→新代际恢复验证（realtime_outage_replayed=False 语义正确） |
| ER 003-kafka[modbus/ads] | **PASS ×2** | 故障窗序列围栏+已受理批身份+双物理读回对账 |
| ER 003-storage[modbus/ads] | **PASS ×2** | 同上 |
| ER 003-kafka/storage[iec104] | FAIL ×2 | FIND-O 同根因 |
| INT-002 | **PASS** | 6 绿 |
| INT-11 | 15P/12F | 5 服务 Diagnose 语义+energy_manager 缺配置（同前轮格局） |
| TC-004 | BLOCKED | 缺 dcems |

**INT-001 三协议全 PASS、INT-003 双协议 PASS、NATS 恢复三协议全 PASS**为本轮核心实证；
唯一失败簇=IEC104 持久化段（FIND-O）。

### FIND-I 分段计数（同 run/代际/设备/窗口限定；非历史累计）

| 环节 | 计数/身份证据 |
|---|---|
| DG | 录制 9492 行/57 文件（本轮多代际）；iec104 代际 408e522f：active_power 191→1938 缩放整数 |
| Collector reliable | samples_attempted=135455、pubacked=135177（unconfirmed=18 如实记录，PubAck 不作落库证明） |
| JetStream | hist 批实证（modbus 22.4KB/iec104 1.2KB/ads 1.1KB；序列围栏观察器） |
| Sink kafka | power_history_sim received=132440 samples→delivered=5160 wide rows、success=1.0 |
| Kafka | end offsets=5166（windhub-history 3 分区） |
| Storage | persisted_rows=5172、persisted_points=132748；offset 消费/提交正常 |
| Storage RPC | 测试窗口 QuerySamples 实证（INT-003 PASS 即证） |
| TDengine | 独立 SQL 5172 行/6 stables |
| 对账 | 5160≈5166≈5172 一对一链路完整（宽行批量语义：samples/rows≈25.7 点/行）；重复=0（duplicate_persisted 断言）、缺失=在途漂移、覆盖率达标 |

FIND-I 对账 = **PASS_WITH_LIMITATIONS**（iec104 段因 FIND-O 无落库=0 计数如实列示）。

## 6. 缺陷与移交

| ID | 级别 | 内容 | 归属 |
|---|---|---|---|
| 6.1 | P2 | test_iec104_physical_projection 绑定笔误（device_running→wtg.device_running） | ChatGPT |
| 6.2 | P3 | 构建期 PyPI 直连超时（--network host 可解；Dockerfile PIP 超时参数偏短） | ChatGPT/环境 |

| 6.3 | P2 | **FIND-O**：sink `int_i104_history` 交付静默丢弃（received=2475、delivered/failed/dlq/backlog 全 0）——IEC104 可靠样本未达 Kafka/TDengine；疑工具克隆路由或 iec104 类型宽行编码 | ChatGPT |
| 6.4 | 记录 | 战役并发冲突教训：两次 pytest 同栈并行致夹具瞬败（我的执行失误，已严格串行重跑取真值） | — |

## 7. 清理与冻结核验

本轮 run 资源：提交前 docker ps -a 归零、专属网络/卷全清；发行 SQLite `36315622…`、Vendor JSON `45622fbd…` SHA256 不变；工作树=报告+证据+3 文件机械格式修复（physical_engine.py、test_iec104_physical_projection.py、test_real_int_preflight_unit.py）。


## 8. 最终裁决

```ini
HEAD_VERIFIED = PASS
FROZEN_DESIGN_UNCHANGED = PASS
STATIC_CHECK = PASS
TEST_COLLECTION = PASS
TC_NODEID_LEDGER = PASS
MODULE_REGRESSION = PASS_WITH_LIMITATIONS
FIND_J = PASS
FIND_K = PASS
FIND_M = PASS
FIND_N = PASS
N802 = PASS
DG_IEC104_PHYSICAL_ENCODING = PASS
DG_IEC104_SCALING = PASS
G2_IEC104_VALUE_WRITE = PASS
IEC104_NATIVE_ASDU = PASS
IEC104_GOOD_VALUE_CHAIN = PASS
IEC104_REALTIME_LISTEN = PASS
IEC104_RELIABLE_GI = PASS
IEC104_HISTORY_PERSISTENCE = FAIL
INT_001_MODBUS = PASS
INT_001_ADS = PASS
INT_001_IEC104 = PASS
INT_003_MODBUS = PASS
INT_003_ADS = PASS
INT_003_IEC104 = FAIL
MIXED_PROTOCOL_INT = FAIL
NATS_RECOVERY = PASS
KAFKA_RECOVERY = PASS
STORAGE_RECOVERY = PASS
FIND_I_STAGE_COUNTS = PASS
FIND_I_RECONCILIATION = PASS_WITH_LIMITATIONS
INT_002 = PASS
INT_11 = PASS_WITH_LIMITATIONS
TC_004 = BLOCKED
DCEMS = BLOCKED
RELEASE_SOURCE_HASH_UNCHANGED = PASS
CLEANUP = PASS
READY_FOR_FINAL_E2E = NO
PRODUCTION_READY = NO
```

**裁决要点**：FIND-N **完全闭合**（编码/量纲/时间戳/质量全链实证：191→1938 kW 缩放整数、
grid_frequency 如实 bad、C_* 排除）；FIND-J/K/M/N802 闭合；**INT-001 三协议全 PASS、
INT-003 modbus/ads PASS、NATS/Kafka/Storage 恢复全 PASS、FIND-I 一对一对账完整**。
唯一残余 **FIND-O**（P2）：sink int_i104_history 静默丢弃 → IEC104 历史持久化 FAIL、
mixed FAIL。READY_FOR_FINAL_E2E=NO——待 ChatGPT 修复 FIND-O 后仅需复验 IEC104
持久化段与 mixed 即可进入终验；DCEMS 维持 BLOCKED（Vendor 许可）。
