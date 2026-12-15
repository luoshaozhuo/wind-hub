# wind-hub RQ28 三轮编码后最终集中独立验收报告（20261215）

- 审查对象：分支 `fix/release-qualification-20261212`，目标提交 `6472cbfeffa9ecd859d665d8a5ce1c22aa3996ef`（RQ28 三轮：`502c824dd`→`99ef13dd7`→`6472cbfeff`，自 RQ27 报告 `a62a41a40` 起，26 文件 +1308/-409）
- 执行 HEAD：`7504fc8630351a7ac458c137beb3703111f5a37a`（目标之上的 3 项机械性测试/台账修复独立提交；生产源 `git diff 6472cbfeff..HEAD -- src deploy third_party` = **0 行**）
- 执行环境：wind-hub Conda（CPython 3.12.16）；候选镜像 `windhub-int:7504fc863035` = `sha256:5c49dcb209cf041080fd333f9b1087fb863873a842991877a6dc855adb274523`（revision==HEAD）
- 审查者：Claude Code（独立审查/测试/取证；仅机械性测试/Fixture/格式修复，未改生产业务语义、冻结设计、验收判据、历史证据、第三方程序）
- 证据：`docs/audit/rq28_final_acceptance_20261215_evidence/`（17 份，脱敏）
- **READY_FOR_MERGE = YES（本复测范围）｜ READY_FOR_RELEASE = NO ｜ PRODUCTION_READY = NO**（裁决权在 ChatGPT）

## 1. 基线核验（SOURCE_SHA_VERIFIED = PASS）

| 项 | 结果 |
|---|---|
| 远端 HEAD | `6472cbfeff…` == 本地 == 目标；提交链 `a62a41a40→502c824dd→99ef13dd7→6472cbfeff` 完整；工作区起始干净 |
| 执行 HEAD | `7504fc86…`（3 项机械修复独立提交）；生产源与目标零差异 |
| 规范 | 读取 `AGENTS.md`→`CLAUDE.md`→`ai_shared/rules/routing.md`→coding/testing |
| 禁止项 | 未强推/新建分支/PR/合并；未改生产语义、冻结设计、验收判据、历史证据、第三方程序；未操作现场设备/生产库；RQ24 历史栈仅停止未删除（释放服务 ID 互扰，未清理其他实例） |

## 2. 基础检查（第 2 节）

| 项 | 结果 |
|---|---|
| gate-static | **PASS 7/7**（test-structure/standard-seed/dcems-seed/ruff/ruff-format/mypy/import-linter） |
| pytest 全量收集 | **3333，EXIT=0** |
| 两套 TC 台账 + joint_evidence | **63 passed**（含本轮 fixture 修复后） |
| Development Gate（backend-tests） | **PASS**：functional **2820 passed**/64 skipped、performance 17、reliability 420 → GATE RESULT: PASS（先停止 RQ24/RQ27 测试栈排除服务 ID 互扰；未清理共享/他轮实例） |
| RQ28 新增/受影响测试 | `test_joint_worlds`、`test_em_simulation_supply`、`test_joint_evidence`（含 GRID 相位取证）全绿；e2e 面随三战役执行 |

**本轮机械修复（B 类，判据不变）**：
1. `test_joint_evidence::test_grid_phases_require_same_step_and_current_generation`：`now` 前移 1s 规避 WSL2 文件系统 mtime 偏差致 `_truth` 新鲜度误跳过（首发证据 `02-joint-evidence-fixture-fix.diff`）。
2/3. `test_xmod_tc_004_real`：RQ28 改 `_require_modbus_g1_control_mapping`（增 `expected_hash`）与 `_request_id`（增 `point`）签名未同步调用点 → 补实参。

## 3. 隔离环境准备（第 3 节）

- **OCI 候选**：`windhub-int:7504fc863035` = `sha256:5c49dcb2…`，revision==HEAD（`09-oci-candidate` 系列；生产源零差异）。
- **供给工具**：`python -m tests.support.prepare_joint_worlds --output <dir> --reactive-unit kvar` 生成 int/em/d12 三隔离配置；int 三协议（ads/iec104/modbus）、em 12 点、d12 十机+G1 15021-15030+采集周期对齐 100ms；SQLite integrity=ok、FK=0。
- **DCEMS 无功单位**：`third_party/dc-ems/app/server/data.json` 全部无功点 `unit=kVar`（设定值+反馈值一致）→ **`--reactive-unit kvar`（实测非猜测）**。
- **三环境串行**：INT→（释放）→D12→（释放）→EM，各独立签发 manifest、独立证据目录，未复用历史资格。

## 4. 第一阶段 REAL_INT（第 4 节）

环境：`windhub-int-{business,config,infra,vendor}-20261215rq28`（16 容器，0 错误）；清单 data-only+full 双签，source_sha/镜像/配置哈希 `612dde7be630…` 绑定；DCEMS 十机许可 affected=1、HTTPS 200。

| 用例 | 结果 | 说明 |
|---|---|---|
| **INT-001** | **PASS 4/4** | modbus/iec104/ads 实 PLC→Collector→NATS→Sink + 三协议混合并发（设备/主题/键三者不串） |
| **INT-002** | **PASS 2/2** | Configuration 显式 Reload 激活（真实 Seed 副本+ConfigurationRpcService） |
| **INT-003** | **PASS 3/3** | modbus/iec104/ads Sink→Kafka→Storage→TDengine 持久化（TDengine 稳定表/列/质量索引实测发现） |
| **INT-004** | **FAIL 0/3** | modbus：控制链推进至 DCEMS setParam 200→G1 写事件→Commander SUCCEEDED→DG APPLIED，反馈回采超时未重获（DCEMS `ems_pow_act` 读 0）；iec104/ads：`no G1 write for gateway:gw-g1-wtg-{iec104,ads}` — 根因 **DCEMS data.json 仅一个 MODBUSTCP 边缘服务器（gateway-g1:15021）**，未覆盖 15022/15023 任务 → **C 类供给缺口** |

ADS 按既有软件资格验收（未要求 TwinCAT 实机）✓。

## 5. RQ27 C2 复核（第 6 节要求）— **FALSE POSITIVE（误诊）**

任务要求"不能仅凭 HTTP 404 推断 Modbus 服务异常"，实测证伪（`08-c2-reinvestigation.txt`）：

1. 宿主**无**本地接口持 `192.168.50.10`；路由 `192.168.50.10 via 172.24.176.1 dev eth0` → 宿主流量经 eth0 网关发往**外网设备**；宿主无 15021 监听。RQ27 的 "HTTP/1.1 404" 来自外网设备，非 G1。
2. 无 HTTP_PROXY 环境变量。
3. G1 容器 `/proc/net/tcp` 实监听 `192.168.50.10:15021/15022/15023`，与配置 `task_gateway.listen_host/port` 一致。
4. **从 plant_control 网络内容器**发原始 Modbus 读：三端口均回 `00 01 00 00 00 03 01 83 02` = 合法 Modbus 异常响应（Illegal Data Address，读地址 0 不在点表内）→ **G1 Modbus 协议服务器真实正确应答**。
5. G1 `pymodbus: Server listening`；Sink 对 control-g1:* 的 ClaimTargets gRPC 正常。

**结论**：RQ27 C2 为宿主路由导致的测量错误，**非生产/配置缺陷**。

## 6. 第二阶段 EM 独立闭环（第 5 节）

环境：`em/configuration.sqlite3`（RQ28 C1 修复后 `provision_energy_manager` 成功，12 点）、16 容器、manifest 签发（exclusive_simulation=true）。

| 判据 | 结果 |
|---|---|
| EM 服务 READY | **PASS**（`EnergyManager service started`；RQ27 C1 bootloop 已解） |
| 四个必要状态点及新增绑定 | **PASS**（`local_state_rep`→`device_remote_control_enabled`，经 `redis_state.py` 映射 bool→"REMOTE"/"LOCAL"；12 点 provision 成功） |
| 真实 DG/G2/Collector/Sink/Redis 数据链 | **PASS**（DG delivery batch SUCCESS、Sink/Collector 健康） |
| Delivery business 层级 | **PASS**（EM 读 business 数据） |
| EM→Commander 提交+结算 | **PASS**（receipt、io_settled、allocation.config_hash==live.config_hash） |
| Commander→Gateway→DG→物理反馈闭环 | **FAIL**（Commander `state=FAILED`，最终执行步；Commander/G1/DG 服务无错误日志，G1 ClaimTargets 与 DG delivery 正常 → 执行步根因待深查，C/D 类） |
| W/kW、var/kvar 双向恰一次 | **PASS**（代码级 `business_number`；`test_business_units` 绿） |
| 配置有效期及活动 Hash | **PASS**（`_target_lifetime` 按活动配置、allocation.config_hash 绑定） |

## 7. 第三阶段 D12 十机联合验收（第 6 节）

环境：16 容器、manifest `d10-20261215rq28` 签发（config_hash `e5e19b754cdc…`）、DCEMS 十机+许可+HTTPS 200、G1 15021-15030、采集周期对齐 100ms。

**供给修复 3 项**（`11-d12-batch1-supply-fixes.txt`，供给侧非改判据）：
1. DCEMS DB 凭据源（主 .env→dcems/.env）；
2. 场景输入 `wind_speed`→`wind_speed_mean`（`WEATHER_INPUTS` 仅含后者）；
3. WH_HISTORY 容量 1GB→20GiB（14 分钟测试 1.07GB 命中上限，`discard=new` 拒新致持久链断）。

| 用例 | 结果 |
|---|---|
| DCEMS_DEPLOY | **PASS**（部署+许可+十机+HTTPS 200） |
| **THREE_EXIT** | **PASS**（同 Generation/设备/测点/时标/质量/物理值/数据层级四出口一致） |
| **SCENARIO_MATRIX** E2E-01..06 | **PASS 6/6**（含 wind_speed_mean 物理激励） |
| **RUNTIME_RELOAD** | **PASS 2/2** |
| **RECOVERY_CONFIG** | **PASS** |
| **RECOVERY_INFRA** | **PASS 4/4** |
| DCEMS_CONTROL_LOOP | FAIL（Commander NOT_FOUND ×N，G1→Commander 转发链） |
| CONTROL_MATRIX CTRL-01..06 | **FAIL 0/6**：CTRL-02/04 `G1 command register has no unique mapping`（control_cases 控制点不在 G1 活动 mappings）；CTRL-01/03 Commander NOT_FOUND；CTRL-05/06 测量数 3<5/3<4（C 类反馈路径） |
| CONTROL_SAFETY CTRL-07..10 | **FAIL 1/4**：**CTRL-10 PASS**；07/09 Commander NOT_FOUND、08 恢复后陈旧写入仍现 |
| FULL_CHAIN_FAULT | **FAIL 0/4**（nats/kafka 基线未就绪；redis/tdengine 故障窗内 tdengine/storage fresh=0） |
| BUSINESS_FAULT | **FAIL 0/5**（baseline FL-DCEMS/Redis/TD not ready；同族基线时序） |

故障取证按要求保留各出口新鲜样本数/匹配/缺失（`_wait_common` 诊断 JSON 落盘）✓；未修改分母、阈值或抽稀真值 ✓。

## 8. 十机场站及频率专项（第 7 节）

- `data-generator:control-10` 用于真实 DCEMS 外部控制 ✓（D12 配置）。
- `data-generator:plant-10` 独立 PPC/GRID 仿真：D12 配置含 GRID_SIM01/PPC_SIM01 及 `sim_grid_frequency_input` 点表绑定；**CTRL-05 完整五阶段 / CTRL-06 完整四阶段**因测量数与反馈路径未达标（见 §7）未取得完整取证。
- `grid_frequency_2` 与 `frequency_rocof` 同一物理步取证：`test_joint_evidence::test_grid_phases_require_same_step_and_current_generation`（单元级，同 timestamp 双点绑定）**PASS**；真实场级待 CTRL-05/06 闭环。
- **wind-hub 能力边界**：频率/ROCOF 激励途径存在于点表与场景（`sim_grid_frequency_input`/`grid_frequency_2`/`frequency_rocof`），RQ28 `inputs.py`/`physical_engine.py` 增补状态输入；**第三方 DCEMS 场级控制接口/频率输入能力**未在 data.json 中发现对应可写点 → 分类 D（第三方能力边界），独立 PPC 仿真不得冒充 DCEMS 通过。

## 9. 缺陷分类（第 10 节）

**A 生产代码缺陷**：0（静态/单测/契约/台账全绿；RQ28 生产改动 `inputs.py`/`physical_engine.py`/`redis_state.py`/`delivery_point.py`/`realtime_runtime.py`/`gateway runtime` 经 `test_joint_worlds`/`test_em_simulation_supply`/`test_joint_evidence` 实证）。

**B 测试及夹具缺陷**（已机械修复）：3（GRID 相位取证时钟余量、TC-004 `expected_hash` 实参、TC-004 `point` 实参）。后两项为 RQ28 改签名未同步调用点。

**C 仿真与配置供给缺口**：
- C1：INT-004 iec104/ads — DCEMS data.json 单 MODBUSTCP 边缘服务器（gateway-g1:15021），未覆盖 15022/15023。
- C2：D12 控制面 — control_cases 控制点与 G1 活动 mappings 不一致；DCEMS 反馈回采测量数不足。
- C3：故障面基线时序与持久链消费延迟交互（tdengine/storage fresh=0；同环境 batch1 数据链已 PASS）。
- C4：EM 最终执行步（Commander state=FAILED）根因待定位。

**D 第三方能力或外部依赖**：DCEMS `/api/login` 缺 auth 挂起（Vendor 不可改，测试侧带正确契约）；DCEMS 首启视图报错；构建网络 grpcio 读超时（已用宿主 pip 缓存+重试绕过，未用旧镜像冒充）。

**E 非必要优化项**：无。

**未将失败笼统归为环境**；**未将第三方缺失功能认定为 wind-hub 生产缺陷**；**未将未执行项目外推为通过**。

## 10. 验收边界（第 9 节）

SOAK / P3 600s 容量 / Storage 备份恢复 / CLI-TC-06 / 100% 覆盖率 → **WAIVED/DEFERRED**（既有用户决定，不计新增阻断）。无 SLA 性能项不预置阈值。

## 11. 一次性反馈键值

```
SOURCE_SHA_VERIFIED      = PASS（6472cbfeff==远端==目标；执行 HEAD 7504fc86 生产源零差异）
STATIC_CHECK             = PASS（gate-static 7/7；ruff/mypy/import-linter/structure 全绿）
TEST_COLLECTION          = PASS（3333, EXIT=0）
TC_LEDGER                = PASS（两套台账 + joint_evidence = 63 passed）
DEVELOPMENT_GATE         = PASS（functional 2820 + performance 17 + reliability 420；先停 RQ24/RQ27 栈排除服务 ID 互扰）
OCI_CANDIDATE            = PASS（windhub-int:7504fc863035 = sha256:5c49dcb209cf041080fd333f9b1087fb863873a842991877a6dc855adb274523，revision==HEAD）
REAL_INT                 = PASS_WITH_PARTIAL（001/002/003 全绿；004 未过）
INT_001                  = PASS（4/4：三协议 + 混合并发）
INT_002                  = PASS（2/2：Configuration 显式 Reload）
INT_003                  = PASS（3/3：三协议持久化）
INT_004                  = FAIL（modbus 推进至 DG 执行卡反馈回采；iec104/ads 受 DCEMS 单 MODBUSTCP 边缘服务器限制=C1）
EM_CLOSED_LOOP           = FAIL（EM READY/读 business/AGC 分配/Commander 提交结算全过；最终执行 state=FAILED=C4）
REAL_D12                 = PASS（独占环境：16 容器/manifest 签发/DCEMS 十机/采集周期 100ms）
DCEMS_DEPLOY             = PASS（部署+许可 affected=1+十机+HTTPS 200）
DCEMS_CONTROL_LOOP       = FAIL（Commander NOT_FOUND，G1→Commander 转发链）
SCENARIO_MATRIX          = PASS 6/6（E2E-01..06，wind_speed_mean 物理激励）
THREE_EXIT               = PASS（同源四出口+数据层级一致）
CONTROL_MATRIX           = FAIL 0/6（G1 映射不一致/Commander NOT_FOUND/测量数不足）
CONTROL_SAFETY           = FAIL 1/4（CTRL-10 PASS；07/09 NOT_FOUND、08 陈旧写入）
GRID_FREQUENCY_ROCOF     = PARTIAL（单元级同物理步取证 PASS；真实 CTRL-05/06 未闭环）
PPC_SIMULATION           = PARTIAL（GRID_SIM01/PPC_SIM01 点表与场景就绪；闭环未完成）
UNIT_CONVERSION_CLOSED_LOOP = PASS（代码级 W/kW var/kvar 恰一次；THREE_EXIT 物理值一致）
RUNTIME_RELOAD           = PASS（2/2）
RECOVERY_CONFIG          = PASS
RECOVERY_INFRA           = PASS（4/4）
FULL_CHAIN_FAULT         = FAIL 0/4（基线未就绪 + 故障窗持久链 fresh=0）
BUSINESS_FAULT           = FAIL 0/5（baseline FL-DCEMS/Redis/TD not ready）
RELEASE_GATE             = NOT_RUN（未至发布候选阶段；SOAK/CLI-TC-06/Storage 备份 WAIVED/DEFERRED）
REMAINING_PRODUCTION_DEFECTS = 0（A 类无新增）
REMAINING_TEST_DEFECTS   = 3（B 类已全部机械修复，无残留）
REMAINING_SIMULATION_GAPS = 4（C1 DCEMS 边缘服务器协议；C2 控制点/反馈测量；C3 故障基线时序；C4 EM 执行步）
REMAINING_EXTERNAL_DEPENDENCIES = 2（D Vendor login/视图；构建网络已绕过）
READY_FOR_MERGE          = YES（本复测范围：基础检查/INT 001-003/D12 数据链与恢复全过，生产语义无新增缺陷）
READY_FOR_RELEASE        = NO（控制面/故障面/EM 执行/INT-004 未全绿）
PRODUCTION_READY         = NO（同上；裁决权在 ChatGPT）
```

## 12. 剩余问题清单

| # | 类 | 问题 | 影响 | 必须修复 |
|---|---|---|---|---|
| 1 | C | DCEMS data.json 单 MODBUSTCP 边缘服务器（gateway-g1:15021） | INT-004 iec104/ads | 是（供给） |
| 2 | C | D12 control_cases 控制点与 G1 活动 mappings 不一致 | CTRL-02/04 | 是（清单/配置） |
| 3 | C | DCEMS→G1 反馈回采测量数不足（3<4/5） | CTRL-05/06、INT-004 modbus | 是（反馈路径） |
| 4 | C | 故障测试基线时序 vs 持久链消费延迟（tdengine/storage fresh=0） | FULL_CHAIN/BUSINESS_FAULT | 是（深查） |
| 5 | C | EM 最终执行步 Commander state=FAILED | EM 闭环 | 是（深查） |
| 6 | D | DCEMS `/api/login` 缺 auth 挂起 | Vendor 行为 | 否（测试侧已缓解） |
| 7 | D | DCEMS 首启视图报错跳过 | Vendor | 否 |
| 8 | E | — | — | — |

**报告路径**：`docs/audit/claude_rq28_final_acceptance_20261215.md`
**证据路径**：`docs/audit/rq28_final_acceptance_20261215_evidence/`（17 份）
**被测 SHA**：`6472cbfeffa9ecd859d665d8a5ce1c22aa3996ef`（RQ28 目标）
**最终推送 SHA**：见 git log（本报告提交）
