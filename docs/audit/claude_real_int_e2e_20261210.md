# wind-hub 真实 INT/E2E 集中集成测试报告

- 执行：Claude（环境预检、构建部署、Manifest 签发、真实 INT 测试、故障注入、证据与清理）
- 日期：2026-12-10
- 分支：`feat/frozen-design-implementation-20261207`
- 起始 HEAD：`0ca60ed44ed409353fc5e39c8a1d48d89dca6595`（fetch 后与远端一致、工作树干净）
- 证据：`docs/audit/real_int_e2e_20261210_evidence/`（运行时证据汇总、终局战役日志、
  manifest 签发件、供给/发现/构建脚本、TDengine SQL）

```ini
SOURCE_SHA_VERIFIED = YES
OCI_CANDIDATE_BUILD = YES
ISOLATED_STACK_READY = YES
CONFIGURATION_READY = YES
REAL_PLC_PROTOCOLS = PASS_WITH_LIMITATIONS
INT_MANIFEST_SIGNED = YES
INT_001 = PASS_WITH_LIMITATIONS
INT_002 = PASS
INT_003 = PASS_WITH_LIMITATIONS
INT_004 = BLOCKED
INT_11 = PASS_WITH_LIMITATIONS
DATA_CHAIN_E2E = PASS_WITH_LIMITATIONS
ENERGY_MANAGER_E2E = BLOCKED
DCEMS_E2E = BLOCKED
D12_MANIFEST_SIGNED = NO
REAL_E2E = BLOCKED
DATA_INTEGRITY = PASS_WITH_LIMITATIONS
FAULT_RECOVERY = FAIL
TEST_RESOURCE_CLEANUP = YES
SYSTEM_P0_CLOSED = NO
READY_FOR_FULL_E2E = NO
PRODUCTION_READY = NO
```

**里程碑（首次达成）**：项目历史首份真实 INT Manifest 签发；INT-001/003 在
modbus、ads 两个真实协议上端到端通过（真值×NATS/Redis/TDengine/Storage 四出口
交叉匹配）；INT-11 三服务九方法全序列真实通过。

---

## 1. 环境预检与 OCI 构建

- `scripts/dev.py env` PASS；HEAD==远端 `0ca60ed44`、工作树干净。
- Docker 29.2.1/Compose v5.0.2；镜像 kafka3.9.1/nats2.10/redis7/tdengine3.3.6.13 在位。
- OCI 候选：`windhub-int:0ca60ed44ed4`
  （Id `sha256:df44330b…`，`org.opencontainers.image.revision`==HEAD 实证；
  `build_candidate` 内置 900s 超时不足——转等价手工 `docker build` 同参数续建，工具超时 P3）。
- 隔离供给：3 个 Compose 项目 + 3 条 run 专属网络（device_field 以 bridge 顶替 macvlan），
  14 容器（configuration/nats/kafka/redis/tdengine/DG/G1/G2/collector×2/sink/storage/commander/EM）。

## 2. 配置供给与发现（测试副本，冻结源零改动）

- 发行源 `deploy/windhub_configuration.sqlite3`（`36315622…`）与 DCEMS JSON（`45622fbd…`）
  SHA256 全程不变；副本经 `rehearse_configuration_schema` 迁移 2.1.0（Configuration 硬性要求）。
- 三协议 G2 供给：WTG_SIM01(modbus:15321)/WTG_I104_SIM(iec104:2404)/WTG_ADS_SIM(ads:48898)，
  DG 三场景、G2 三协议服务端、Collector 双通道、NATS WH_HISTORY/WH_DLQ（DLQ max_age
  须精确 2592000）、Kafka windhub-history 预建。
- 运行时发现：TDengine 库 `wh_simulation_f1f604fc141a8b4c` 6 supertable、
  891+ 行真实功率值（1,979,334.5W）、质量位图 0x55=good（2bit/点、qindex=57）、
  Redis 键 `windhub:simulation:collector-realtime:<device>:<point>`（TTL 新鲜度语义）、
  NATS hist 批 modbus 22433B/ads 1110B、Sink Common RPC 指标 23778 次交付成功率 1.0。

## 3. INT Manifest 签发（只读、一次性、0600）

`python -m tests.cross_module.attest_manifest` 签发 `/tmp/int-signed.json`：
source_sha==HEAD、config_hash 真实 RPC、12 角色真实容器逐角色 OCI revision==HEAD、
第一方单镜像一致、占位符递归拒收、项目隔离绑定、O_EXCL+0600。签发构建期 5 次迭代
（redis 段/SQL 库名时机/保留字别名/NULL 过滤/容差）已透明记录于证据文件。

## 4. 测试结果（终局战役 3，逐 nodeid 证据见 final_campaign3.log）

### INT-001/003（test_xmod_tc_001_003_real.py，7 例）

| nodeid | 结果 | 说明 |
|---|---|---|
| test_xmod_tc_001_real_plc_collector_nats_sink[modbus] | **PASS** | 真值×{NATS,Redis} 全出口匹配 |
| test_xmod_tc_001_real_plc_collector_nats_sink[ads] | **PASS** | 同上（ADS 协议真实交换） |
| test_xmod_tc_001_real_plc_collector_nats_sink[iec104] | FAIL | FIND-C：iec104 无 hist 通路 |
| test_xmod_tc_003_real_sink_kafka_storage_tdengine[modbus] | **PASS** | 真值×{TDengine,StorageRPC,NATS} 四端点匹配 |
| test_xmod_tc_003_real_sink_kafka_storage_tdengine[ads] | **PASS** | 同上 |
| test_xmod_tc_003_real_sink_kafka_storage_tdengine[iec104] | FAIL | FIND-C |
| test_xmod_tc_001_mixed_plc_protocols_run_concurrently | FAIL | FIND-C（iec104 腿） |

### 故障恢复 E/R（test_xmod_fault_recovery_real.py，9 例，docker pause 真实注入）

0 PASS / 9 FAIL（保留测量证据，分类如下）：
- 001-nats[iec104]、003-kafka[iec104]、003-storage[iec104]：FIND-C。
- 001-nats[modbus/ads]：**FIND-H**（判据内部不一致——reconcile 强制容差≤1s 而示例为 3s；
  3s 轮实证恢复语义成立：001-nats[modbus] 曾 PASS；1s 轮隔离复跑仍 FAIL，非状态累积）。
- 003-kafka[modbus/ads]、003-storage[*]：故障窗样本全端点重放匹配失败；
  对账 `coverage_fraction=0.05 < 0.9`（matched 5/missing 95）——**存储重放完整性异常，
  保留测量证据交 ChatGPT 核查**（settle 180s、replay 50rows/s 下 100 行应可补齐）。

### 其他 INT

- **INT-002**（configuration_runtime+反例）：**6 PASS**（真实回归维持）。
- **INT-004**（test_xmod_tc_004_real.py）：3 例 fixture 级
  `BLOCKED: missing real INT participants: ['dcems']`（Vendor 许可不可得）。
- **INT-11**（common_rpc，27 例）：**19 PASS / 5 FAIL / 3 BLOCKED**——
  configuration/storage/commander **九方法全序列真实通过**（含 Watch 首帧+非变更 ReloadConfig 试运行）；
  collector/sink/gateway×2/generator 5 例 FAIL=FIND-G（Diagnose(target_id=service_id)
  被 `NOT_FOUND: unknown diagnostic device` 拒收）；energy_manager 3 例 BLOCKED
  （发行 Seed 的 serv_energy_manager 配置为空——EM 无法取得运行配置）。
  负例 16/16 绿（未授权 ReloadConfig、非法 Watch topic 拒收）。

### D12/E2E

- D12 签发拒绝实证：`D12 manifest lacks required actual business services`；
  深层阻断=DCEMS Vendor 镜像/许可（第三方提供），不伪造完整 D12 准入。
- tests/e2e 49 例收集正常、无 D12 Manifest 时 fixture 级 BLOCKED（fail-closed）。

## 5. 生产缺陷台账（移交 ChatGPT，均附最小复现）

| ID | 优先级 | 缺陷 | 复现/证据 |
|---|---|---|---|
| FIND-A | P1 | `windhub_entrypoint` 业务角色 argv 不剥离，`serve collector` 启动即崩 | `docker run --rm windhub-int:0ca60ed44ed4 serve collector`；入口测试缺正向用例 |
| FIND-B | P1 | G2 ADS codec 只认 canonical 词表，schema FK 强制 ADS 原生词表（REAL/BOOL/…）→ 迁移点集不可服务 | `unsupported ADS scalar type … REAL`；`meta_protocol_datatype('ads')` 对照 codec map |
| FIND-C | P1 | iec104 恒 listen 被可靠通道拒绝（`Reliable Collector requires synchronized polling`）→ 无 wh.hist.batch 通路 | 测试实测；collector/runtime_config.py:166 |
| FIND-D | P2 | `inst_dev_ext_iec104` 列名（t0_ms…，NOT NULL）不在 IEC104 驱动选项词表（t0…）→ 按 schema 填值必降级 | `unknown IEC104 options: ['t0_ms',…]` |
| FIND-E | P2 | `inst_dev_ext_ads.route_auto_add` NOT NULL 整型 vs 驱动严格 bool；SQLite 无法往返 bool | `ADS route_auto_add must be a boolean` |
| FIND-G | P2 | Diagnose(target_id=service_id) 契约错位（5 服务拒收自诊断目标） | `NOT_FOUND: unknown diagnostic device` |
| FIND-H | P2 | E/R 对账强制容差≤1s（reconcile.py:23）与示例容差 3s 内部不一致 | 3s 轮 PASS / 1s 轮 FAIL 对照 |
| FIND-I | P2 | 存储故障恢复对账 coverage 0.05（100 行缺 95）——重放完整性待查 | 战役 3 E/R 实测 |
| P3 | P3 | `build_candidate` 900s 超时不足；EM Seed 配置空 | 见 §1/§4 |

夹具装配教训（FIND-F，非缺陷）：TDengine `AS value` 保留字、WH_DLQ max_age 精确 2592000、
DG controller_mode 位于模型定义、G2 disabled control 禁 simulation 块、DG 场景须授权网关输出、
仓储跳过 NULL 列、sink 启动须晚于建流、TDENGINE_URL 须含 /rest/sql、Redis URL 不带 /0。

## 6. 清理证据

`docker ps -a`=0、run 专属网络 0、卷 0；冻结源 SHA256 不变（`36315622…`/`45622fbd…`）；
仓库工作树干净（零代码改动，全程只读仓库）；Manifest/日志/脚本归档于证据目录。

## 7. 结论

真实链路在 modbus 与 ads 两个协议上完整贯通（采集→消息→实时/历史→持久化→独立读回），
INT-002 与 INT-11 主序列真实通过；iec104/DCEMS/EM/D12 按实际缺口如实 BLOCKED/FAIL。
FAULT_RECOVERY=FAIL（FIND-H+存储重放完整性 FIND-I）；SYSTEM_P0_CLOSED=NO、
READY_FOR_FULL_E2E=NO、PRODUCTION_READY=NO。全部生产缺陷移交 ChatGPT。
