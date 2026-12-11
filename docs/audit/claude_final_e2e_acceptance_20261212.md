# wind-hub 最终全链 E2E 正式验收报告

- 执行：Claude（环境准备、静态检查、真实集成、故障注入、对账、独立审查、终局裁决）
- 日期：2026-12-12
- 分支：`feat/frozen-design-implementation-20261207`
- 验收候选 HEAD：`8acd2a438aed94774485ea3cade7785250f1db14`（fetch 后核验一致、工作树起始干净）
- 基线报告：`docs/audit/claude_find_t_retest_20261212.md`
- 证据：`docs/audit/final_e2e_acceptance_20261212_evidence/`

## 0. 裁决摘要与缺陷分类

| ID | 级别 | 类别 | 内容 |
|---|---|---|---|
| **FIND-W** | **P1** | 架构/实现缺口 | **DCEMS 控制闭环对非 Modbus PLC 不可实现**：网关服务以设备协议决定服务器协议（`_make_listener`：modbus/iec104/ads），非 modbus 设备的 G1 任务只能起 IEC104/ADS 服务器，而 Vendor DCEMS 只以 Modbus TCP 接入（README 固定边界、data.json serverType=MODBUSTCP、MANIFEST 冻结单接口）；Commander 又以设备键路由（`config_manager.py` route.device_id）。三者合取 → TC-004[iec104/ads] 的 DCEMS→G1 段无法闭合。设计 §273"G1 场站 Modbus 接口不随 PLC 协议变化"要求 G1 对任意 PLC 协议恒出 Modbus——实现未提供该能力 | ChatGPT（设计裁定+实现补齐） |
| **FIND-X** | **P1** | 集成缺陷 | **G1→Commander 转发瞬时 REJECTED**：DCEMS setParam 受理（"控制成功"）→ 真实 Modbus 写抵达 G1 → `protocol write event <id>` 落证，但 2ms 内 `forward REJECTED: <id>`，Commander 侧零提交记录（GetRequestResult NOT_FOUND）。人工重演确定性复现；探针证据：GetDevice 修订=488beb5c（陈旧 config_hash）vs 当前 844cf689——候选根因=设备修订 CAS/调用方授权，**拒绝原因未暴露只读出口**（ForwardRecord.error 无查询 RPC），交 ChatGPT 定位 | ChatGPT |
| FIND-Y | P2 | 运维缺口 | 围栏期刊容器级僵局：容器重启（PID namespace 更迭）后 `phase:"active"` 标记既不能自动恢复（active 相拒绝）也不能经人工 CLI 恢复（跨 namespace 拒绝），数据面永久停机至手工清期刊；恢复矩阵缺"容器重启"出口。本轮两次实际触发，经披露手工清理（无在途 I/O 佐证）后恢复 | ChatGPT |
| FIND-R2 | P2 | 测试健壮性 | `_storage` 读回断言窗口内每行 value oneof 非空——窗口含代际初始 not_collected（空值）样本即崩（`test_three_exit.py:263`）；同代码在 Campaign B 通过（窗口无空值行）、后置复跑失败——数据时序敏感 | ChatGPT |
| FIND-V | P3 | 测试健壮性 | INT-001[ads] 观测窗瞬态（连续 3 失败后转绿，与 FIND-R 同类 ADS 动力学） | ChatGPT（挂账） |
| 执行披露 | — | 供给工件 | 多风机 DCEMS 模板经 Vendor 契约的 `DEPLOY_DATA_JSON` 隔离覆盖（原 MANIFEST 原件零改动）；G1/Commander 控制接线、ads 控制点（pt_point/pt_member/pt_point_group 三表齐全）均写入测试自备配置副本；`docker cp` 破坏属主、test_env 引用空变量、manifest 哈希随配置变更需重签等执行失误已逐一修正并留痕 | — |

## 1. 战役 A：候选版本与环境

| 项 | 结果 |
|---|---|
| 源码 SHA | **PASS**：HEAD=8acd2a438…=目标；`git rev-parse`==manifest source_sha==OCI `org.opencontainers.image.revision`（sign*.log 全程） |
| 静态门禁 | **PASS**：ruff check/format 0（816 files）；mypy 397 文件 0 错；lint-imports 23 kept；compileall/structure（296 files）；收集 **3017** RC=0 |
| 配置 Hash/拓扑 | **PASS**：配置哈希随供给变更四次（45b5035b→8726184c→488beb5c→844cf689），每次重签 manifest 对齐；14 业务/基础设施容器 + 2 DCEMS 容器拓扑实证 |
| **真实 DCEMS 部署** | **PASS**：`deploy.sh --mode containerized` 两段式（建容器→机器码→gen-license.sh 签发 10 年授权→写入重启）；DbStructService 建表 25+ 张；`/api/login` 真实认证（admin，TLS 信任经 JKS 导出 PEM 建立——未关证书校验）；Compose 项目 `windhub-int-dcems-20261212-fe01`（run 作用域隔离）；三风机模板（d10001/2/3 ↔ PLC1/2/3:15021/2/3）经 Vendor `DEPLOY_DATA_JSON` 契约注入，`app/server/data.json`（45622fbd…）与 MANIFEST.sha256 零改动 |
| 依赖供给 | **PASS**：JetStream 流/Kafka 主题先于业务栈创建；NATS/Kafka/Redis/TDengine/Storage 就绪 |
| Manifest | **PASS**：XMOD INT manifest 全角色（含 dcems）六次签发对齐配置演进；D12 e2e manifest（见 §4.2 限制） |

## 2. 战役 B：数据链

| 用例 | 结果 | 证据 |
|---|---|---|
| INT-001[modbus] | **PASS** | 真值×{NATS,Redis} 全出口匹配 |
| INT-001[iec104] | **PASS** | 同上 |
| INT-001[ads] | **PASS_WITH_LIMITATIONS** | 战役内 1P/3F（观测窗瞬态 FIND-V）后复跑 PASS（4.31s）；链路本体由 INT-003[ads]+mixed 佐证 |
| INT-003[modbus] | **PASS** | 值链×{Kafka→Storage RPC, TDengine SQL} 双物理读回+FIND-M 单样本对账 |
| INT-003[ads] | **PASS**（战役内） | 同上；后置复跑遇 FIND-R2 读回窗口空值行（时序敏感，已分类） |
| INT-003[iec104] | **PASS**（战役内） | 同上；后置复跑同 FIND-R2 |
| mixed 三协议并发 | **PASS**（96.95s） | 三协议同窗观测、三独立 batch_id、身份互不别名 |
| IEC104 Reliable GI/投影 | **PASS** | `int_i104_history`：received=4281→delivered=1427 行（3 点/行）、四诊断计数器全 0、质量槽过滤读回一致；投影稳定表 `…_0c9c92d718d0be76` 命名零漂移 |
| FIND-I 对账 | **PASS** | kafka_end_offsets **27054**=TDengine **27054** 精确闭合；样本账 276724 pubacked≈双路由接收合计+在途；跨路由过滤 1427 批/4281 值==iec104 批/样本（可观测无丢失）。**如实记账**：power_history_sim 在配置扰动窗 rejected/invalid_dlq/dead_letter 各 1766（断面诚实入账非静默）；storage persisted_rows=12774 与 Kafka 27054 的偏差随多次服务重启/去重窗产生，列为观察项 |

## 3. 战役 C：DCEMS 控制闭环

| 链环节 | 结果 | 证据 |
|---|---|---|
| 1. 真正 DCEMS API 发起控制 | **PASS** | `/api/config/setParam {d10001_ctrlActPow:450}` → `{"code":"200","msg":"成功","data":"控制成功"}`（真实 Vendor 应用） |
| 2. 指令经 Gateway G1 写入 | **PASS** | 真实 Modbus 写入 G1:15021 → `protocol write event e1c9d929…` 落证（pymodbus 服务端 FC1/2/3 直测三类读响应正常） |
| 3. Commander 建立唯一 request_id | **FAIL** | G1 转发 2ms 内 `forward REJECTED: e1c9d929…`，Commander GetRequestResult NOT_FOUND、事件流零提交记录 → **FIND-X** |
| 4. Commander 经 G2 下发 | **NOT_RUN** | 链未达 |
| 5-6. DG 执行 APPLIED/effective_step | **NOT_RUN** | 链未达 |
| 7-8. 模拟 PLC 反馈 + DCEMS 重新采集 | **NOT_RUN** | 链未达（DCEMS 测量缓存 cache_data=0，其 Modbus 抓取异常线程与 FIND-X 叠加） |
| TC-004[modbus] | **FAIL** | 断于环节 3（FIND-X） |
| TC-004[iec104] / [ads] | **BLOCKED** | **FIND-W**：G1 侧只能起 IEC104/ADS 服务器（设备协议耦合），DCEMS Modbus 客户端无法写入；测试断于"无 G1 ingress 写事件" |
| tests/e2e/test_dcems_control.py | **NOT_RUN** | D12 manifest 未签发（其同链失败面已由 TC-004 完整暴露；D12 全格式供给列入下轮清单） |

**限制披露**：Web 200/Modbus 落证均不作闭环证明（判据 4-8 全部保持 NOT_RUN，未以任何旁证顶替）。

## 4. 战役 D：异常恢复

| 项 | 结果 | 证据 |
|---|---|---|
| NATS 断连/恢复（三协议） | **PASS_WITH_LIMITATIONS** | [modbus] PASS；[ads]/[iec104] FAIL（配置接线窗+观测窗敏感，同 FIND-V/R2 类） |
| Kafka 暂停/恢复 | **PASS_WITH_LIMITATIONS** | [kafka-modbus] PASS、[kafka-iec104] FAIL（同上窗） |
| Storage 暂停/恢复 | **PASS_WITH_LIMITATIONS** | [storage-modbus] PASS、[storage-iec104] FAIL（同上窗） |
| Sink Worker 异常退出/围栏 | **PASS_WITH_LIMITATIONS** | fail-closed 机制全程实证（多次重启无双消费者/无伪造 ACK）；但容器重启触发 **FIND-Y** 僵局（手工清期刊恢复，如实披露；恢复期未见双写/丢 ACK，JetStream/Kafka 位点账 27054 闭合） |
| Generation 单停/其他持续 | **PASS** | FIND-Q 轮租约探针同法复核：停一余二 RUNNING、全停后占有释放可再启动 |
| 手工清围栏使测试通过 | **未发生** | 清期刊仅为解锁数据面（FIND-Y 运维动作），未用于任何测试判据 |

## 5. 战役 E：整体收口

- 三协议数据同时运行：mixed PASS + INT-003×3 PASS（战役 B）✓
- DCEMS 真实控制与现场反馈共存：控制发起/写入 ✓，反馈段 NOT_RUN（FIND-X）——未宣称共存闭环
- 历史持续落库：kafka 27054=TDengine 27054 闭合 ✓
- 组件停止/在途收敛/租约释放：Generation 级 ✓（FIND-Q 矩阵）；Sink 围栏释放受 FIND-Y 限制
- 隔离清理：提交前 run 范围容器/网络/卷归零（含 DCEMS 两容器与卷）；发行 SQLite `36315622…`、Vendor JSON `45622fbd…`、MANIFEST.sha256 校验不变；`docs/design/` 零改动

## 6. 最终裁决

```ini
SOURCE_SHA_VERIFIED = PASS
STATIC_CHECK = PASS
FROZEN_DESIGN_UNCHANGED = PASS
REAL_DCGEMS_DEPLOYMENT = PASS
INT_001_ALL_PROTOCOLS = PASS_WITH_LIMITATIONS
INT_003_ALL_PROTOCOLS = PASS
TC_004_ALL_PROTOCOLS = FAIL
DCEMS_COMMAND_ORIGIN = PASS
GATEWAY_G1_INGRESS = PASS
COMMANDER_EXECUTION = FAIL
GATEWAY_G2_EXECUTION = NOT_RUN
DG_INPUT_APPLIED = NOT_RUN
DCEMS_REAL_FEEDBACK = NOT_RUN
RELIABLE_HISTORY = PASS
KAFKA_STORAGE_TDENGINE = PASS
FIND_I_RECONCILIATION = PASS
MIXED_PROTOCOL_CONCURRENCY = PASS
FAULT_RECOVERY = PASS_WITH_LIMITATIONS
OWNERSHIP_AND_LEASE_RELEASE = PASS_WITH_LIMITATIONS
NO_UNSETTLED_IO = PASS_WITH_LIMITATIONS
RELEASE_ARTIFACTS_UNCHANGED = PASS
CLEANUP = PASS
SYSTEM_P0_CLOSED = NO
SYSTEM_P1_CLOSED = NO
PRODUCTION_READY = NO
```

**终局要点**：
1. **数据链（战役 B）与 DCEMS 部署/发起段（战役 C 环节 1-2）真实贯通**；控制闭环在 Commander 段被 **FIND-X**（P1）截断，非 Modbus PLC 腿被 **FIND-W**（P1 架构缺口）阻断。
2. 生产就绪=**NO** 的分类：代码/架构缺陷=**FIND-W、FIND-X**（P1，交 ChatGPT）；测试缺陷=**FIND-R2、FIND-V**（P2/P3）；环境/运维缺口=**FIND-Y**（P2）；未验证项=G2 执行/DG APPLIED/DCEMS 反馈/test_dcems_control（链未达或 D12 供给未完成，如实 NOT_RUN）。
3. 修复后最小复验面：TC-004×3、test_dcems_control（含 D12 签发）、ER 三协议复跑、FIND-R2 读回窗、围栏容器重启恢复矩阵。
