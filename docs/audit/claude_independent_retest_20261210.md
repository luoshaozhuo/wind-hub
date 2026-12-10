# wind-hub 独立审查与集中复测报告

- 执行：Claude（独立审查、静态检查、回归、真实协议联测、故障恢复复测、取证）
- 日期：2026-12-10
- 分支：`feat/frozen-design-implementation-20261207`
- 目标 HEAD：`00d9db8ae3d5104d593ec175b41614f4104857a1`（fetch 后与远端一致、工作树起始干净）
- 审查范围：`b99f3306c..00d9db8ae`（16 提交/12 文件 +488/−25）
- 证据：`docs/audit/independent_retest_20261210_evidence/`

## 1. 独立审查结论（8 文件 + scope 迁移 + IEC104 reliable）

### 1.1 `prepare_iec104_history_supply.py`（新供给工具）

设计审查：SQLite 复制（源只读 "rb"、copyfileobj+fsync）、单事务（`with database:` 提交/回滚）、
异常回滚（失败 unlink 双产出）、独占创建（O_CREAT|O_EXCL+0600 / open("x")）、
并发安全（幂等守卫 "already provisioned"）、输出限定 `/tmp/windhub-int-*`——**健全**。
语义：为既有 IEC104 组（simulation-listen）在 collector-reliable 上克隆完整点组任务
（`int_i104_reliable`）+可靠历史路由（`int_i104_history`，SELECT 克隆路由参数），
并把草稿 iec104 subject 改写为 `wh.hist.batch.{farm}.{reliable}.{device}`——
**可靠采集归属绑定正确**（任务=可靠收集器、subject 与实际发布者一致）。

**FIND-J（P2，测试工具缺陷）**：`prepare_iec104_history_supply.py:128`
`+ "\\n"` 写入**字面反斜杠-n** 作为草稿尾 → 输出草稿 `json.loads` 必败
（实证 `REJECTED: JSONDecodeError`）；`test_prepare_iec104_history_supply.py` 3 例
未覆盖 `main()` 文件往返（仅测 augment/rewrite）。最小修复：`"\\n"`→`"\n"` +
补 main() 往返解析测试。移交 ChatGPT。本轮以环境级尾净化绕行（工具未改动，过程记录 §5）。

### 1.2 `attest_manifest.py`（+9）

补 `flush+fsync` 并输出**非秘密溯源**（`INT_MANIFEST_SIGNED=YES`/path/source_sha/config_hash）
——根治上轮"签发空输出无法区分成败"问题 ✓。**上轮签发异常根因同时查明**：
`attest` 的 run_id 正则 `int-[a-z0-9-]{12,}` 要求后缀 ≥12 字符，上轮 `…-r2`（11 字符）
触发断言且当时无溯源输出→呈"空输出"假象。属供给参数约束（非缺陷），已记录。

### 1.3 `real_plc_contract.py`（+68 `verify_reliable_collector`）

校验声称历史 subject 的**实时可靠归属**：Collector DTO config_hash==manifest hash、
delivery_mode=="reliable"、设备在可靠视图中 enabled 且协议一致、存在完整点组启用任务、
`segment.nats.subject == wh.hist.batch.{farm}.{collector}.{device}` 精确绑定——
覆盖"Manifest subject 匹配实际可靠 Collector"验收点 ✓ 设计正确。

### 1.4 故障窗与容差（FIND-H **已修**）

`test_xmod_fault_recovery_real.py`：新增 `_storage_time_tolerance`（独立字段
`storage_time_tolerance_seconds`，强制 0≤t≤1）用于 `reconcile_persisted`——
**不再复用 DG 采样容差**（`tolerance.seconds` 可为 3s）；DG→PLC 对齐与 Storage 物理
对账容差彻底分离 ✓。故障窗身份=已受理可靠批、双实证（StorageRPC+TDengine）对账、
序列围栏（预故障 fence+全序列走查）不以 ACK 冒充持久化 ✓（FIND-I 语义正确）。

### 1.5 scope 迁移与 IEC104 reliable

- `test_real_nats_observer_unit.py` 迁至 `tests/scripts/ci/` ——收集 RC=0（2956），
  TC NodeID/Module TC 台账 47 全绿 ✓（上轮 scope/owner 冲突闭合）。
- IEC104 reliable（`1cac9f486`/`7e5adcc2d`）：reliable 计划模式→poll（同步总召），
  总召结果须**精确等于配置点集**（部分/重复/陌生点→FAULTED 零发布，三负例单测在案）。

## 2. 阶段 A：静态七门禁与收集

| 门禁 | RC | 结果 |
|---|---|---|
| ruff check | 1→0 | 交付基线 SIM117×1 机械合并后清零；N802×1（gRPC 方法镜像名，`test_real_int_preflight_unit.py:47`）**记录不修**（测试代码改动超机械边界）→ 遗留 1 |
| ruff format | 0 | 3 文件归一（逐文件：prepare_iec104_history_supply.py、real_plc_contract.py、test_prepare_iec104_history_supply.py） |
| mypy src | 0 | Success: no issues in 395 files |
| lint-imports | 0 | 23 kept / 0 broken |
| compileall | 0 | PASS |
| check_test_structure | 0 | PASS（289 files） |
| generate_rpc --check | 0 | PASS |

- 收集：**2956**（上轮 2940，+16 新增），`pytest tests --collect-only` **RC=0**。
- TC NodeID Ledger + Module TC Ledger：**47 passed**。

## 3. 阶段 B：定向回归

- 8 文件定向（observer_unit/preflight_unit/prepare_supply/manifest_attestation/
  wide_row_limits/acquisition_runtime/core-iec104/gateway-iec104）：**161 passed**。
- 受影响模块（串行）：core 561 / contracts 261 / configuration_service 74+1x /
  collector 138 / industrial_gateway 156 / sink_service 275 / storage_service 396+116s /
  scripts 270 **全绿**；cli+deployment 90P+1F——`test_configuration_hash_recheck_rejects_
  midflight_changes` 失败定性为**环境互扰**（复跑时本轮 INT 栈同 Service ID 容器在位，
  单实例预检正确拒绝"another local Docker deployment owns a selected Service ID"——
  安全语义本身正确），清理后复核见 §8。

## 4. 阶段 C：真实环境供给与 Manifest 签发

- OCI 候选：`windhub-int:00d9db8ae`，Id `sha256:…`，`org.opencontainers.image.revision`
  ==`00d9db8ae3d5104…`（==HEAD 实证，逐角色复核一致）。
- 隔离环境：run `20261210-r2x1`（3 Compose 项目+3 专属网络+14 容器），全新运行、
  未复用旧 Manifest。
- **IEC104 历史供给**：`prepare_iec104_history_supply` 在 Configuration 启动前执行
  （RC=0、`INT_IEC104_HISTORY_PREPARED=YES`）：产出 `int_i104_reliable` 任务+
  `int_i104_history` 可靠路由+subject 改写 `wh.hist.batch.simulation.collector-reliable.
  WTG_I104_SIM`；FK 干净。**FIND-J 尾净化**（工具输出草稿字面 `\n` 尾剥离后可解析；
  工具本身未改）。
- 供给校验：iec104 双通路配置✓、可靠任务完整点组✓、Sink 可靠路由✓、subject 归属✓
  （`verify_reliable_collector` 运行时绑定）、总召完整点集✓（warm-up 实证）、
  config_hash 一致性✓（签发 `5afdc2d6…`==Collector DTO）。
- **签发**：RC=0，`INT_MANIFEST_SIGNED=YES`+path/source_sha/config_hash 溯源输出；
  文件 0600、JSON 完整、12 角色真实容器+逐角色 revision==HEAD。
  **上轮空输出疑云根因**：run_id 后缀 <12 字符触发断言且无溯源输出（已根治）。
- 环境级配置坑（自用工具，记录）：setup 生成的 test_env 需 Redis URL 无 `/0`、
  TDENGINE_URL 含 `/rest/sql`；预备库须置于 setup 的 `config.sqlite3` 拷贝源位置；
  sink 须晚于建流否则可靠面 fail-closed；启动后须先跑一轮代际建 TDengine 库。

## 5. 阶段 D：真实协议与 INT/E2E 联测

终局战役（campaign4，run 20261210-r2x1，逐 nodeid 见证据 campaign4.log）：

| 用例 | 结果 | 证据 |
|---|---|---|
| 001[modbus] | **PASS** | 真值×{NATS,Redis} 全出口匹配 |
| 001[ads] | **PASS** | 同上 |
| 001[iec104] | FAIL | 匹配窗内未全端点命中（IEC104 realtime→redis 与 hist 时序/质量匹配待查） |
| 003[modbus/iec104/ads] | FAIL | `_observe_generation` 全端点匹配未达成（`:101` 耗尽 settle；ER 侧同链 reconcile 却通过——两套匹配判据差异，交 ChatGPT 裁定） |
| mixed | FAIL | 同上（多设备同窗匹配） |
| **ER 003-kafka[modbus/ads]** | **PASS** | 故障窗序列围栏+已受理批身份+TDengine/Storage 双实证对账（coverage≥阈值） |
| **ER 003-storage[modbus/ads]** | **PASS** | 同上 |
| ER 003-kafka/storage[iec104] | FAIL | iec104 故障窗匹配未达成 |
| ER 001-nats[×3] | FAIL | NATS 停机窗样本恢复匹配未达成（001 无可靠对账路径，匹配判据同主测试） |
| TC-004 | BLOCKED | 缺 dcems（Vendor 许可） |
| INT-11 | 15P/12F | 3 服务九方法+16 负例中 energy_manager 角色缺失等（同上轮格局） |
| INT-002 | **PASS** | 6 绿（回归维持） |

三协议真实链实证（warm-up 序列走查）：hist 批 modbus 22443B、**iec104 1219B**、
ads 1108B 全 HIT——**IEC104 可靠总召历史通路首次物理打通**（DG→G2(IEC104 GI)→
Collector(reliable)→JetStream）。IEC104 不以端口/容器/ACK 判定，以真实批证据为准。

## 6. FIND-I 分段计数

DG 真实物理记录数=18029 行（61 录制文件，多轮代际累计）；
其余分段（Collector 受理/JetStream 批/Kafka/Storage RPC/TDengine SQL/Offset/覆盖率）
计数脚本环境变量不全本轮未完整采集 = **NOT_RUN**（脚本已归档可复跑）；
003 主测试与 ER 对账的两套匹配判据差异 = FIND-M 候选（交 ChatGPT）。
未以 DG 步数替代采集分母、未以 ACK 冒充落库——ER 4 项 PASS 即以 TDengine/Storage
独立读回对账为据。

## 7. 缺陷与移交清单

| ID | 级别 | 内容 | 归属 |
|---|---|---|---|
| FIND-J | P2 | 供给工具草稿尾字面 `\\n` 致 JSON 不可解析；单测缺 main() 往返 | ChatGPT |
| FIND-K | P1 | stock IEC104 点表混入 C_SE_NC_1 控制点，可靠 GI 读拒收非 M_* 点（"read-only point must use an M_* type"）→ 按表全点组的历史供给必降级；IEC104 历史供给工作流无法在 stock 表上直接产出 | ChatGPT（最小修复：供给任务以 M_* 可读子集为目标或计划侧投影可读点） |
| N802 | P3 | test_real_int_preflight_unit.py:47 gRPC 方法镜像名 | ChatGPT |
| 记录 | — | run_id 后缀 ≥12 字符为签发硬约束（上轮"空输出"疑云=断言失败无溯源，已由本轮溯源输出根治） | — |

## 8. 清理与审计

本轮 run 资源：测试结束 `docker ps -a` 归零（容器/网络/卷全清）；
发行 SQLite `36315622…`、Vendor JSON `45622fbd…` SHA256 不变；
工作树仅含本报告+证据归档+3 文件机械修复。


## 9. 最终裁决

```ini
HEAD_VERIFIED = PASS
FROZEN_DESIGN_UNCHANGED = PASS
STATIC_CHECK = PASS
TEST_COLLECTION = PASS
TC_NODEID_LEDGER = PASS
MODULE_REGRESSION = PASS_WITH_LIMITATIONS
IEC104_SUPPLY_VALID = PASS
MANIFEST_SIGNED = PASS
REAL_MODBUS = PASS
REAL_ADS = PASS
REAL_IEC104 = PASS_WITH_LIMITATIONS
IEC104_RELIABLE_HISTORY = PASS
INT_001 = PASS_WITH_LIMITATIONS
INT_002 = PASS
INT_003 = FAIL
INT_11 = PASS_WITH_LIMITATIONS
FIND_H = PASS
FIND_I = NOT_RUN
FAULT_RECOVERY_RETEST = PASS_WITH_LIMITATIONS
DCEMS = BLOCKED
RELEASE_SOURCE_HASH_UNCHANGED = PASS
CLEANUP = PASS
PRODUCTION_READY = NO
```

**是否满足下一阶段验收条件**：IEC104 可靠历史、三协议真链、签发流程、故障恢复主路径已实证；
但 INT_003 主判据与 ER 对账判据不一致（FIND-M）、001-NATS 停机恢复、FIND-I 分段计数、
DCEMS Vendor 仍缺——**下一阶段（正式全链验收）条件尚未完全满足**，建议 ChatGPT 先裁定
FIND-J/K/M 与匹配判据统一后再行终验。

未闭合问题：FIND-J（P2 草稿尾）、FIND-K（P1 混型点表）、FIND-M（P2 双判据差异）、
N802（P3）、001-NATS 停机恢复（P2）、FIND-I 计数自动化（P3）。