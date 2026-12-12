# wind-hub 最终验收总账与发布准入裁决

- 执行：Claude Code（独立最终验收、证据复核、缺陷状态核销、发布准入裁决）
- 日期：2026-12-12
- 分支：`feat/frozen-design-implementation-20261207`
- **验收基线 HEAD：`ae28d7d6a51325dec675807ba03165ea8a85537`**（远端/本地复核一致、工作树干净）
- 证据索引：`docs/audit/final_acceptance_ledger_20261212_evidence/`
- 权限遵守：未改 docs/design、生产/测试逻辑与 Fixture；未删/跳/放宽测试；未删 active 围栏或改账本；未建分支/PR/合并 main/Release

## 1. 证据可追溯性分析（SHA 归属）

**跨 SHA 运行时一致性（`git diff --name-only -- src/` 实证）：**

| 区间 | src/ 改动 | 证据继承结论 |
|---|---|---|
| `d3596c64a..ae28d7d6a`（含 AI-AL 整改 5 提交+机械格式+审计） | **0** | d3596c64a 战役的**全部运行时证据对当前 HEAD 直接有效** |
| `dec8aeee5..ae28d7d6a` | **0** | AI-AL 定向证据同样有效 |
| `cf39a4d5b..d3596c64a` | 6（FIND-AC 整改：typed_domain+commander 五件） | cf39a4d5b 战役的控制链证据被 d3596c64a **完整重跑覆盖**（TC-004×3、D12、INT 全部在新运行时复测） |
| `24476650b..ae28d7d6a` docs/design | **0** | 冻结设计全程零漂移 |

**未发生跨 SHA 冒用**：所有 PASS 项的执行 SHA 均为 d3596c64a 或 dec8aeee5，两者运行时代码与当前 HEAD 逐字节一致（src/ 零 diff）；历史报告（8acd2a438/24476650b/cf39a4d5b）仅作缺陷史与机制证据引用，其业务链 PASS 均已被后续 SHA 重跑取代。

**关键工件指纹：**
- OCI：`windhub-int:d3596c64a`（`sha256:d3790e48…`，`org.opencontainers.image.revision`=`d3596c64a…`，attest_manifest 签发时 live 校验）
- 配置 Hash（控制/数据战役世界）：`effef634b87deb94…`（INT manifest v1 + D12 manifest 一致）
- 发行 SQLite：`363156224ca9…`（全程不变）；Vendor data.json：`45622fbd55da…`（不变）；MANIFEST.sha256：133 OK

## 2. 最终验收总账

| 类别 | 验收项 | 结果 | 证据路径 | SHA | 限制及遗留 |
|---|---|---|---|---|---|
| 源码 | 静态检查 | PASS_WITH_LIMITATIONS | head_supply/head_release + /tmp 静态日志（本报告 §4 复核记录） | ae28d7d6a | ruff check 余 1×F841（见 §4.1 守卫登记）；format 0 |
| 源码 | mypy strict | PASS | 0/397 files | ae28d7d6a | 无 |
| 源码 | lint-imports/compileall/collection | PASS | 23 kept / RC0 / 3069 | ae28d7d6a | 无 |
| 源码 | 全模块回归 | PASS | 2242P/116S/1xf/**0F** | ae28d7d6a | 无 |
| 配置 | 冻结 Schema/DTO/Hash | PASS | head_supply_chain.log（2.1.0 迁移、56 触发器、FK0、五服务 DTO 闭包、统一 Hash 8e8b7938…） | ae28d7d6a | 无 |
| 控制 | TC-004[modbus] | PASS ×2 | find_ac…/campaign/xmod-004-modbus.json（request/command_id/effective_step=6/feedback=4848） | d3596c64a | 首发+八容器重启恢复后复跑 |
| 控制 | TC-004[ads] | PASS ×2 | campaign/xmod-004-ads.json（effective_step=6/feedback=484） | d3596c64a | 同上 |
| 控制 | TC-004[iec104] | PASS ×2 | campaign/xmod-004-iec104.json | d3596c64a | 同上 |
| 控制 | D12 正式 test_dcems_control | PASS | campaign/dcems-real-control.json + manifest-summary.json（正式 D12 manifest：镜像摘要/项目族/run_id d10-/成对令牌/Hash 对账） | d3596c64a | 无 |
| 控制 | DG APPLIED/effective_step | PASS | xmod-004-*.json（GetInputExecution APPLIED、step=6>0） | d3596c64a | 无 |
| 控制 | DCEMS 物理反馈重采集 | PASS | xmod-004-*.json feedback_count 4848/4888/484；`data.d_d1000X.ems_pow_act`≈450kW±2% | d3596c64a | 无 |
| 数据 | 采集（NATS）/实时（Redis）/历史（Kafka+TDengine）三出口 | PASS | INT-001（真值×{Redis,NATS}）+INT-003（Kafka→Storage RPC+TDengine SQL 双物理读回）×3 协议 | d3596c64a | 无 |
| 数据 | mixed 三协议并发 | PASS | test_xmod_tc_001_mixed…（133.12s 含 7 项） | d3596c64a | 无 |
| 数据 | FIND-I 历史身份对账 | PASS | reconcile_persisted 匹配/零重复持久化（随 INT-003） | d3596c64a | 无 |
| 可靠性 | 故障恢复矩阵 | PASS_WITH_LIMITATIONS | 8 容器重启+NATS/Kafka/Storage/GW/Commander/Sink/DG；sink fail-closed→**合法操作员恢复** RECOVERED_ARCHIVE×3 | d3596c64a | sink 重启遇未释放 I/O 为设计性 fail-closed，需操作员带证恢复（预期行为，非缺陷） |
| 可靠性 | Generation 租约/释放 | PASS | 三并发→停一余二→全停释放→可再启 | d3596c64a | 无 |
| 可靠性 | NO_UNSETTLED_IO/围栏 | PASS | 终态零未结算；active 围栏仅经 fence_recovery 合法归档（forensic 留痕），未删除 | d3596c64a | 无 |
| 安全 | FIND-AG fail-closed 面 | PASS | 恢复权威单测 4 项+活体双拒（cli/gateway `PERMISSION_DENIED`） | dec8aeee5/ae28d7d6a | 无 |
| 安全 | FIND-AG 真实隔离权威 | **BLOCKED** | 无真实 mTLS 证明方（不构造 Mock） | — | **生产准入唯一阻断项**，见 §5 |
| 发行 | Seed/Vendor/MANIFEST | PASS | head_release_endpoints.log（哈希全程不变、133 OK） | ae28d7d6a | 无 |
| 发行 | D10 端点对齐 | PASS | 三任务全字段 53061/53052、全种子零违规、二遍 noop、双负向 fail-closed | ae28d7d6a | 无 |
| 证据 | 可追溯性 | PASS | 5 战役证据目录 53+ 工件、NodeID/SHA/Hash 全标注 | — | 无 |

## 3. 缺陷闭合矩阵（17 项）

| 缺陷 | 首次发现 | 级别 | 整改提交 | 验证提交/证据 | 最终状态 |
|---|---|---|---|---|---|
| FIND-W | final_e2e 20261212 | P1 | 32 提交战役（`e42d422c4` 起三接口设备解耦） | cf39a4d5b 战役→d3596c64a 重跑（TC-004 modbus/iec104 ×2） | **PASS（闭合）** |
| FIND-X2 | postfix 20261212 | P1/P2 | `7b3b6319d`/`0c6f99a99` 等（端点+令牌+命名空间） | 每次 TC-004 内嵌五点预检绿（cf39a4d5b 起） | **PASS（闭合）** |
| FIND-R2 | final_e2e | P2 | postfix 区间（判据只紧不松） | INT-003×3 两轮（cf39a4d5b/d3596c64a） | **PASS（闭合）** |
| FIND-Y | final_e2e | P2 | postfix 区间（停机证明六重校验） | 操作员恢复链两轮活体（RECOVERED_ARCHIVE） | **PASS（闭合）** |
| FIND-V2 | postfix | P2 | FIND-V 身份对账 | INT-001[ads] 两轮无瞬态 | **PASS（闭合）** |
| FIND-AA | postfix | P2 | `9e19ac918`（fixture 签名对齐） | 围栏测试 8/8 各轮绿（今日 153/153 含） | **PASS（闭合）** |
| FIND-AB | postfix | P2 | `e42d422c4` 等（冻结 UNIQUE 下三接口） | 供给链+18/18（dec8aeee5→ae28d7d6a） | **PASS（闭合）** |
| FIND-AC | find_w_x2_ab | P1 | `9864e7e5f`/`50d6291db`/`7c18269ce`/`d3596c64a`（_writable+白名单+ListPoints） | **TC-004[ads] ×2 PASS**（xmod-004-ads.json） | **PASS（闭合）** |
| FIND-AD | AC-AH 复测 | P2 | `6df803d70`/`ec4f73b21`（world 供给工具+夹具） | 18/18 + 供给链（dec8aeee5/ae28d7d6a） | **PASS（闭合）** |
| FIND-AE | AC-AH 复测 | P2 | `896347244`（迁移前置） | test_real_release_schema 绿+供给链 | **PASS（闭合）** |
| FIND-AF | AC-AH 复测 | P3 | `d87f63dff`（幂等 vs ABORT 触发器） | 九表二次供给逻辑态全等（两轮） | **PASS（闭合）** |
| FIND-AG | AC-AH 复测 | P3 | `58291597c`/`65b50289c`/`94906f2b5`（权威装配+disabled-by-default） | fail-closed 面 PASS；**真实权威 BLOCKED** | **部分：fail-closed PASS / REAL_AUTHORITY BLOCKED** |
| FIND-AH | AC-AH 复测 | P3 | `b72a018fd`（D10 端点对齐） | AI-AL 复测发现残余→FIND-AL | **PASS（经 FIND-AL 闭合）** |
| FIND-AI | AI-AL 复测 | P2 | `0732dc53b`（标量比较） | supply_control_world clean exit（严格模式） | **PASS（闭合）** |
| FIND-AJ | AI-AL 复测 | P2 | `17aeb6386`（四扩展断言） | 18/18 | **PASS（闭合）** |
| FIND-AK | AI-AL 复测 | P2 | 消息/regex 对齐（`0732dc53b` 同期） | 18/18 | **PASS（闭合）** |
| FIND-AL | AI-AL 复测 | P2 | `f9c79f3d5`/`e2b5a1636`/`dec8aeee5`（全任务端点+负向） | 三任务全字段+全种子零违规+双负向 fail-closed | **PASS（闭合）** |

**重开缺陷：无。** 各闭合项在其后轮次的 153/153、2242/2242 回归与战役重跑中无一回归。

## 4. 静态复核细节

### 4.1 F841 专项（按任务要求）

- 位置：`tests/cross_module/prepare_control_world.py:41` `wtg_source = next(item for item in base_scenario["devices"] if item["device_id"] == "WTG_SIM01")`
- **输入守卫实证**：`next()` 无默认参数——发行世界缺 WTG_SIM01 时抛 `StopIteration` 阻断供给（独立复现：缺设备即抛 ✓）。删除该行将移除此业务校验，**非机械修复，不擅动**。
- 实际静态状态：ruff check **1 error（F841）**、format **0**、mypy **0** → `STATIC_CHECK=PASS_WITH_LIMITATIONS`（如实登记，未清零）。

### 4.2 静态汇总（ae28d7d6a 新鲜执行）

ruff check 1（F841 登记）/ format 0 / mypy 0（397）/ lint-imports 23 kept / compileall 0 / collection 3069 / 全模块 2242P-0F。

## 5. FIND-AG 专项安全裁决

```ini
FIND_AG_FAIL_CLOSED = PASS
FIND_AG_REAL_AUTHORITY = BLOCKED
PRODUCTION_READY = NO
```

**已证明（PASS）：**
1. 默认未配置隔离权威时继续 fail-closed（`test_recovery_disabled_by_default_and_partial_configuration_rejected` 等 4 单测+env 契约 disabled-by-default 无默认值）；
2. 恢复操作与普通控制权限隔离（权限复合单测+活体 cli/gateway 双 `PERMISSION_DENIED: caller lacks permission`）；
3. 不完整配置/证书异常/错误身份拒绝（缺证书非静默忽略、mTLS Bearer 请求身份绑定单测绿）；
4. 代码具备 HTTPS/mTLS/Bearer 权威接入能力（`IsolationAuthorityClient`+条件装配 `58291597c`）；
5. 无独立证明不能自动清除 UNKNOWN/BLOCKED（journal 恢复的 blocked 设备需 `release_recovered_device`，其前置 `authority.verify_and_fence`）。

**尚未证明（BLOCKED，不构造 Mock）：**
1. 真实外部隔离权威实际部署；2. 对旧控制实例持续 Fencing；3. 旧实例及未结算工业 I/O 被真实隔离；4. 真实 fencing epoch/实例身份/token/有效期权威验证；5. 恢复裁决持久提交+审计+解除 BLOCKED 真实闭环；6. 权威失联/证明过期/撤销/重启/并发恢复下的安全行为。

**不替代声明**：Sink 操作员围栏恢复（RECOVERED_ARCHIVE）是 Sink 数据面证据，**不替代** Commander 外部控制权隔离证据。

**真实权威部署前置条件（外部，非本仓库可控）：**
- 部署独立证明方服务（HTTPS+mTLS：CA/客户端证书只读挂载、独立 Bearer 操作令牌、专用恢复角色令牌，与控制令牌分离）；
- 配置 `WIND_HUB_COMMANDER_RECOVERY_{URL,CA_CERT,CLIENT_CERT,CLIENT_KEY,AUTHORITY_TOKEN,OPERATOR_TOKEN}` 六项（env.example 已声明契约）；
- 证据契约：fencing epoch 递增、实例身份、token 有效期、旧 I/O 隔离证明、恢复裁决持久审计记录；
- 待执行测试：真实 mTLS 握手/吊销、持续 fencing、失联/过期/并发恢复安全矩阵（**负责方=部署/运维方+ChatGPT 提供测试缝，验收方复测**）。

## 6. 三项准入结论

- **READY_FOR_MERGE = YES**：代码与测试达到合并技术条件（17 缺陷 16 闭合+1 项 fail-closed 面完备/真实权威 BLOCKED 属环境项；2242P-0F；静态仅 F841 登记）；不构成实际合并授权。
- **READY_FOR_RELEASE_QUALIFICATION = YES**：具备开展正式发布资格测试（local-release-gate / local-qualification）的条件。
- **PRODUCTION_READY = NO**：唯一阻断项=FIND-AG 真实外部隔离权威未部署、未实证（按任务约束不得改判）；不因 READY_FOR_FINAL_ACCEPTANCE 语义自动转换。

## 7. 交付与遗留

**需 ChatGPT 跟进：** 无新增已证实代码缺陷。遗留两项非代码缺陷：①F841 静态登记项（如需清零，须以显式守卫语义重写，如 `assert`/独立校验函数，属语义级修改交 ChatGPT 裁定）；②FIND-AG 真实权威部署与验收（外部条件见 §5，部署后由验收方补测）。

## 8. 统一裁决

```ini
SOURCE_SHA_VERIFIED = PASS
FROZEN_DESIGN_UNCHANGED = PASS
STATIC_CHECK = PASS_WITH_LIMITATIONS
MYPY = PASS
TEST_COLLECTION = PASS

ALL_REPORTED_FINDINGS_ACCOUNTED = PASS
KNOWN_P0_OPEN = NO
KNOWN_P1_OPEN = NO

TC_004_MODBUS = PASS
TC_004_ADS = PASS
TC_004_IEC104 = PASS
D12_DCEMS_CONTROL = PASS
DG_APPLIED = PASS
DCEMS_REAL_FEEDBACK = PASS

INT_001_ALL_PROTOCOLS = PASS
INT_003_ALL_PROTOCOLS = PASS
MIXED_PROTOCOL_CONCURRENCY = PASS
THREE_EXIT_RECONCILIATION = PASS
FIND_I_RECONCILIATION = PASS

REAL_SEED_SCHEMA_REGRESSION = PASS
SUPPLY_IDEMPOTENCY = PASS
RELEASE_ENDPOINTS = PASS

FAULT_RECOVERY = PASS_WITH_LIMITATIONS
NO_UNSETTLED_IO = PASS
OWNERSHIP_AND_LEASE_RELEASE = PASS

FIND_AG_FAIL_CLOSED = PASS
FIND_AG_REAL_AUTHORITY = BLOCKED

RELEASE_ARTIFACTS_UNCHANGED = PASS
EVIDENCE_TRACEABILITY = PASS
CLEANUP = PASS

READY_FOR_MERGE = YES
READY_FOR_RELEASE_QUALIFICATION = YES
PRODUCTION_READY = NO
```

**终局一句话**：17 项已报缺陷 16 闭合、1 项（FIND-AG）fail-closed 面完备而真实隔离权威 BLOCKED；完整 DCEMS→G1→Commander→G2→DG→DCEMS 三协议控制闭环与采集/实时/历史三出口均有 SHA 可追溯的真实物理证据；证据无跨 SHA 冒用；合并与发布资格测试准入=YES，生产准入=NO（唯一阻断=FIND-AG 真实权威）。
