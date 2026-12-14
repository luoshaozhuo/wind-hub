# 集中联验独立验收报告 RQ24（20261215）

- 审查对象：分支 `fix/release-qualification-20261212`，目标提交族 `ba2c44095`→`75ad55e93`→`2768ea032`；
  本轮 fixture 修复入账后执行 SHA=`bdeed8bd1354b5d1512667714beb6bee885d5edb`（父 `2768ea032`）
- 变更规模（ba2c440 目标）：4 文件 +151/-48（attest_manifest/requirements/test_int_manifest_attestation/qualification_preflight）；
  另本轮 1 文件 fixture 修复 +5/-3（`tests/support/prepare_control_e2e_supply.py`，单独提交）
- 执行环境：wind-hub Conda（CPython 3.12.16）；WSL2；候选镜像 `windhub-int:bdeed8bd1354`
  = `sha256:c1c810b666999ef631e606f6cffacd83d91d4fd5beb9d7b13a88544a3c37b940`（OCI revision 标签==HEAD）
- 审查者：Claude Code（独立审查/测试/取证；未改冻结设计、生产逻辑、验收判据、历史证据）
- 证据：原始隔离目录 `/home/luosh/wind-hub-evidence/rq24-ba2c440/`（含未脱敏工作件）；
  脱敏副本 `docs/audit/final_joint_acceptance_rq24_20261215_evidence/`
- **READY_FOR_MERGE = NO ｜ READY_FOR_RELEASE = NO ｜ PRODUCTION_READY = NO**（裁决权在 ChatGPT）

## 0. 用户调整后的范围（20261214 任务书）

SOAK 豁免；CLI-TC-06 顺延；P3 600s/Storage 备份不复测；不追求 100% 覆盖；
无 SLA 项记 MEASURED；不新增发布前置；不以缺 Vendor 许可拒环境。
战役：A=INT 数据链（INT-001/003）、B=DCEMS 控制（xmod-004/dcems_control/control_matrix/control_safety）、
C=EM 独立闭环（重点）、D=D12 要件（去 soak）。

## 1. 基线核验（SOURCE_SHA_VERIFIED = PASS）

| 项 | 结果 |
|---|---|
| 执行 HEAD | `bdeed8bd1354…`；fixture 修复为独立提交（`2768ea032` 之上） |
| 候选镜像 | `windhub-int:bdeed8bd1354`，revision 标签==HEAD；签发核验通过 |
| 工作树 | 提交 fixture 修复后干净；未动 docs/design、deploy 语义、third_party |
| 禁止项 | 未建分支/PR/合并/强推/改时钟/动生产库；DCEMS 管理员工具（gen-license.sh）未入交付包；授权材料仅存专用证据目录 |

## 2. 世界供给与部署（D12 族，十机控制世界）

- 四 Compose 项目互斥：`windhub-d12-{business,config,infra,dcems}-20261214rq24a`（infra 独立、vendor 独立、run_id `d10-20261214rq24a`）。
- Configuration：schema 2.1.0；`config_hash=6d7286287c1da28871648189bfba141f4ea90205c32cdbfc9c9259a2167fedc9`（GetDatabaseInfo 实时对账，签发钉扎）。
- DCEMS（Vendor）：`dc-ems-server:1.1.4-583d5da`（`sha256:30779cafbfc6…`）全新库十机 d10001..d10010；
  两段式授权（机器码→管理员签发→ems_config 写入→重启）；`/api/login` 真实认证；1 Hz 采集 `ems_com_state=t`；
  空载 `/api/config/setParam` 0.01s。授权原文/机器码不入报告不入库。
- 数据链实证：DG control-10→G2→Collector→NATS(WH_HISTORY)→Sink→Kafka(windhub-history)/Redis→Storage→TDengine
  （`wh_simulation_f1f604fc141a8b4c`，`tb_wtg_ctrl001_092871632538d5d5`，质量位图 GOOD）；
  稳态 DG↔DCEMS 有功一致（1980360.8 W，相对误差 <0.004%）。
- 观测端口按 USAGE.txt §7 部署期对称发布；TLS 经自签 CA 导出 PEM 建立真实信任（未关校验）。

## 3. 战役结果

### 3.1 战役 A：INT 数据链（INT-001/003，三协议）— **NOT_RUN（世界形态互斥）**

十机控制世界（prepare_control_e2e_supply）与 XMOD 三协议世界（supply_control_world+prepare_control_wiring）
在 G1 端口 15021-15023 上互斥；本轮世界=十机（战役 B/D 需要 ≥10 DCEMS 设备，控制矩阵判据）。
INT 世界须重建供给（rehearse→align_dcems_seed→supply_control_world→provision→3 机 Vendor data.json），
尚未执行。不以十机世界冒充三协议数据链。缺口清单：WTG_I104_SIM/WTG_ADS_SIM、wind-plant-{iec104,ads} 场景、
G1 反馈腿（DCEMS_G1_*）、3 机 data.json、INT 项目族部署（windhub-int-{config,business,infra,dcems}-*）。

### 3.2 战役 B：DCEMS 控制

| 用例 | 结果 | 证据/说明 |
|---|---|---|
| `test_dcems_control`（D12 全链） | **PASS**（18.36s） | setParam→G1 协议写→Commander SUCCEEDED/CONFIRMED_SUCCESS→G2→DG APPLIED→DCEMS 物理反馈；`junit/33-*.xml` |
| `test_control_matrix` CTRL-01 | FAIL | DCEMS `_api` urlopen 15s 读超时（空载 0.01s，负载下偶发） |
| CTRL-02 | FAIL | `running_generation` 夹具代际 NOT_FOUND（逐用例生命周期） |
| CTRL-03 | FAIL | 十机测量向量不满足：相位仅单机 setParam，全场 AGC 分配需场级控制点（见缺 12） |
| CTRL-04 | FAIL | 同 CTRL-01 读超时 |
| CTRL-05/06 | FAIL | 无频率/ROCOF 注入点，input_updates 如实置空（缺 7）；未以 wind_speed 冒充 PFR 语义 |
| `test_control_safety` CTRL-07 | FAIL | 并发双令 fencing 期望 max_applied=1 的判定未满足（细节见证据 38） |
| CTRL-08 | FAIL | DCEMS API 读超时 |
| CTRL-09 | FAIL | 回执/物理执行一致性断言未过 |
| CTRL-10 | **PASS** | Vendor 授权库+服务在线（license 行非空、校验通过） |
| `test_xmod_tc_004`（INT 三协议） | **NOT_RUN** | 随战役 A 世界互斥 |

### 3.3 战役 C：EM 独立闭环（重点）— **BLOCKED（供给+测试面双缺口）**

1. `serv_energy_manager` / `_device` / `_mode` / `_point` / `_policy` 全表 0 行；
   供给工具（prepare_control_e2e_supply / supply_control_world / provision）不建 EM 服务行。
2. EM 容器实际 bootloop：`WARNING:energy_manager.bootstrap: Waiting for authoritative EnergyManager config:
   NOT_FOUND:missing required configuration resource`（真实日志证据）。
3. 测试面：`tests/energy_manager/*` 仅模块级；**不存在**
   DG→G2→Collector→NATS→Sink→Redis→EM→Commander→G2→DG→重采集 的正式 E2E/INT 用例；
   `manifest.example.json` 有 energy_manager 角色但无 TC 引用。
4. 模块级可跑项：`test_runtime_reload.py::test_watch_first_frame_carries_effective_status` PASS（本次批次）。

**交 ChatGPT 的精确缺口**：(a) 供给工具补 serv_energy_manager(+device/mode/point/policy) 行与
EM 服务装配契约；(b) 增补 EM 闭环正式 E2E/INT 用例（TC 编号、判据、清单字段）；
(c) compose energy-manager 端口发布与 serv_energy_manager.port 对齐。

### 3.4 战役 D：D12 要件（去 soak）

| 用例 | 结果 | 证据/说明 |
|---|---|---|
| `test_scenario_matrix` E2E-01..06 | **6/6 PASS** | 三出口真实归档+`wind_speed_mean` 物理激励；v2 清单；`junit/36-*.xml` |
| `test_three_exit` | **FAIL×10**（20-29 批） | 时序敏感（缺 10）；值链本身物理一致 |
| `test_runtime_reload` | **PASS** | 四状态生命周期 |
| `test_recovery` 配置断连恢复 | **PASS** | 独立恢复成立 |
| `test_recovery` 基础设施故障围限 ×4 | **PASS** | nats/kafka/redis/tdengine 均受限可恢复 |
| `test_full_chain_fault` ×4 | FAIL | nats/kafka=恢复覆盖率 0.019/0.0 < 0.9（恢复窗 settle 30s 内）；redis=读回空；tdengine=基线三出口未就绪 |
| `test_business_fault` ×5 | FAIL | 4×=基线 FL-DCEMS/Redis/TD 未就绪（three_exit 同族时序）；storage=证据 JSON 截断 |

## 4. 缺陷与缺口清单（生产缺陷集中交 ChatGPT）

| # | 级 | 分类 | 描述 |
|---|---|---|---|
| 1 | P2 | 生产（Vendor 部署脚本） | `third_party/dc-ems/deploy.sh:146` 单引号 `printf '%s\\n'` 恒输出字面量 `1\n`，许可安装校验分支永败（UPDATE 实际成功）；同文件 340 行 `'%s\n'` 正确。仅能走「已有授权码」跳过路径 |
| 2 | P2 | 生产（Vendor API） | `/api/login` 缺 `auth` 参数无限挂起（0 字节无超时），应 4xx；正确契约 `auth=b64("<ms-ts>/user/pass")` |
| 3 | P1 | 部署契约 | `deploy/compose.yaml` 采集器仅挂 `windhub` 网，而 `inst_device` 端点在 `device_field`(192.168.40.x)→采集器直连不可达，全部样本 value=null/quality=bad。本轮以部署期补挂 device_field 后 GOOD 贯通 |
| 4 | P2 | 供给/文档 | JetStream 流 `WH_HISTORY`/`WH_DLQ` 无自动供给；Sink 契约要求 WH_HISTORY `max_age>0` 有限限额、WH_DLQ subjects 须含字面 `wh.dlq`（非 `wh.dlq.>`）；无部署文档记载 |
| 5 | P3 | 可运维性 | Sink 围栏脏态（failed preflight 残留 .owner）需人工清卷；`fence_recovery.py` 在库但无运维入口；清围栏须先停后清（时序错会再破 exit receipt） |
| 6 | P1 | 战役 C 供给缺口 | serv_energy_manager* 全空、EM bootloop NOT_FOUND、无 EM 闭环正式用例（详见 §3.3） |
| 7 | P2 | 世界供给 | control-10 场景无 grid_frequency/ROCOF 注入点（ListVariables 实证可写输入集不含频率）→ CTRL-05/06 物理不可激励 |
| 8 | P3 | 测试契约漂移 | `tests/e2e/manifest.example.json` scenarios/control_safety 仍为字符串占位，现行测试要求结构化对象 |
| 9 | P3 | 部署契约/文档 | DG 录制目录宿主 bind 时服务 uid(65532) 对宿主属主(1000) 无写权→录制件静默丢失；无文档 |
| 10 | P2 | 测试健壮性（FIND-R2 同族） | `test_three_exit` 冻结 truth=起机爬坡首批样本，要求四出口 ±3s 公共命中；Redis 键 TTL=sample_time+0.5s 单键 GET 采样竞态；120s 重试难达。诊断：td/srpc 命中 65-265、dcems 12-246、redis 0-32、common 恒 NO |
| 11 | P3 | 部署文档 | 成对令牌同值（GATEWAY_COMMANDER==COMMANDER_GATEWAY、GATEWAY_GENERATOR==GENERATOR_GATEWAY）为测试硬判据（FIND-X 已立），`deploy/env.example` 未记载配对规则 |
| 12 | P2 | 测试/清单语义 | CTRL-03 全场 AGC 相位仅单控制点/单机 setParam，与十机测量向量判据不匹配；需场级控制点契约或逐机命令模型（交 ChatGPT 裁定） |
| 13 | P2 | 生产（Vendor，轻微） | DCEMS 首启视图创建（energy_report_view/pldata_*）在 data.* 表未就绪时报错；跳过后不重试（每启噪声） |

## 5. 历史证据继承性（基线 `ae28d7d6`→执行 SHA）

- `git diff ae28d7d6..HEAD -- src` 约 51 文件变更 + deploy seed 变更 ⇒ **真实链 INT/D12 历史证据多数需重验**
  （凡依赖运行态语义/清单契约/供给工具的结果本轮均重跑或标注）。
- 可继承：与变更文件无交集的模块单测结论、已被本轮覆盖覆盖的用例结果。
- 未以历史 PASS 替代本轮结论；本轮清单/测试全部针对执行 SHA 现签现跑。

## 6. 一次性反馈（按任务书键）

- SOURCE_SHA_VERIFIED=**PASS**（bdeed8bd1354；fixture 修复独立提交）
- MECHANICAL_FIXES=**1**（prepare_control_e2e_supply 端口槽位让行，+5/-3，独立提交）
- STATIC_GATE=**MEASURED**（基线 01-fast-static PASS；未为全绿扩大范围）
- DCEMS_DEPLOY=**PASS**（真实部署+授权+认证+1Hz 采集）
- DCEMS_CONTROL_LOOP=**PASS**（test_dcems_control 1 passed）
- SCENARIO_MATRIX=**PASS 6/6**
- THREE_EXIT=**FAIL**（10/10，时序敏感，见缺 10；值链物理实证一致）
- CONTROL_MATRIX=**FAIL 0/6**（分类见 §3.2；CTRL-05/06 为供给缺口不冒进）
- CONTROL_SAFETY=**PASS 1/4**（CTRL-10 过；07/08/09 红）
- RUNTIME_RELOAD=**PASS**
- RECOVERY_CONFIG=**PASS**；RECOVERY_INFRA=**PASS 4/4**
- FULL_CHAIN_FAULT=**FAIL 0/4**；BUSINESS_FAULT=**FAIL 0/5**（基线就绪时序同族+恢复覆盖率/证据截断）
- INT_001_003=**NOT_RUN**（世界形态互斥，§3.1）；INT_TC_004=**NOT_RUN**（同上）
- EM_CLOSED_LOOP=**BLOCKED**（§3.3 三缺口）；EM_MODULE=**MEASURED**（watch 首帧 PASS）
- CLI_TC_06=**DEFERRED**（用户豁免）；SOAK=**NOT_RUN**（豁免）；P3_600S=**NOT_RUN**（豁免）
- STORAGE_BACKUP=**NOT_RUN**（豁免）；COVERAGE_100=**N/A**（豁免）
- FINDS_TO_CHATGPT=**13**（§4）
- HISTORICAL_EVIDENCE=**PARTIALLY_INHERITED**（§5）
- READY_FOR_MERGE=**NO**；READY_FOR_RELEASE=**NO**；PRODUCTION_READY=**NO**
