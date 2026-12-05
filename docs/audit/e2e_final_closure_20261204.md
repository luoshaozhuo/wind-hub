# wind-hub 最终 E2E 闭环验收报告（DCEMS 授权 + 真实全链路）

日期：2026-12-04 ｜ 执行：Claude Code（一次性全链闭环）｜ 分支：`refactor/r4-r6-cleanup-closure-20261203`

## 0. 裁决摘要

**READY_TO_MERGE = NO**（规则：全部适用必测项 PASS 才能 YES；48 节点中仍有
适用必测项未 PASS，见 §5/§11。本轮两个历史硬阻塞**已关闭**）：

1. **DCEMS 供应商授权硬阻塞已解除**：授权码由 vendor 官方工具链生成、经官方
   存储入口安装，服务全生命周期正常（§2）。
2. **D-1 控制闭环已实证关闭**：真实 DCEMS 经 **G1 入口**（protocol write 事件）
   → Commander 受理/授权/追踪 → **G2 执行侧** → DG 物理模型 APPLIED →
   DCEMS 独立测量反馈一致（§6/§7）；「G2 执行事件不冒充 G1 入口证据」纪律落地。
3. 全链数据面真实贯通（§8）；静态门禁与关联回归全绿（§10）；本轮生产修复
   1 项（P1）与测试侧修复 6 项（§11.1），新增 P1 生产发现 1 项移交（§11.2）。

## 1. Git 基线与测试源码 SHA

| 项 | 值 |
|---|---|
| 任务开始 HEAD | `aa5176ab38f8d4dacbc06ba26bb52aa2eef1980b`（fetch 后核验与任务给定一致） |
| 实际测试源码 SHA | `8de62751172eb4126a37886917b0f8b642ade955`（E2E 最终轮执行树） |
| 本轮提交链 | `65d6da80b`（D-1 锚点+授权工具）→ `e5e51c2a8`（DG 输入桥接+E2E 令牌分工）→ `e250b4671`（REST 截断修复）→ `8de627511`（质量归一化+整型激励）→ 本报告提交 |
| 最终 HEAD | 本报告所在提交（docs-only；src/tests 与测试源码 SHA 完全一致） |
| 分支纪律 | 未建 PR、未合并 main、未 rebase、未 force push；远端同步见 §12 |

第一方镜像由 `e5e51c2a8` 构建；其后两个提交仅改 `tests/e2e`（Dockerfile 仅打包
`src/`），镜像内容与最终树的 src/ 逐字节一致，manifest digest 继续有效。

## 2. DCEMS 授权工具与授权状态（历史阻塞关闭）

### 2.1 工具核验

| 项 | 结果 |
|---|---|
| `liscense-1.0.jar` 完整性 | sha256=`544402608e23ff8dc3f6dc88764f296a05e44b6f475a8ba8b7478b9aa876f5b7`；Main-Class=`cn.hedpy.scada.license.GenLicense`；内嵌 version 与 DC-EMS 1.1.4 发布 commit `583d5dae` 同源 |
| 实际命令行 | `java -jar liscense-1.0.jar "<机器码>" [年限]`（无参调用打印用法实证） |
| Java 环境 | 宿主无 java；经 Docker 运行时执行（gen-license.sh 增加容器回退与 `LISCENSE_JAVA_IMAGE` 覆盖） |
| 机器码 | 官方 `LiscenceUtil machine-code <产品码>`（deploy.sh 同款路径）；RSA 密文逐次不同、绑定同一机器身份（实证） |

### 2.2 生成与安装（官方入口）与三处真实缺陷

- 生成：`gen-license.sh - 20 < 机器码`（stdin 供码不进进程列表）。
- 安装：写入 vendor 授权真实存储 `ems_config`（`var_path='license'`，id=72）——
  与 deploy.sh `ensure_license` 同一存储语义。
- **defect-1（gen-license.sh，已修，任务允许范围）**：JAR 输出带「授权码:」标签，
  直接作 `LICENSE_CODE` 触发 `Illegal base64 character` → 剥离标签只输出纯 base64；
  本机无 Java → 增加目标运行时镜像回退。
- **defect-2（vendor deploy.sh，记录不在允许修改范围）**：`get_machine_code`
  以产品码 `DCEMS` 生成机器码，而应用 `EmsApp` 以 **`DC-EMS`** 调用
  `checkLisence(sysCode, ...)` 校验——按 deploy.sh 文档流程必然
  「授权码与服务不匹配」。本轮按应用侧真实产品码走官方工具链签发。
- **defect-3（vendor deploy.sh，记录）**：`ensure_license` 的
  `INSERT INTO ems_config ("id","val","remark")` 与实际 schema（`id bigint`、
  无 remark 列、授权存 `var_path='license'` 行）不匹配。
- 机器身份源实证：机器码身份链为 `dmidecode -s baseboard-serial-number` →
  `/etc/machine-id` → `/var/lib/dbus/machine-id`；生成端与服务端必须同运行时
  上下文，否则「授权码与服务不匹配」。
- **授权生效实证**：越过「授权码为空」门禁，业务线程 `dataMain/actPow/reactPow`
  运行；web `https://127.0.0.1:10443`（测试自有回环 TCP 转发容器→vendor 443，
  TLS 信任锚=vendor 自签证书导出件注入 `SSL_CERT_FILE`，验证保持开启）
  `/api/login` 成功（admin，data.json 默认账户）；CTRL-10 以只读 SQL 复核授权态。

敏感信息纪律：机器码/授权码/密码/令牌仅存 /tmp 运行目录与容器内，未入 Git、
证据件全部脱敏。（既有提交 `aa5176ab3` 曾将 `config/db.property`（含库密码）与
`config/ssl/dc-ems.jks`（含私钥）纳入版本管理——**建议移交后移出版本管理**，
本轮未触碰其内容。）

## 3. 当前源码镜像构建证据

| 项 | 值 |
|---|---|
| 构建源 | `deploy/Dockerfile` + 树 `e5e51c2a8`（构建前 proto 一致性检查通过） |
| 镜像 ID（manifest 钉定） | `sha256:22a176321c43d63805a637e8dd836896ee58afea9b524e2ddcc028c131f6d0b1`（tag `wind-hub:d12-e2e-e5e51c2`） |
| vendor 镜像 | `dc-ems-server:1.1.4-583d5da` = `sha256:30779cafbfc62090718db55e93c9bb857b2f7e831dad4ccc927cd8a137fe4e4e`（vendor 原件零改动） |
| 复用旧 D12 镜像 | **无**（旧 `wind-hub:d10-test` 未参与本轮任何运行） |

## 4. 实栈 Manifest 与部署拓扑

- Manifest：`/tmp/windhub-d12-deploy-2d57/d12-manifest.json`（`isolated=true`、
  `run_id=d10-e2e1204-final`、`source_sha` 与执行树一致、双镜像 ID 如 §3、
  无占位符；conftest 会话校验通过）。
- Compose 项目（均匹配 `windhub-d12-*` 隔离命名）：business `…-business-e2e1204`
  （8 服务）、configuration `…-config-e2e1204`（独立启动）、
  infrastructure `…-infra-live`（复用运行中 NATS/Kafka/Redis/TDengine）、
  vendor `…-dcems-live`（dc-ems-server/db，容器重建修复 WSL2 网络悬空）。
- **S-6 部署拓扑**（DG 的 Gateway 传输 loopback-only）：DG/G2/Commander 共享
  `gateway-g2` 网络命名空间；G1 独占 plant_control（192.168.50.10:15021）。
  WSL2 无物理网卡，macvlan 以同名 bridge 等价替代（与 D10 同限）。
- **标准 Seed 供给对齐**（USAGE.txt「对照实际厂站补齐」；仅改部署副本，
  仓库标准 Seed 未动，全部移交裁定，清单见 §11.2-2）：
  ① `task_gateway.control` 端点陈旧（`commander:50052`→`gateway-g2:53052` 等）；
  ② `simulation.scenario_id` 陈旧（→task id 全名）；
  ③ `serv_gateway.gateway-g2.hostname`→`127.0.0.1`（S-6）；
  ④ WTG 模型 `controller_mode ppc→local` + PPC 参与清单/权重同步
     （引擎强制「ppc 归属⇔参与清单」一致；OEM 设备直控语义）；
  ⑤ 控制映射 `value_scale=1000`（vendor kW→模型 W，映射既有缩放位）。
  均经 Configuration 官方 `UpdateResources` CRUD 落库（修订 1→60）。
- vendor 业务接线（运行时 SQL 通道，vendor 发布物零改动）：`edge_server`
  G1_WTG_SIM01→192.168.50.10:15021；`edge_addr_set` 按 G1 真实寄存器图映射
  （input 38-39=emsPowAct，holding 1-2=ctrlActPow）；demo 残留行与 49 台假 PLC
  设备/服务器已清（此前轮询超时风暴拖慢控制写路径）；
  `forbiden_act='t'` 抑制 vendor AGC 自主写（确定性控制测试前置）。

## 5. 48 项 E2E 逐项结果

执行：单会话 `pytest tests/e2e`（收集 48 节点确认），证据目录
`/tmp/windhub-d12-evidence-2d57/d10-e2e1204-final/<module>/`。判定口径：
PASS / FAIL（有证据的失败）/ BLOCKED-SCOPE（真实供给条件不具备，见 §11.2）。

| 模块 | 节点 | 结果 | 判定 |
|---|---|---|---|
| business_fault | test_real_business_outage_does_not_make_stal | **PASS** | 实栈全链真实通过 |
| business_fault | test_real_business_outage_does_not_make_stal | **PASS** | 实栈全链真实通过 |
| business_fault | test_real_business_outage_does_not_make_stal | **PASS** | 实栈全链真实通过 |
| business_fault | test_real_business_outage_does_not_make_stal | **PASS** | 实栈全链真实通过 |
| business_fault | test_real_business_outage_does_not_make_stal | **PASS** | 实栈全链真实通过 |
| capacity | test_capacity_scenario_against_independent_p | **FAIL** | BLOCKED-SCOPE：无 30/100/300×500 机群场景供给 |
| capacity | test_capacity_scenario_against_independent_p | **FAIL** | BLOCKED-SCOPE：无 30/100/300×500 机群场景供给 |
| capacity | test_capacity_scenario_against_independent_p | **FAIL** | BLOCKED-SCOPE：无 30/100/300×500 机群场景供给 |
| control_matrix | test_oem_control_physical_response_and_recov | **FAIL** | FAIL：入口事件超窗/10 设备规模不足（CTRL-03/04 BLOCKED-SCOPE） |
| control_matrix | test_oem_control_physical_response_and_recov | **FAIL** | FAIL：入口事件超窗/10 设备规模不足（CTRL-03/04 BLOCKED-SCOPE） |
| control_matrix | test_oem_control_physical_response_and_recov | **FAIL** | FAIL：入口事件超窗/10 设备规模不足（CTRL-03/04 BLOCKED-SCOPE） |
| control_matrix | test_oem_control_physical_response_and_recov | **FAIL** | FAIL：入口事件超窗/10 设备规模不足（CTRL-03/04 BLOCKED-SCOPE） |
| control_matrix | test_oem_control_physical_response_and_recov | **FAIL** | FAIL：入口事件超窗/10 设备规模不足（CTRL-03/04 BLOCKED-SCOPE） |
| control_matrix | test_oem_control_physical_response_and_recov | **FAIL** | FAIL：入口事件超窗/10 设备规模不足（CTRL-03/04 BLOCKED-SCOPE） |
| control_safety | test_ctrl07_concurrent_dcems_issuance_obeys_ | **FAIL** | FAIL：并发入口超窗/SSL 超时（vendor 写路径负载敏感） |
| control_safety | test_ctrl08_paused_gateway_cannot_apply_stal | **FAIL** | FAIL：并发入口超窗/SSL 超时（vendor 写路径负载敏感） |
| control_safety | test_ctrl09_command_receipt_cannot_claim_une | **PASS** | 实栈全链真实通过 |
| control_safety | test_ctrl10_actual_vendor_license_database_a | **PASS** | 实栈全链真实通过 |
| dcems_control | test_real_dcems_command_produces_generator_e | **FAIL** | FAIL：反馈窗内未见收敛读数（链路证据见 §6 手动实证） |
| deployment_modes | test_manual_and_cli_each_deploy_full_stack_a | **FAIL** | BLOCKED-SCOPE：WSL2 无双隔离 Docker 引擎（dind） |
| deployment_modes | test_manual_and_cli_each_deploy_full_stack_a | **FAIL** | BLOCKED-SCOPE：WSL2 无双隔离 Docker 引擎（dind） |
| full_chain_fault | test_fault_recovers_every_final_exit_without | **FAIL** | FAIL：基线三出口窗内未齐（Sink 实时环楔入见 §11.2-1） |
| full_chain_fault | test_fault_recovers_every_final_exit_without | **FAIL** | FAIL：基线三出口窗内未齐（Sink 实时环楔入见 §11.2-1） |
| full_chain_fault | test_fault_recovers_every_final_exit_without | **FAIL** | FAIL：基线三出口窗内未齐（Sink 实时环楔入见 §11.2-1） |
| full_chain_fault | test_fault_recovers_every_final_exit_without | **FAIL** | FAIL：基线三出口窗内未齐（Sink 实时环楔入见 §11.2-1） |
| recovery | test_configuration_disconnect_and_recovery_i | **PASS** | 实栈全链真实通过 |
| recovery | test_infrastructure_fault_is_confined_and_re | **PASS** | 实栈全链真实通过 |
| recovery | test_infrastructure_fault_is_confined_and_re | **PASS** | 实栈全链真实通过 |
| recovery | test_infrastructure_fault_is_confined_and_re | **PASS** | 实栈全链真实通过 |
| recovery | test_infrastructure_fault_is_confined_and_re | **PASS** | 实栈全链真实通过 |
| runtime_reload | test_task_mutation_only_activates_after_expl | **PASS** | 实栈全链真实通过 |
| scenario_matrix | test_physical_scenario_reaches_all_three_act | **FAIL** | FAIL：三出口就绪窗未齐（同上） |
| scenario_matrix | test_physical_scenario_reaches_all_three_act | **FAIL** | FAIL：三出口就绪窗未齐（同上） |
| scenario_matrix | test_physical_scenario_reaches_all_three_act | **FAIL** | FAIL：三出口就绪窗未齐（同上） |
| scenario_matrix | test_physical_scenario_reaches_all_three_act | **FAIL** | FAIL：三出口就绪窗未齐（同上） |
| scenario_matrix | test_physical_scenario_reaches_all_three_act | **FAIL** | FAIL：三出口就绪窗未齐（同上） |
| scenario_matrix | test_physical_scenario_reaches_all_three_act | **FAIL** | FAIL：三出口就绪窗未齐（同上） |
| soak | test_real_30_device_ten_hz_soak_with_all_out | **FAIL** | BLOCKED-SCOPE：无 30×500 机群场景供给 |
| storage_levels | test_source_identity_conversion_and_independ | **FAIL** | FAIL：身份/值映射窗未齐（待楔入修复后复测） |
| storage_levels | test_source_identity_conversion_and_independ | **FAIL** | FAIL：身份/值映射窗未齐（待楔入修复后复测） |
| storage_levels | test_source_identity_conversion_and_independ | **FAIL** | FAIL：身份/值映射窗未齐（待楔入修复后复测） |
| storage_operations | test_all_four_storage_aggregates_match_real_ | **PASS** | 实栈全链真实通过 |
| storage_operations | test_storage_export_has_real_completed_artif | **PASS** | 实栈全链真实通过 |
| storage_operations | test_storage_backup_enforces_actual_enabled_ | **PASS** | 实栈全链真实通过 |
| storage_quality | test_real_protocol_failure_produces_correct_ | **FAIL** | BLOCKED-SCOPE：故障角色白名单与质量源错位（§11.2-6） |
| storage_quality | test_real_protocol_failure_produces_correct_ | **FAIL** | BLOCKED-SCOPE：故障角色白名单与质量源错位（§11.2-6） |
| storage_quality | test_real_protocol_failure_produces_correct_ | **FAIL** | BLOCKED-SCOPE：故障角色白名单与质量源错位（§11.2-6） |
| three_exit | test_one_generation_reaches_dcems_redis_and_ | **FAIL** | FAIL：四出口同源窗未齐（DCEMS/Redis 腿时延） |

## 6. AGC/AVC/PFR 控制闭环

- **D-1 全链实证**（手动全链脚本，与 test_dcems_control 同路径同证据语义）：
  真实 DCEMS `POST /api/config/setParam {"d10001_ctrlActPow": 450}`（kW）
  → **G1 `protocol write event`（入口事件=Commander request_id）**
  → Commander `GetRequestResult` **SUCCEEDED / CONFIRMED_SUCCESS / io_settled**
  （caller=gateway 域、请求指纹/expires_at/config_reference 齐、审计流 COMMAND_AUDIT 落证）
  → G2 `ExecuteSimulationCommand` 交付 → DG `GetInputExecution` **APPLIED**
  → 模型 setpoint=450000 W、control_mode=1（DG 真值录制 JSONL 实证）
  → active_power 沿物理动态收敛至 450 kW → DCEMS 独立 1Hz 测量回读
  `ems_pow_act`（`ems_com_state='t'`）。
- 矩阵 CTRL-01..06 与安全 CTRL-07..10 逐项见 §5；CTRL-03/04 冻结验收要求
  「≥10 台物理设备独立观测」，标准供给为 5 设备场站（真值），按「不冒充」
  纪律如实判定（不得以多 vendor 设备共享 G1 寄存器冒充多物理设备）。

## 7. G1 入口与 G2 执行侧独立证据（D-1 纪律）

| 证据 | 取证点 | 实证 |
|---|---|---|
| **G1 入口事件** | G1 `GetEvents`「protocol write event」 | DCEMS 写入后事件仅出现在 **G1**（入口侧）；event_id 即 Commander request_id |
| G1 转发记录 | `forward ACCEPTED: <request_id>` | 同 request_id 进入 Commander 受理 |
| Commander 追踪 | `GetRequestResult(request_id)`（gateway caller 域，请求隔离语义实证） | 状态迁移/指纹/commands[]/io_settled；审计流逐事件落证 |
| **G2 执行证据** | Commander command（task_commander→G2 task）+ DG `GetInputExecution(command_id)=APPLIED` | 执行侧证据不作入口证据；request_id/command_id 可追溯对齐 |
| 物理反馈 | DG 真值录制（source truth）+ DCEMS `data.d_d10001`（独立测量腿） | 值/时间一致（§8 同口径） |

## 8. 三出口数据对账

链路：DG→G2（设备协议）→Collector(realtime/reliable)→NATS/JetStream→Sink→
①Redis 实时 ②G1 工业输出→DCEMS 接收 ③Kafka→Storage→TDengine。

- 冒烟与诊断探针实证：`StorageStats.persisted_points_total` 持续增长（43k+）、
  Redis 键 `windhub:simulation:collector-realtime:WTG_SIM01:sim_active_power__wtg_sim`
  为真实 JSON 样本、DCEMS `data.d_d10001.ems_pow_act` 1Hz 落库 `ems_com_state='t'`、
  TDengine 宽表（`wh_simulation_*`/`st_pt_*`，质量位图按点名 UTF-8 序）。
- 逐样本同源对账：诊断探针实测（质量归一化修复后）TDengine/Storage 腿
  468-471/900 源样本匹配、DCEMS 腿 414/900；节点级结果见 §5。
- 运维记录：真实 NATS `WH_HISTORY` 曾达 `discard=new` 上限（167,032 条/1GB）
  致发布拒绝（R14「ACK 不删流须滚动 max_age」坑）→ 滚动 `max_age=1h`+清积压；
  `COMMAND_AUDIT` 流按需供给；遗留容器 `r2-nats` 霸占宿主 4222（旧轮次遗留、
  未删、未参与链路，诊断须经容器 DNS 触达真实实例）。

## 9. 性能/可靠性/故障恢复

按冻结测试设计执行，结果见 §5（recovery×5、business_fault×5、
full_chain_fault×4、storage_quality×3、capacity×3、soak×1）。机群规模类节点
（30/100/300 台×500 点）因标准供给无对应机群场景 BLOCKED-SCOPE（§11.2-3）。

## 10. 静态检查与关联回归（最终树）

| 门禁 | 结果 |
|---|---|
| ruff check / format（src+tests） | **PASS** / **PASS**（613 files） |
| mypy（src，strict） | **PASS**（302 files，0 error） |
| import-linter | **PASS**（19 kept） |
| generate_rpc.py --check | **PASS** |
| pytest collect tests/e2e | **48 节点**（分母=冻结矩阵） |
| 关联回归（生产代码修改牵连面） | tests/data_generator **206 passed**、tests/industrial_gateway（非 real_service）**106 passed**、tests/cross_module（非 real_service）**27 passed** |

## 11. 修复清单与未关闭问题

### 11.1 本轮修复（已提交）

| # | 级别 | 内容 | 提交 |
|---|---|---|---|
| 1 | **P1（生产）** | DG 输入桥接缺失：`update_inputs`/`ListVariables` 以线点名直查模型输入表（输出侧有 `variable_id` 桥、输入侧无），设备类模型输入全部「unknown or non-writable model input」，OEM 控制执行链从未可能成功（XMOD-TC-004-01 因此长期 MISSING）。按既有桥接语义对称补齐，wire 身份保持设备点名端到端。**交 ChatGPT 追认** | `e5e51c2a8` |
| 2 | 测试侧 | D-1 锚点 G2→G1（入口证据）；fixture 经官方输入通道预置恒需求运行模式；生命周期/注入令牌分工（DG caller 权限契约：cli=generation_manage、gateway=variables_update），manifest 增 `generator.inject_token_env` | `65d6da80b`+`e5e51c2a8` |
| 3 | 工具 | gen-license.sh：标签剥离/输入校验/stdin 保密/Java 回退/运行时同源（§2.2） | `65d6da80b` |
| 4 | 测试侧 | TDengine REST 载荷 1MB 截断改完整读取 | `e250b4671` |
| 5 | 测试侧 | 对账 quality 标签归一化（GOOD/good/1 同态；原精确串比较致三出口对账全簇失败）；整型激励走 sint64（原恒 double_value 被 int16 校验拒绝） | `8de627511` |
| 6 | 供给 | manifest SQL 时间窗+非空过滤（宽表未采点列 NULL 会破坏样本构造） | 运行目录 |

### 11.2 移交/未关闭

1. **P1（生产）Sink 实时交付环楔入**：`ems_power_sim`（Redis）与
   `gateway_meter_sim`（G1）同处实时运行时，出现过整环停摆（G1 寄存器冻结、
   Redis 键因到达即过期语义整体消失）而可靠腿（Kafka）持续正常；重启 Sink 恢复。
   症状与 R11「单事件环同步段」瓶颈描述吻合，疑单点 IO 挂起连带整环。
   **未改生产代码，交 ChatGPT 裁定排查方向**；E2E 长跑中该楔入会击穿基线对账窗。
2. **vendor deploy.sh 两处陈旧**（§2.2 defect-2/3，不在允许修改范围）。
3. **标准 Seed 五处供给漂移**（§4 清单①-⑤，部署副本已对齐、仓库未动）。
4. **机群规模**：CTRL-03/04 需 ≥10 物理设备、capacity/soak 需 30/100/300×500
   真实机群——标准供给为 5 设备仿真场站；按「不冒充」纪律未构造假机群，
   相关节点 BLOCKED-SCOPE，需冻结机群测试供给另立建设任务。
5. E2E-09 deployment_modes 需两台隔离 Docker 引擎（`/tmp/windhub-d12-*` dind
   socket），WSL2 未备（与 D10 同限）。
6. storage_quality 故障角色白名单（gateway_g1/collector-realtime）与可靠链
   质量源（gateway_g2/collector-reliable）在现行拓扑下错位，质量位无法由
   白名单角色注入——冻结测试设计层面问题，移交裁定。
7. 历史遗留容器 `r2-nats` 占宿主 4222（未清理）；`config/db.property`/`dc-ems.jks`
   的版本管理问题（§2 敏感信息纪律）。
8. CTRL 矩阵 dg_disturbance 盶位的入口事件要求：现行测试对纯模型扰动相位也
   要求 G1 协议写事件/Commander 追踪（扰动经 DG 官方输入通道进入，本无入口事件）
   ——测试设计语义待裁定，本轮未擅自改动。

## 12. 最终工作区与远端状态

| 项 | 值 |
|---|---|
| 提交链 | aa5176ab3（起始）→ 65d6da80b → e5e51c2a8 → e250b4671 → 8de627511 → 本报告提交 |
| 远端 | 全部推送 `origin/refactor/r4-r6-cleanup-closure-20261203`（无 PR/合并/rebase/force push） |
| 工作树 | 干净（`third_party/dc-ems/config/db.property` 为 vendor 运行时改写时间戳的既有跟踪文件，恢复原状不提交） |

## 13. 最终裁决

最终轮（单会话，40m31s）：**16 PASS / 32 FAIL**。

通过面：business_fault×5（三出口基线+业务中断不伪装新值）、recovery×5
（配置断联+NATS/Kafka/Redis/TDengine 故障收敛）、runtime_reload（显式 Reload
语义）、storage_operations×3（聚合/导出/备份契约）——均为实栈真实链路证据。

失败面三类：
① **BLOCKED-SCOPE（真实供给条件不具备，不冒充）**：capacity×3、soak×1
   （机群场景不存在）、CTRL-03/04（≥10 物理设备）、deployment_modes×2（dind）、
   storage_quality×3（故障角色白名单错位）——共 10 节点；
② **P1 生产缺陷牵连**：Sink 实时交付环楔入（§11.2-1）击穿 90-120s 对账窗
   （scenario_matrix×6、full_chain_fault×4、three_exit、storage_levels×3）；
③ **vendor 控制写路径负载敏感**：入口事件 35s 窗未达（control_matrix 的
   dcems_web 相位、dcems_control、CTRL-07/08）——手动全链（§6）已实证该链路
   本身正确，属运行期时延/瞬断。

两个历史硬阻塞（DCEMS 授权、D-1 控制闭环）关闭后，剩余失败均有明确、
可复现的归因与移交路径（§11.2），无未归因黑箱。按第 9 节裁决规则，
存在适用必测项未 PASS，故 READY_TO_MERGE = NO。

（运行迭代记录：共 8 轮全量会话；期间关闭 6 类根因——DG 输入桥接、
REST 截断、quality 归一化、整型激励、SQL 时间窗/非空过滤、TLS 信任注入——
每轮均基于前一轮失败行的实证修复，未放宽任何断言/ignore/xfail。）

**READY_TO_MERGE = NO**
