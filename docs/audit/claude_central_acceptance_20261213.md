# wind-hub 集中独立验收报告（20261213）

- 目标仓库 `luoshaozhuo/wind-hub`，分支 `fix/release-qualification-20261212`
- **被测 SHA** `2a2149cab772860b27ced67d2cd02c74d09c520d`；父 `c226cfa3b288cf63fa6f8fcf5a4338bc74dd0b58`；Tree `6a74f480eee611fcd501b06aaf969ff476902c2e` —— 远端=本地、全匹配；工作区干净
- 本轮差异 35 文件 +739/-1269 与预期一致；**合并审查面**（含 0f0c35aba 未复测工作）= 1dd3373b9→HEAD 64 文件 +2338/-1584；冻结设计/总体架构第 6 章/种子库/历史证据只读；无小修需要（0 机械修复）
- 设计依据（父提交冻结）：Commander v2_27、EnergyManager v2_24、Core v2_20、总体逻辑架构 v2_8、跨模块测试 v2_22 —— 已先审父提交设计差异再审编码
- 执行环境：Conda wind-hub **Python 3.12.16**（miniconda312 根；`activate-env.sh` 指向 3.11 旧根为**环境缺口**，已按 3.12.x 限令改用合规 3.12 wind-hub 并注明）；PYTHONPATH=$PWD/src:$PWD；依赖锁 96 包 0 漂移
- **报告 SHA**（本报告提交）与全部证据：`docs/audit/central_acceptance_20261213_evidence/`（脱敏）+ 私有隔离目录 `/home/luosh/wind-hub-evidence/rq9-central-2a2149ca/`（每批环境/起止/命令/退出码/stdout/stderr/JUnit/首发复测差异齐全）

## 1. 设计差异与编码审查

**父提交设计（c226cfa3b）**：撤销 `RecoverDeviceControl`（旧方法返回 UNIMPLEMENTED）、撤外部恢复证明服务；7 专用 RPC/15 消息/58 字段；`io_settled` 命令级与请求级双层语义（完整非空批次全部收敛才真）；历史请求查询不触发旧写入、同键同内容返原记录/异内容拒绝；§8.6.1.2 设备恢复写入准入（outcome 与 io_settled 独立、单一时限/断连/重启/读回/人工 ACK 均不足解除、逐设备 BLOCKED+DEGRADED、收敛与审计同事务后释放、新请求新 ID）。

**本轮编码（2a2149ca）**：生产面与设计一致——`recovery_authority.py`/RecoverDeviceControl/`recovery.py` 端口删除、proto/pb2 同步摘除、`event_repository`/`queued_executor`/`service_lifecycle` 收敛（-172）、旧命令**只查不重发**、持久化写入收敛；EM 侧 `_is_settled` 严格判据沿用（**未套用 d81da87e2 旧判据**）；新增 `test_ads_server_interop`（独立进程 ADS 软件对端）与 `test_gateway_simulation_session` 等证据链。TrackedRequest 构造点/查询调用者/子命令顺序/request_state 聚合经上轮（1dd3373b9）与本轮回归复核无回归。审查未发现与冻结设计冲突项；`tests/commander/admission/test_recovery_authority_wiring.py`（旧证明服务测试）随设计撤销一并删除属设计内变更。

## 2. 基础检查与覆盖盘点

| 项 | 结果 |
|---|---|
| `dev.py env`（3.12） | PASS |
| `git diff --check HEAD^ HEAD` | 0 |
| `generate_rpc.py --check` | PASS |
| `ci_gate fast --part backend-static` | 7/7 PASS（含双 Seed） |
| `pytest tests --collect-only` | **3153** |
| `test_module_tc_ledger.py` | **EXIT=1=覆盖阻断**：**OPEN_COVERAGE_ITEMS=74**（11 模块） |

**74 项台账（待核实覆盖缺口，非 74 个已确认生产缺陷）**：storage 13/sink 10/collector 9/commander 8/gateway 7/config 7/cli 7/EM 4/DG 4/contracts 3/core 2。逐项文本（含缺什么/责任/解除条件）已全文留存证据 `00-meta/tc-ledger-full.log`。归类：多数为**需外部条件**（真实 Broker/TDengine/协议对端/多机联测）、少数**测试缺失**（如 CFG-TC-02 runtime 正向 DTO、CLI-TC-06 网络探测）、个别**设计披露**（contracts 三类消息面不顶替模块行为）。按调用方与 nodeid 复核未见未登记 TODO/占位/旧接口/异常吞掉/无据 skip/xfail（skip 均带 NOT_RUN/环境门理由）。台账命令非零（覆盖阻断）与 pytest 台账结构检查（fast 内 test-structure PASS）**分开记录**。

## 3. 环境与供给（预检 INPUT_CHECK=BLOCKED）

`tests.support.qualification_preflight` 缺项：**taosdump 工具**、TDengine 专用空测试实例（ENDPOINT/PASSWORD/CONTAINER/WIDE_PROBE/WIDE_RESTART/WIDE_CAPACITY 六项）、WIND_HUB_INT_MANIFEST、WIND_HUB_D12_MANIFEST、fresh INT evidence 目录。已有：隔离 Docker daemon ✓、镜像 tdengine 3.3.6.13/nats:2.10(+alpine)/kafka 3.9.1/redis 7 ✓、NATS/Kafka/Redis fixture 自建容器可用 ✓。本机非已授权隔离 TDengine/DCEMS 供给机（无 DCEMS 许可），按令**不重复空跑门禁冒充解决**；缺项解除条件：授权隔离机上安装 taosdump+专用 TDengine 空实例+DCEMS 许可+按 E2E_SUPPLY 供给后重跑预检。CLI 部署套件三项（重复 Service ID/配置 Hash 中途变化/no-recreate 身份）与 `test_durable_redelivery_retains_one_complete_dlq_batch` 本轮在 regression.xml 内**已实测**（Docker fixture 自建 NATS，见 §4）。

## 4. 集中执行（E=私有证据目录，每批独立记录）

| 批次 | 结果 | 退出码 |
|---|---|---|
| 统一回归（13 目标大命令，legacy JUnit） | **1138 passed / 0 failed** | 0 |
| 七选择器 ×20 独立进程（kill_during_gateway/process_death_before_receipt/unknown_batch×3/remote_enable/independent_process_wire/quiesce_drains/isolate_session_close_failure，9 项/轮） | **20/20 全绿** | 0×20 |
| 相关模块 ×3（commander/energy_manager/industrial_gateway-ads/collector-publishing） | 轮1：**1 failed/420 passed**（`test_fixed_window_metrics_message_is_delivered_over_real_nats` 真实 NATS 超时，**flaky 首发保全**）；轮2-3：421 passed×2 | 1/0/0 |
| release --part backend --evidence-dir | **FAIL**：九阶段 PASS（含双 Seed、e2e-matrix 17/17）；backend-full **BLOCKED**（2761：**2660 passed/0 真失败**/37 errors 全 INT manifest/**64 skip**） | 1 |
| performance --output | **MEASURED/BLOCKED**（17 executed passed，52 skip，无 SLA） | 1 |
| soak --output | **BLOCKED**（401 passed，9 errors 全 INT manifest，0 真失败） | 1 |
| tests/cross_module（INT） | **6 passed / 46 errors**（全 `BLOCKED: WIND_HUB_INT_MANIFEST is required`，fail-closed 零副作用） | 1 |
| tests/e2e（D12） | **2 passed / 47 errors**（`BLOCKED: WIND_HUB_D12_MANIFEST`） | 1 |

## 5. 本轮必测项与此前待验项裁决

- **A. Commander 七 RPC/58 字段/RecoverDeviceControl=UNIMPLEMENTED/旧角色环境变量不开写/旧审计补投不解锁/库升级与并发**：tests/commander 全绿（回归+3 轮）——**PASS**（软件级；JetStream 审计 ACK 等真实 Broker 联测列 74 缺口 CMD-TC-02）。
- **B. F-08 真实进程中断**：定向 `test_kill_during_gateway_write_and_reconcile` 20 轮绿 + `process_death_before_receipt`/`unknown_batch` 20 轮绿——**PASS_WITH_LIMITATIONS**：全链（真实 Gateway/DG/多源关联/二次重启）需 INT 隔离世界，属 74 缺口 CMD-TC-01/02（late-write 联测、真实协议写证明、旧实例写排除），**未以定向测试冒充全链**。
- **C. EnergyManager**：800 kW 重放 processed_at 一致/同 ID 改值 ALREADY_EXISTS/过期保护/0.5 kW 容差/UNKNOWN 持续隔离/整批身份与 io_settled 全真才解锁/全新周期 900 kW 新 ID——**PASS**（3 轮+20 轮绿，判据为本轮 `_is_settled` 严格版）。
- **D. ADS 独立进程软件对端**：`test_ads_server_interop`+`test_ads_independent_process_wire_and_reconnect`（20 轮）+`test_integration.py` 全绿，真实网络报文/读写/断线/重连/实例独占——**ADS_SOFTWARE = PASS**。TwinCAT 实机与已撤销 FIND_AG_REAL_AUTHORITY 按设计 v2_27 属**软件资格范围外**（单列不执行、不计 PASS、不阻断）。
- **此前待验（0f0c35aba 并入）**：EM 并发/取消超时/双通道重复/SQLite 损坏原子恢复/丢回执强杀恢复（`process_death_before_receipt`）/旧表/首响应绑定/UNKNOWN 结算/不重复发令、PI-PID 数值保护、Configuration 四态/非法 YAML/GetViewSchema/写锁、九服务 72 RPC 契约、CLI interfaces/call 注册（LOCAL_CONTRACT+GetCapabilities，**未声称 Reflection**）、Gateway FC15/16 逐点与 DG CSV、Sink JetStream 双分片 DLQ（`test_jetstream_dlq_real` 回归绿）、Storage 清理限定——本轮回归/重复内**动态实测绿**；其中需要真实 Broker 重启恢复、Kafka acks=all、TDengine 落盘对账、跨进程崩溃联测的子项保留在 74 缺口（sibling SINK-TC-02/STO-TC 等），**审查不代替实测**。

## 6. 缺陷、风险与小修

- **候选缺陷 1（P3 flaky）**：`test_fixed_window_metrics_message_is_delivered_over_real_nats` 真实 NATS 投递超时（3 轮中 1 失败）——证据 `22-related-modules-three.log`；根因未定（容器启动/投递时序），交回 ChatGPT。
- **无新生产缺陷**：统一回归 1138 绿、选择器 20/20、三门禁 0 真失败。
- **小修记录**：本轮 0 机械修复、0 提交。
- 风险：`activate-env.sh` 指向 3.11 旧根与 3.12-only 基线不符（环境工具债）；74 覆盖缺口中真实联测类占比高，发布资格受供给约束。

## 7. 总账（按本轮实际 SHA 2a2149ca）

```ini
SOURCE_SHA_VERIFIED = PASS
STATIC_CHECK = PASS
COVERAGE_LEDGER = 74_OPEN   # 11 模块覆盖缺口（非缺陷），台账命令非零=覆盖阻断
ADS_SOFTWARE = PASS         # 独立进程软件对端+wire/reconnect 20 轮
F08 = PASS_WITH_LIMITATIONS # 定向绿；全链联测缺 INT 世界（CMD-TC-01/02 缺口）
EM_VERIFICATION = PASS      # 重放/ALREADY_EXISTS/UNKNOWN 隔离/新 ID 900kW
REGRESSION = PASS_WITH_LIMITATIONS  # 1138 绿 + NATS 链路 flaky×1（首发保全）
RELEASE_GATE = FAIL         # 0 真失败；37 INT manifest；64 skip
PERFORMANCE = MEASURED/BLOCKED
SOAK = BLOCKED
REAL_INT = BLOCKED          # 缺 manifest+授权隔离供给+DCEMS 许可
REAL_D12 = BLOCKED          # 同
READY_FOR_MERGE = NO
READY_FOR_RELEASE = NO
PRODUCTION_READY = NO
```

**分类建议（合并由 ChatGPT 裁决）**：代码合并=条件建议——增量（Commander 简化+EM 严格判据+ADS 软件对端）审查无冲突、回归绿，附 flaky 修复建议；发布资格=NO（门禁未清、供给缺失）；生产资格=NO（真实 INT/D12 未闭环、74 覆盖缺口中联测项未完成）。

## 8. 证据索引

`docs/audit/central_acceptance_20261213_evidence/`：`00-meta/`（含台账 74 全文）、`01-static/`、`02-preflight/`、`03-regression/`、`04-repeats/`（20 轮+3 轮+flaky 首发）、`05-gates/`、`06-int-d12/`。私有目录 `rq9-central-2a2149ca/` 保留全部原始 JUnit（regression/selector×20/related×3/int/d12/performance/soak）与逐批 meta。
