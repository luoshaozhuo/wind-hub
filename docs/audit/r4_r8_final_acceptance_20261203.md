# wind-hub R4–R8 集中独立验收与最终复测报告

日期：2026-12-03。执行：Claude Code 独立验收（一次性集中交付，未分阶段移交）。
正式状态使用 PASS / FAIL / BLOCKED / NOT_RUN；跳过、环境缺失不计 PASS。

## 0. 总裁决

**READY_TO_MERGE = NO**

- 可执行的静态门禁与全部非 E2E 测试适用项已通过（见 §4/§5）。
- 关键阻塞未关闭：完整 E2E（48 节点）**BLOCKED**（当前 SHA 核验实栈清单缺失、
  DCEMS Vendor 许可/工业网络不可得，与前两轮独立复测同一阻塞面，见 §6）；
  设计必测 TC 维持 **MISSING ×2**（XMOD-TC-002-01、R-5，见 §7）；
  R4 审查遗留 **P1 ×1**（Sink Modbus 实时出口设计要求但未接线，见 §3.2）；
  R7 设计一致性差异 **D-1 待人工裁定**（DCEMS 控制入口侧 G1/G2 错位疑点，见 §8.1）。
- 按任务第 9 节裁决规则：全部适用必测项通过且关键阻塞关闭才可 YES——不满足。

## 1. 工作基线与 Git 状态

| 项 | 值 |
|---|---|
| 任务给定开发交付 HEAD | `696b37d6b19c5cffb44c95f22575618e961628c7` |
| 开始时实际 HEAD | `e769675fcfe8b56f063c45f2948b678ffc845e44` |
| 基线偏差说明 | `696b37d6b` 是 `e769675fc` 的直接父提交；`e769675fc`（“clean 删除空文件及空文件夹”，−2595 行孤儿测试助手/空文件）为同分支清理提交且已同步远端，工作树干净。全部测试证据统一建立在单一连贯源码之上，未混用 SHA |
| 实际测试源码 SHA | 静态与测试执行统一基于 `2d4e41446`（最终套件基于其后的报告提交，见 §10） |
| 最终 HEAD | 见 §10（含报告提交） |
| 分支 | `refactor/r4-r6-cleanup-closure-20261203`（保持原分支，未建 PR/未合并/未 rebase/未 force push） |

本轮新增提交（均由本次验收产生）：

1. `cbfed2603` — 标准 SQLite 实物迁移（9 Service ID 归位）
2. `058791bed` — 静态门禁全绿 + 测试收集阻断修复（119 文件）
3. `2d4e41446` — 4 个已知工具链测试失败关闭 + CI 选择器缺口修复
4. （本报告提交，见 §10）

## 2. 标准 SQLite 实物收口（PASS）

使用既定程序 `deploy/align_standard_seed.py`（未重设计数据模型、未删历史业务数据）：

```text
python deploy/align_standard_seed.py --source deploy/windhub_configuration.sqlite3 --apply
→ Standard Seed verified and applied; 9 Service IDs normalized
python deploy/align_standard_seed.py --source deploy/windhub_configuration.sqlite3 --verify
→ Standard Seed verified
```

| 项 | 迁移前 | 迁移后 |
|---|---|---|
| Blob SHA256 | `b21e7ff8293a3935861deae78aff2a09357d21923d95f0b539813db797250aa7` | `5e94c31e26a67cb65e1f5a4a3f0f0d73e394bc557318fbe751aef0695f642c99` |
| 文件权限 | 644 | 644（保留） |
| integrity_check / foreign_key_check | ok / 无违例 | ok / 无违例 |
| Schema | 45 表 / 56 Trigger / 17 View | 45 / 56 / 17（不变） |
| meta_db_version / revision | 1.0.0 / (1, 0) | 1.0.0 / (1, 1) |

验证序列全部通过：

- 9 个 Service ID 归位：`collector-realtime/collector-reliable/sink-main/storage-main/
  commander-main/gateway-g1/gateway-g2/data-generator` 全部位于 simulation Farm
  （storage 经 `serv_storage_farm` 归属）；Collector `realtime/reliable` 通道区分正确。
- 非 simulation Farm 数据零丢失：farm-a 三实例保留为 `collector-farm-a/commander-farm-a/
  data-generator-farm-a`，farm-a 设备 10 台、点表 239 点/10 组/10 表、4 个 sink 完整。
- 引用闭包零孤儿：inst_device→dev_group/dev_farm/dev_model、task_*→inst_device/服务、
  pt_point_ext_*→pt_point、pt_member→pt_point 等全部 0 违例。
- 标准 Service ID 与 Compose `SERVICE_ID` 默认值逐一吻合（collector-realtime、
  collector-reliable、sink-main、storage-main、commander-main、gateway-g1/g2、data-generator）。
- 任务闭包：task_collector=3、task_delivery=3（ems_redis/history_kafka/gateway_view 三出口）、
  task_commander=2、task_data_generator=1、task_gateway=6（g1×1/g2×5），全部重绑至新身份。
- 二次 `--apply`：0 变更、Blob SHA 不变、修订号不动（幂等成立）。
- 回归测试：`test_align_standard_seed.py` 4 项全绿（含以触发器安全时序构造发行形态输入的
  迁移保真测试与幂等/规范形态不变量）。

## 3. R4 生产代码独立审查

审查范围：Core、Contracts（除生成物）、Configuration、Collector、Commander、Sink、
Storage、Gateway、Data Generator、CLI、deploy/scripts 入口；调用图证据驱动，
未按 `old_/current` 关键词删除代码（Commander fencing `old_instance`、PyModbus 3.15
`old_simulator` 判为真实语义保留）。

### 3.1 审查中发现并已修复的生产缺陷

| 缺陷 | 证据 | 修复 |
|---|---|---|
| **P1** Storage 原生备份验证必崩 | `tdengine_backup.py:240` 对 `list_device_bindings()` 返回的普通元组做 `.wind_farm_id` 属性访问（同文件 197 行正确用 `[0]`）——首次执行即 AttributeError，备份一致性验证断裂 | 改索引访问（`058791bed`） |
| **P1** CLI 交互壳异常路径 AttributeError | `cli/main.py` except 子句引用 `typer._click` 不存在的 `exceptions.Exit`/`Abort`（typer 0.27 实测：`typer._click.exceptions` 无 Exit/Abort）；且 `standalone_mode=False` 下 Exit 不外抛而以返回值给退出码——原“Command exited with status”分支为死代码 | 改抓真实 `typer.Abort`，退出码经返回值上报（实测 3→返回 3） |
| **P1** 测试收集整体阻断 | `tests/core/conftest.py` `_LEVEL_MARKERS` 缺冻结范围标记 → 已声明 `module` 的 Core 测试被回退追加 `unit` 双范围 → 根 conftest 校验直接 abort 全收集（exit 4，2122 零执行） | 补 `module/cross_module/e2e`（`058791bed`） |
| **P1** 双目标 marker 违规 | `test_soak.py` 同时挂 `performance`+`reliability` | 按 600s 长稳语义收敛为 `reliability` 单目标（容量工况由 test_capacity 承担） |

### 3.2 审查发现的未关闭缺陷（保留证据，不越权重构）

| 级别 | 发现 | 证据 | 处置 |
|---|---|---|---|
| **P1** | **Sink Modbus 实时出口未接线**：设计明列「Redis、Modbus 和 Gateway 实时输出」（Sink_Service_软件设计_v1_91.md:456），标准 Seed 存在 `inst_sink` 行 `modbus_view`（`target_type=modbus_tcp`）与 `inst_sink_ext_modbus` 行；但 `realtime_runtime._target_writer` 仅分发 redis/gateway，`ModbusOutput`（realtime_adapters.py:784，只读 Modbus TCP Server，实现完整）零引用——任何 modbus_tcp 目标的 Delivery 将抛 “unsupported realtime target”。当前 Seed 无 task_delivery 指向 modbus_view，故现网未触发 | 设计:456、Seed `inst_sink`/`inst_sink_ext_modbus`、`_target_writer` 分发 | 接线属跨模块业务语义变更，未获批准不实施；移交裁决 |
| P2 | Commander 诊断并行实现零接线：`CommanderDiagnostics`/`TcpProbePort`/`TcpProbe`/`DiagnosticReport`/`DiagnosticStep` 零调用方；Commander gRPC `Diagnose` 为内联实现（设计 §13 未要求 TCP 探测阶段） | 调用图零引用、service.py:172 内联实现 | 台账移交（死码候选，删除需批准） |
| P2 | Data Generator `Diagnostics` 类（inbound/diagnostics.py:49）零调用方 | 同上 | 台账移交 |
| P2 | `request_ip()`/`_request_ip` ContextVar 只写不读残迹（modbus/access.py） | setter 在用、getter 零引用 | 台账移交 |
| P2 | `pytest.mark.contract` 未注册（tests/core/conftest 动态添加，每次运行 PytestUnknownMarkWarning）；属旧分类迁移前“暂时保留”形态 | 收集警告 | 台账移交 |

CLI 16 个“零引用”命令经核验均为 Typer 装饰器注册的活代码（`@deployment.command("up")` 等），非死码。
异常/超时/取消/重试/资源释放、线程/异步/跨进程边界按项抽查（B904 显式异常链、
`asyncio.shield` 排水路径、RLock 序列化装饰器等）未见新增缺陷；import-linter 19 项
分层契约全 KEPT。

## 4. R8 集中静态检查（PASS，最终测试源码 SHA 上）

| 门禁 | 结果 | 证据 |
|---|---|---|
| Ruff check | **PASS** | `All checks passed!`（初测 162 → 0：I001×110、E501×92、N802×37、F401×34、F811×12、B904/B905/N818/UP/SIM） |
| Ruff format --check | **PASS** | `629 files already formatted`（95 文件机械重排） |
| mypy strict | **PASS** | `Success: no issues found in 305 source files`（初测 120 → 0） |
| import-linter | **PASS** | `Contracts: 19 kept, 0 broken` |
| Protobuf 生成一致性 | **PASS** | `scripts/generate_rpc.py --check` 入库绑定=重新生成 |
| RPC 契约一致性 | **PASS** | tests/contracts 全量在 §5 套件内通过（含 RPC surface/D10 矩阵/Vendor 契约） |
| 测试目录检查 | **PASS** | `Test structure PASS: 217 test files, canonical functional directories`（无 tests/current_*/tests/src/、无 .d10_* 根残留） |
| pytest collect-only | **PASS** | 2122 tests collected，exit 0（初测 exit 4 被收集期 marker 校验阻断，已修） |
| Marker 唯一性 | **PASS** | 根 conftest 强制 1 范围×1 目标，全收集零违例 |
| CI 路径和命令映射 | **PASS（含修复）** | ci-static/ci-fast/ci-pr/ci-release/ci-performance/ci-hardware/ci-qualification 命令与 ci_gate/ci_scope 对表；补上 ci-static 缺失的 Seed 校验步骤、修 collector/commander 配置路径→system 套件触发缺口 |
| SQLite Seed 校验 | **PASS** | `Standard Seed verified` |
| Compose 配置校验 | **PASS** | `docker compose -f deploy/compose.yaml config --quiet` |
| Git 工作树和废弃产物 | **PASS** | 工作树干净（除本报告外）、check_test_structure 无废弃产物 |

修复原则遵守：未扩大 ignore/skip/xfail、未削弱门禁。N802 按既有 gRPC servicer 分类
（8 文件模式）补齐 3 个遗漏文件，37 个方法名已逐一比对生成 `*_pb2_grpc` servicer
全为框架强制名（重命名会破坏 gRPC 分发）；SIM118 未采纳自动修复（实证 `sqlite3.Row`
的 `in` 为值成员语义，直接采纳会引入 bug），改键列表绑定保持语义。

## 5. pytest 收集数量与测试结果

| 项 | 基线（开始时） | 最终 |
|---|---|---|
| 收集总数 | 2122（exit 4，收集后段被 marker 校验 abort） | 2122（exit 0，分母不变） |
| 测试文件 | 217 | 217 |
| 参数化实例/业务断言 | — | 零删减（全部修改均为格式/类型/夹具/断言语义对齐） |

非 E2E 全量（unit/module/cross_module，含真实 Kafka/TDengine/NATS/Redis 服务测试）：

```text
（第二轮）4 failed, 1990 passed, 80 skipped in 232.91s
（最终轮）0 failed, 1996 passed, 80 skipped in 234.51s   ← 1990 + 4 修复 + 2 新增不变量
```

4 个失败的归因与关闭（即前轮台账“4 工具链红”）：

1. `test_seed_alignment_preserves_source_and_all_foreign_keys` — RELATED：标准 Seed 已
   规范化后 `--output` 迁移语义前提消失；重写为发行形态夹具（触发器安全逆向重命名）
   + 规范/幂等新不变量。
2. `test_collector_configuration_triggers_system_acquisition` — CI 选择器真缺口
   （collector 配置路径未触发 system-acquisition）；修 ci_scope 映射。
3. `test_dependency_change_runs_broad_backend_tests` — 显式 D10 锚点被父目录折叠的
   断言对齐收集现实（目录仍收集分母守卫）。
4. `test_overlapping_paths_collect_siblings_and_duplicate_module_names` — 合成夹具缺
   functional marker 被选择器筛除；夹具补 marker。

## 6. R9 动态测试：全链路真实性与三出口（BLOCKED）

完整 E2E（tests/e2e，48 节点）状态：**BLOCKED**（不计 PASS、不从正式分母剔除）。

- `live_e2e` 夹具要求 `WIND_HUB_D12_MANIFEST` 指向隔离、核验过的实栈清单，并以
  `manifest.source_sha == git rev-parse HEAD` + 各第一方容器 OCI digest + Vendor 镜像
  digest 逐一对钉（tests/e2e/conftest.py:39-148）。本机无当前 SHA 的核验清单。
- 现存 d12 实栈（business 9 容器 + config + DCEMS Vendor server/db）为 2026-12-02
  部署，`manifest-summary.json` 实证其 `source_sha=5177cc0f…`（旧基线）、
  first_party 镜像 `sha256:601752e7…`——与当前 HEAD 不符，其证据不可复用为本轮结果
  （夹具设计恰在拒绝此类混用）。
- 阻断语义实证：`pytest tests/e2e/test_three_exit.py::…` → `ERROR …
  BLOCKED: set WIND_HUB_D12_MANIFEST to an isolated, verified live stack manifest`。
- 测设 §7.6/§11 与前两轮独立复测（docs/audit/r4r5_independent_retest_20261203.md:124、
  e2e_design_r3_closure_independent_test_20261203.md:121）记载同一阻塞面：真实
  DG→G2→Collector→NATS/JetStream→Sink 三出口与 DCEMS→G1→Commander→G2→DG 控制反馈
  需真实 DCEMS Vendor 许可与工业网络条件，本环境不可得；零 Mock/Fake/Stub 替代。
- 因此 NO_MOCK_FULL_CHAIN、三出口独立对账、控制闭环因果证据本轮为 **BLOCKED**；
  非 E2E 层的真实分段证据（真实 NATS/JetStream puback、真实 Kafka→Storage 消费恢复、
  Redis 实时读写、TDengine 宽表读回）已由 §5 套件覆盖。
- **证据链诚信声明**：现存旧 d12 栈可通过把清单 `source_sha` 填成当前 HEAD 来“骗过”
  夹具的逐项断言（夹具不校验镜像与源码的构建对应关系），但那会把 12-02 旧镜像的
  结果冒充为当前源码证据——本轮明确**不做**此类混用；有效 E2E 证据必须在当前
  测试源码 SHA 上重建镜像、重部署并重建清单后重新取得。

## 7. R6 测试体系验收与必测 TC 对账

冻结目录/退役结构/根残留/收集/Marker 唯一性：PASS（§4）。正式 TC 对账
（来源：跨模块测试设计 v0_60 表 7-1/§7-§9/§11 + 总设 v1_42 第 9 章，共 76 项）：

| 分组 | 总数 | PRESENT | MISSING | AMBIGUOUS |
|---|---|---|---|---|
| 主 TC（XMOD+E2E-TC） | 40 | 36 | 1 | 3 |
| §7.3/§7.4 专项 | 19 | 12 | 1 | 6 |
| §11 裁决项 | 7 | 7 | 0 | 0 |
| 总设第 9 章门禁 | 10 | 3 | 0 | 7 |

MISSING 逐项裁决（维持 MISSING，测试建设缺口，非生产缺陷）：

1. **XMOD-TC-002-01**（Configuration→业务显式 Reload 整链）：行为已被模块级
   （core/lifecycle/test_runtime_reload.py）与 E2E（test_runtime_reload.py）覆盖，
   设计要求的 cross_module 独立整链套件未建立（测设 §9.2 明示“未逐项定义的成员为
   MISSING，不得按区间记作已实现”）。裁决：**维持 MISSING，移交后续测试建设**。
2. **R-5**（Redis TTL/过期）：全 tests/ 无 TTL/过期断言。裁决：**维持 MISSING**。

AMBIGUOUS 16 项裁决归三类：①部分覆盖可接受（XMOD-001/003/004 真实分段已测、整链在
E2E BLOCKED 面下无法取证；S-4/S-5/S-8/R-6/R-9 模块级+e2e 隐式）；②工具化缺口
（TA-9.4/9.6/9.8/9.9/9.10/9.11 的全量 TC↔nodeid 自动互检与分母缺失检测无常驻实现，
P2）；③§8.3 反例集 4 类构造反例（交换设备/错字序/旁路直写/输出回环）无对应测试
（测试建设缺口）。

## 8. R7 设计一致性验收

核对链：设计要求 → Contracts/配置 → 生产实现 → 测试用例 → 验收证据。
以下 8 个重点面由本轮独立实证；逐模块文档核对附表见 §8.1。

| 核对要点 | 结论 | 证据 |
|---|---|---|
| Configuration SQLite | 一致 | §2 全序列：45 表/56 Trigger/17 View 与设计 schema 对表、原子替换+修订号递增、幂等、FK 闭包零孤儿；schema/资源/任务表（serv_*/task_*/pt_*/inst_*）与 Configuration_Service 设计数据模型逐类对应 |
| 业务启动 | 一致 | `windhub_entrypoint.py` 角色分发（Configuration 角色强制 `--config /opt/wind-hub/deploy/configuration.yaml`，E501 修复未改语义）；各服务 main 以 `get_runtime_config(bootstrap, SERVICE_*)` 拉取权威配置后启动，`RestartRequiredError` 家族映射 `RESTART_REQUIRED` 结果码 |
| CLI/Compose | 一致 | deploy/compose.yaml 8 个 `SERVICE_ID` 默认值与 Seed 标准身份逐一吻合；`docker compose config` 校验 PASS；CLI 命令树经 Typer 注册（config/service/deploy 三组） |
| Sink 三出口 | **差异 ×1** | Redis 实时（`RedisOutput` 接线 ✓）、G1→DCEMS（`GatewayOutput` 目标隔离变量空间 ✓）、Kafka→Storage（reliable→`kafka_wire`，`_require_protocol` 边界校验 ✓）；**Modbus 实时出口设计要求（设计:456）但未接线**（§3.2 P1） |
| Storage 宽表 | 一致 | `WideSchema`/宽表摄取→TDengine 路径由真实服务测试覆盖（§5：`test_kafka_real` 消费恢复/重放、宽表聚合/查询/质量位图单测+模块测试全绿）；`tdengine_backup` 原生备份验证缺陷已修（§3.1） |
| Gateway G1/G2 | 一致 | Seed 角色映射实证：G1=`gateway:gw-g1-wtg`（inst_sink_ext_gateway）、task_gateway g1×1（控制面）/g2×5（数据面）；G2 采集/仿真执行链经 commander `test_gateway_simulation_session` 段覆盖 |
| Commander 控制 | 一致 | fencing `old_instance` 语义保留；`RestartRequiredError` 控制重启边界（collector/commander/storage/DG/gateway/sink 六服务同构）；T1/T2/T3 持久化语义由 commander audit/persistence 测试组覆盖（§5 全绿） |
| 真实 DCEMS 联测 | **BLOCKED** | §6：Vendor 许可/工业网络不可得，前两轮独立复测同一阻塞面 |

## 8.1 逐模块文档核对附表

| 模块 | 核对要点 | 结论 | 分类与证据 | 严重度 |
|---|---|---|---|---|
| Configuration | SQLite 实物 vs 设计 §15（45 表/17 View/56 Trigger、meta_db_version 1.0.0、revision singleton、239 Point/444 Member） | 一致 | 设计 doc:489/503/645 ↔ 实测全对齐；tests/configuration_service/schema/ | — |
| Configuration | 发布语义：UpdateResources 单事务原子+CAS、request_id 幂等、受保护表、无旧 Candidate/Publish/Bundle | 一致 | mutations.py:270-295,363、`_PROTECTED`(:16-20) | — |
| Configuration | §15.10 数据无损清单「4 禁用 Delivery」 | **差异 D-4** | 设计缺陷：文档称 4 条禁用 Delivery，现行 Seed task_delivery=3 条全启用（迁移程序亦按 3 钉死）；早期 Seed 确为 4 禁用，D10 收敛后文档未同步 | P2 |
| 业务启动 | entrypoint 固定角色表、Configuration 钉死 --config 路径、业务角色仅 SERVICE_ID/CONFIGURATION_ENDPOINT | 一致 | windhub_entrypoint.py:6-58 ↔ Configuration_Service doc §8；test_image_entrypoint.py | — |
| CLI/Compose | SERVICE_ID=Seed 身份、Configuration 独立 profile、CLI 排除 Configuration、G1/G2 预检 | 一致 | compose.yaml:56-162、cli/main.py:125,190,232-243 | — |
| Sink 三出口 | Redis/G1-Modbus/Kafka 三出口接线 | **差异 D-2** | 生产缺陷（潜伏）：设计:456 要求 Modbus 出口，runtime 仅接 redis/gateway，ModbusOutput 孤儿；Seed 已备 modbus_view 无 delivery 指向（现网未触发）。协调方判 P1（设计面缺口），R7 判 P2（潜伏）——**移请裁决** | P1/P2 |
| Sink 三出口 | Reliable ACK 语义（Kafka ACK≠TDengine 入库） | 一致 | power_history_sim→history_kafka；test_three_exit.py 自注禁假证据 ↔ Storage doc:300 | — |
| Storage 宽表 | 保留策略（月分区、默认 3 年、KEEP≥3×DURATION） | 一致 | application/config.py:33-51 ↔ Storage doc:406 | — |
| Storage 宽表 | SuperTable 命名 | **差异 D-3** | 设计缺陷：doc:406 同段自相矛盾（「按设备/结构摘要定模型」与 `ads_{device_type}_{protocol_version}` 命名并存）；实现为 `st_{point_table_id}_{data_level}_{fingerprint}`/`tb_{device_id}_{fingerprint}`/`wh_{farm}`（wide_schema.py:141-155）。若命名条款为权威则转判生产缺陷——**需裁定命名条款废止与否** | P2 |
| Gateway G1/G2 | 角色冻结与隔离强制（G1=DCEMS 出口+控制、G2=设备源） | 一致（强制面） | 跨模块测试设计:217、industrial_gateway doc:350/360、cli 预检、同 Farm 触发器 | — |
| Gateway G1/G2 | 真实 DCEMS 控制入口侧 | **差异 D-1** | 测试过时/无法判定：test_dcems_control.py:113 以 G2「protocol write event」为 request_id 锚点，冻结设计为 DCEMS→**G1**→Commander→G2→DG。两种读法：①测试仅以 G2 执行侧事件为**证据锚点**（锚点≠入口，不违角色）；②真实接线终止于 G2（违角色，测试/接线须修）。无实栈无法裁定——**移交人工裁定** | P1（待裁） |
| Commander 控制链 | Fencing、任务生命周期、物理成功判定 | 一致 | service_lifecycle.py:124-198（device-epoch fencing）、test_dcems_control CONFIRMED_SUCCESS+io_settled ↔ doc §14.2/14.4 | — |
| Commander 控制链 | 诊断组件接线 | **差异 D-6** | 生产缺陷：diagnostics.py/tcp_probe.py 零调用方（同 §3.2 P2） | P3 |
| 真实 DCEMS 联测 | CTRL-01..10 真实路径、三末端对账测试面 | 一致（测试面） | test_control_*/test_three_exit/test_storage_* 均带 real_service/docker，§7.6 自报阻塞未过度声称 | — |
| 真实 DCEMS 联测 | 用例↔nodeid 双向追溯 | **差异 D-5** | 无法判定：表 7-1 自标 MISSING（候选实现未核验）但候选测试在案（tests/cross_module/*、test_scenario_matrix 等）；追溯闭环需人工核验 | P2 |

## 9. 修复清单与未关闭项汇总

已修复（全部保留功能/业务不变量/测试覆盖）：§3.1 四项生产/测试缺陷、§4 静态全量
（ruff 162+mypy 120）、§5 四个工具链测试、CI 选择器与 Seed 校验接线、§2 SQLite 实物。

未关闭：
- §3.2：P1 Modbus 出口接线（=R7 D-2）、P2 死码簇×3（=D-6 及 DG Diagnostics/request_ip）、
  marker 注册残迹。
- §6：E2E BLOCKED 面（48 节点，环境/许可阻塞）。
- §7：MISSING×2（XMOD-TC-002-01、R-5）、工具化缺口（TA-9.4/9.6/9.8/9.9/9.10/9.11）、
  §8.3 反例集 4 类。
- §8.1：D-1（DCEMS 入口侧 G1/G2 错位疑点，P1 待人工裁定）、D-3（SuperTable 命名
  条款自相矛盾，需裁定废止）、D-4（「4 禁用 Delivery」文档陈旧）、D-5（表 7-1 追溯
  闭环待人工核验）。

裁决提示（供最终合并裁决参考）：D-3/D-4 属设计文档同步问题（改文档需按 rule-update
治理路径）；D-1 须在真实 D12 接线上裁定后修测试或文档；D-2 须裁定是否补 Modbus
出口接线（跨模块业务语义变更，本轮未获批准未实施）。

## 10. 最终状态

| 项 | 值 |
|---|---|
| 开始时 Git HEAD | `e769675fcfe8b56f063c45f2948b678ffc845e44`（任务给定 `696b37d6b` 为父提交，偏差见 §1） |
| 实际测试源码 SHA | `2d4e41446`（静态与全部测试证据的树状态；其后的报告/证据归档提交仅新增 docs/，不触及 src/tests） |
| 本轮提交链 | `cbfed2603`（SQLite 实物）→ `058791bed`（静态全绿+收集修复）→ `2d4e41446`（工具链失败关闭）→ 本报告提交（docs/audit 报告与 13 件原始日志） |
| 最终 HEAD | 本报告所在提交（git log 首行可查；同步远端后以 origin 为准） |
| 非 E2E 最终计数 | **0 failed, 1996 passed, 80 skipped**（234.51s） |
| E2E | 48 节点 BLOCKED（§6） |
| 工作树 | 干净（全部修复与证据已提交） |
| 远端同步 | 已推送 `origin/refactor/r4-r6-cleanup-closure-20261203`（无 PR、无合并、无 rebase、无 force push） |

**READY_TO_MERGE = NO**（理由见 §0；本报告移交 ChatGPT 执行最终合并裁决）
