# wind-hub D6 最终生产资格集中审查与测试（2026-11-29）

## 1. 最终裁决

- **D6_TEST_COMPLETED：PASS**——本报告列出的静态、模块、真实子链和定向复现均已执行；未执行项逐条保留。
- **D6：FAIL / BLOCKED**——存在已复现的 CLI 发布恢复 P1，以及多项控制、身份、配置和资源所有权差异。
- **PRODUCTION_READINESS：FAIL**——不能宣称生产就绪。
- **READY_TO_MERGE：NOT_RUN**——本轮不是合并任务，未创建 PR、未合并 main。

| D6 范围 | 裁决 | 摘要 |
|---|---|---|
| D6.1 设计与实现一致性 | **FAIL** | CLI 恢复缺陷实证；采集/控制/生成模块还有多项静态确认差异。 |
| D6.2 全仓代码收口 | **FAIL** | 撤销的性能实现无残留，但旧内部 Candidate/Push/Apply 和无界保留仍需裁定；未冒险删除。 |
| D6.3 静态与模块回归 | **FAIL（因新增 P1 复现）** | 静态门禁全绿；既有模块回归零生产失败，新增恢复测试按预期失败。 |
| D6.4 真实跨模块 E2E | **FAIL（完整目标）** | 八服务与 Full-chain 子链通过；真实 DCEMS 双网关闭环 NOT_RUN。 |
| D6.5 三等级数据 | **FAIL（完整矩阵）** | 分别实测通过；三等级同时、全协议 RAW 和 OEM 语义 NOT_RUN。 |
| D6.6 整链容量 | **NOT_RUN** | 复用 D5 分段容量；完整上游链稳态容量未执行。 |
| D6.7 运行可靠性 | **FAIL** | 真实故障恢复套件通过，但取消、错误关联、配置切换和外部 fencing 差异未关闭。 |
| D6.8 配置与部署 | **FAIL** | 真实发布/广播/重启激活通过；CLI commit 丢响应恢复失败。 |

D5 的 Storage/Sink 容量证据仅覆盖分段能力，不被扩大为完整生产链资格。

## 2. Git、环境和模板限制

- Repository/branch：`luoshaozhuo/wind-hub` / `feat/storage-wide-table-completion-20261125`。
- 实际验收基线 SHA：**`429cf59aaa6b117c7d414d337cdeb6aec9883d41`**；fetch 后本地与 upstream 一致，初始工作树干净。
- 测试期间未修改生产代码。测试 Fixture 修改和新增复现以最终工作树补丁为准，最终提交 SHA 见交付答复。
- 环境：Python 3.11.16 / WSL2；真实 Docker Kafka 3.9.1、NATS 2.10、Redis 7、TDengine 3.3.6.13；独立 NATS 用例使用 nats-server 2.10.29。
- 未读取或输出 `.env.local` 敏感值。
- 已搜索 `docs/`、`ai_shared/` 的 `报告模板.md`/同类文件，未找到模板；因此本报告按任务规定的 13 部分组织，不声称符合未找到的模板。
- 证据目录：[d6_final_production_qualification_20261129_evidence](d6_final_production_qualification_20261129_evidence/)。

## 3. 代码与设计审查问题清单

### 3.1 已复现 P1：CLI 发布恢复

新增 `tests/cli/test_configuration_publish_recovery.py`，通过真实 gRPC CLI 调用模拟：

1. 第一次 CreateCandidate/PublishCandidate 成功，revision=1，但调用方丢失 commit 响应；
2. 使用相同 `--request-id=publish-recovery` 重试；
3. CLI 重新读取 current=1，并以新 expected revision 调用同一 stage request；
4. 返回失败而非原 revision。

原始结果：

```text
status=FAILURE
error_code=ALREADY_EXISTS
message=same stage request has a different expected revision
assert retry.exit_code == 0 → actual 1
```

定位：`src/cli/configuration_commands.py:123-157` 与 `sqlite/repository.py:375-389`。最小建议：持久并恢复原 base revision、candidate ID、commit ID，或提供按 actor/request_id 查询已提交结果的正式只读恢复能力；不得换 ID 重发。补真实 Repository commit 后丢响应测试。生产状态机修复交 ChatGPT。

### 3.2 Configuration / Contracts / Core / CLI 其他差异

| ID | 级别 | 差异 |
|---|---|---|
| CFG-02 | P2 | 新 request-id 的 no-op 被错标为 replay；unchanged 与 replayed 未分离。 |
| CFG-03 | P2 | service-bundle 未重算 Manifest、target_revision、total_bytes。 |
| CFG-04 | P2 | Common Diagnose 未执行请求 timeout/deadline。 |
| CFG-05 | P2 | expected_manifest_sha256 的普通 string 与设计 optional 不一致。 |
| CFG-06 | P2 | ListReferences 游标未绑定固定快照。 |
| CFG-07 | UNKNOWN | 同版异内容的 FAILED_PRECONDITION/ALREADY_EXISTS 规范互相矛盾。 |

完整定位与建议见 `design_configuration.md`。

### 3.3 Collector / Gateway / Commander / Data Generator

存在需优先整改的静态确认差异：

- **跨模块**：Gateway/DG 静态配置重启仍读旧 bootstrap；SubmitCommand 响应丢失后无原 request-id 恢复；三个模块 GetServiceInfo 硬编码身份。
- **Collector**：Reliable 迟到空周期被 Publisher 吞掉；正常模板版本切换被旧闭包检查阻断；任务意图取消后旧线程可能乱序落盘。
- **Gateway**：Server 热更被整个 Service 比较阻断；监听替换失败不恢复旧实例；普通写与控制许可混淆；仿真 revision 校验与提交分离。
- **Commander**：无外部 Authority 的启动 fencing；已受理查询错误可能误判 FAILED；仿真反馈不校验 request_id；跨 caller 合批/容量键不完整。
- **Data Generator**：turbulence_intensity 被违规开放写；启动回滚 RELEASE 失败无恢复；热更后快照/诊断持旧配置；另有跳期补偿、诊断旧生成器和无界 Generation 保留等。

这些项目没有被现有测试全绿覆盖。逐项 ID、级别、文件行号、UNKNOWN 边界和最小建议见 `design_acquisition_control.md`。它们是本轮设计审查的整改输入，不把静态审查冒充故障实测。

## 4. 代码清理明细

- 未修改生产代码，未删除无法确认外部调用方的实现。
- 200ms Storage 合批与 Sink Builder 提前结算保持撤销，无当前生产残留。
- SQLite legacy 迁移、旧随机模型等仍有明确用途或外部 UNKNOWN，未直接删除。
- Gateway/Commander/DG 的旧内部 Candidate/Push/Apply 写路径虽正式 RPC 已拒绝，仍需确认调用方后由 ChatGPT 清理。
- `soak_qualification.sh` 当前分支名正确；Bash 语法、脏树拒绝和 detached 错误分支拒绝均实测通过。最终 PASS 明确写 `SEGMENTED_REAL_SERVICE_ONLY`，并声明 full eight-service/RAW provenance NOT_RUN。完整 smoke/soak 本轮 NOT_RUN，不能扩大脚本 PASS 范围。

## 5. 静态门禁

| 命令 | 结果 |
|---|---|
| `python3 -m ruff check src tests` | PASS |
| `python3 -m ruff format --check src tests` | PASS，1128 文件 |
| `python3 -m mypy src` | PASS，492 文件 |
| `lint-imports` | PASS，22 kept / 0 broken |
| `python3 scripts/generate_rpc.py --check` | PASS |
| `python3 -m pytest --collect-only -q` | PASS，4360 项、0 收集错误 |

证据：`static_final.log`、`collection_final.log`。新增 P1 测试是行为复现失败，不是静态/收集失败。

## 6. 模块回归

初始集中回归结果；Core 两项版本 Fixture 修正后使用最终 553/553，Configuration 两个 NATS skip 后续均定向转 PASS。

| 模块 | 实际结果 | skip/边界 |
|---|---|---|
| Contracts | 114/114 | 0 |
| Core | **553/553（最终）** | 初次 2 个旧版本文件名 KeyError，已修 Fixture |
| Configuration | 496 passed；另 2 个原 NATS skip 已分别补测 PASS | 广播和 Storage 部署广播均有当前证据 |
| CLI | 294 passed | 13 个 containerd/iSulad NOT_RUN；新增 P1 复现另计 1 failed |
| Collector | 120/120 | 0 |
| Commander | 349/349 | 0 |
| Data Generator | 141/141 | 0 |
| Industrial Gateway | 185/185 | 0 |
| Sink | 459 passed | 11 个独立 NATS 环境 skip；同生产代码已有 D5 真实 JetStream 11/11 |
| Storage | 327 passed | 80 个显式 D2 原生探针 skip，不计为通过 |

初始合计 3038 passed / 106 skipped / 0 xfail；两个 Configuration skip 经真实 NATS 补测后转为 PASS。新增 CLI P1 复现保持 1 failed，不能通过删除或 xfail 消除。明细见 `module_regressions/module_summary.json`、各模块日志和 `config_*_real_nats.log`。

## 7. 跨模块 E2E

### 7.1 数据链：DG→Gateway2→Collector→Sink→Storage

当前基线执行八服务 smoke、RAW、BUSINESS、provenance 和 Storage history operations：

- 初次：6 passed、2 errors；两个 error 都是 Commander 固定端口 52052 bind 冲突，没有数据断言错误。
- 静止后单独重跑两个用例：2/2 PASS；因此 8 个不同用例均取得当前基线 PASS。
- 原始 bind 日志保留于 `e2e/eight_service_bind_logs/`，端口释放竞态作为测试环境风险记录，不隐藏初次失败。

覆盖真实 CLI 管理进程、配置发布、Modbus、JetStream/Kafka/Redis/TDengine、设备/配置身份、时间戳、质量、Kafka offset、Storage 回读和重启恢复。证据：`e2e/eight_service.log`、`eight_service_retry.log/.xml`。

### 7.2 控制与恢复子链

当前基线 `tests/system/e2e/full_chain`：**58/58 PASS，850.89s**。覆盖 Commander→Gateway→DG APPLIED、外部 Modbus 控制、四出口、配置代际、CLI 生命周期、Kafka/NATS/Redis 中断恢复、Gateway/Commander 重启和资源清理。证据：`e2e/full_chain.log/.xml`。

### 7.3 未闭合目标

Full-chain 没有 Storage/Configuration/DCEMS，也没有 Gateway1↔Gateway2 的完整双网关业务闭环。当前没有受 Git 跟踪的 DCEMS 测试入口；本地历史 DCEMS 日志未绑定当前 SHA且含失败，不能复用。故完整 DCEMS/Commander 闭环、其配置部署与恢复均为 **NOT_RUN**。未修改 DCEMS Vendor 源码或镜像。

## 8. 三等级数据验收

| 等级 | 结果 | 真实性与边界 |
|---|---|---|
| RAW | **PASS（Modbus FC04）** | DG 独立 truth 计算原始字节，Kafka raw hex、Storage payload_bytes、TDengine bytes 一致；真实协议服务，不是现场 PLC。 |
| PROTOCOL | **PASS** | DG truth、Kafka 值/质量/配置身份、Storage 全游标页面及重启回读一致。 |
| BUSINESS | **PASS（仿真映射）** | 真实链路和配置闭包到达 Storage/TDengine；不等于 OEM 业务语义批准。 |

三等级同时运行、FC01/02/ADS/IEC104 RAW、真实 PLC 和 OEM 业务验收均 NOT_RUN。分别通过不扩展为全矩阵 PASS。

## 9. 容量及稳定性

D5 基线 `eaca9ab3f` 到 D6 `429cf59aa` 仅修改 soak 分支检查，生产代码零差异，因此以下 D5 证据未受后续生产改动影响：

- Storage 30 台 600s：299.998 行/s，180000 行完整，150000 点/s设计负载。
- Storage 100 台扩展稳定；300 台超载，不是通过容量。
- Sink 双通道 200 批/s/通道 600s，Reliable 120000/120000，约 100000 点/s可靠确认。

本轮未机械重复长测，也未执行完整 DG→Gateway→Collector→Sink→Storage 的 600s 稳态容量。**不得把 Sink 约 100000 点/s与 Storage 150000 点/s组合成整链 150000 点/s结论。** Publisher、Collector、两 Sink 通道、Storage、Broker 积压和完整性的同窗口整链容量为 NOT_RUN；排空继续与稳态分开。

## 10. 故障恢复与配置部署

已有当前证据：

- 真实 Kafka/NATS/Redis 中断与恢复、Gateway/Commander 进程重启、CLI 生命周期和资源清理由 Full-chain 58/58 覆盖。
- Storage 真实 commit timeout、重放、broker restart、rebalance 由当前 Storage Integration 覆盖。
- Configuration 真实 NATS 广播和 Storage 部署广播两个原 skip 均已补测通过。
- 真实静态 A→B 发布、`RESTART_REQUIRED`、旧 active 保留和 CLI 重启激活已有 Integration 证据。
- DLQ PubAck、容量、恢复和 Durable 重启复用同生产代码的 D5 11/11 + 4/4 证据。

仍未关闭：TDengine 整链写入崩溃窗口、全服务在线 A→B 后继续三等级、完整 DCEMS 恢复、真实 PLC/netem，以及第 3 节列出的取消/身份/外部 fencing 差异。不能由恢复子套件 PASS 抵消。

## 11. 未执行项目与原因

| 项目 | 状态 | 原因 |
|---|---|---|
| 完整 DCEMS 双网关业务闭环 | NOT_RUN | 当前无受 Git 跟踪的可复现入口；历史本地日志有失败且非当前 SHA。 |
| 整链 600s 容量 | NOT_RUN | 本轮复用 D5 分段证据，未伪装完整上游容量。 |
| 三等级同时/全协议 RAW/OEM 业务 | NOT_RUN | 当前只有分等级和 Modbus FC04/仿真映射证据。 |
| 真实 PLC、netem | NOT_EXECUTED | 本轮未获真实硬件/权限环境证据。 |
| containerd/iSulad | NOT_EXECUTED | 13 个 CLI 用例明确报告环境缺失。 |
| Storage D2 显式原生矩阵 | NOT_RUN | 80 项需显式 opt-in；未计入通过。 |
| 完整 soak 脚本 | NOT_RUN | 只验证分支/脏树守卫及范围声明，未执行完整 smoke/soak。 |
| Web Server/Web Admin | NOT_RUN | 按任务明确排除。 |

## 12. 生产缺陷与建议修复顺序

1. **先修 CLI 发布恢复 P1**：恢复原操作身份或提供正式只读查询，补真实 commit 丢响应测试。
2. **再修控制身份和终局**：Commander request_id、受理后查询 UNKNOWN、Gateway 原 request-id 恢复、跨 caller 合批/容量键。
3. **修配置启动/切换**：Gateway/DG 启动选活动闭包、监听失败恢复、Collector 正常版本切换与任务意图取消所有权。
4. **修数据完整性边界**：Reliable 空周期、配置身份、DG 热更快照/诊断。
5. **最后处理资源和旧实现**：有界 receipt/Generation/审计积压及确认无调用方后的旧写路径删除。

所有 ACK/Offset/Generation 状态机、跨模块契约和结构整改交 ChatGPT；本轮未自行扩大生产修复范围。

## 13. 最终结论

本轮完成了当前基线上的集中静态、模块、真实子链和 P1 复现，但完整 DCEMS、全矩阵三等级、整链容量和若干可靠性差异仍未关闭。**D6_TEST_COMPLETED=PASS 仅表示计划内测试已执行并留证；D6=FAIL/BLOCKED，PRODUCTION_READINESS=FAIL，READY_TO_MERGE=NOT_RUN。** 不具备最终生产资格。
