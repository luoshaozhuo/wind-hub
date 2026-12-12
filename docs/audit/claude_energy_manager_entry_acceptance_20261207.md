# wind-hub EnergyManager 开发前置独立验收报告（Claude Code）

- 审查日期：2026-12-07
- 仓库：`luoshaozhuo/wind-hub`
- 开发分支：`feat/frozen-design-implementation-20261207`
- 冻结设计基线：`main@e4a2236685a4faa95aba5f1c4cbf8dd1fc8e9444`
- 审查方式：实际代码审查 + 静态门禁 + pytest 实测 + 真实 gRPC/协议边界测试 + SQLite 原生校验；不以交接报告作为通过证据。

## 一、Git 基线

| 项目 | 值 |
|---|---|
| 起始 SHA | `779563fb492904f1616a9872150b2621c55393e9`（= 任务书预期基线，无差异） |
| 最终 SHA | 见提交清单（本报告所在提交） |
| 工作区 | 起始 clean；本轮全部变更按问题分类独立 Commit 并推送 |

## 二、设计一致性：PASS（含 2 项待用户裁决的边界问题）

已读取 7 份冻结设计（软件设计模板 v1_19、总体架构 v2_7、Common v1_8、Configuration v2_19、Core v2_19、EnergyManager v2_21、跨模块测试 v2_20）并逐项对照实现。5 份交接报告仅作问题线索使用。

核对结论：
- Common 九项 RPC、Configuration 十一项专属 RPC、EnergyManager 两项专属 RPC 与冻结 Proto 规范一致（详见第三节）。
- `ServiceConfigControl` 契约已退役：proto/生成物已删除，`scripts/generate_rpc.py` 将其列入退役清单并在 `--check` 检测残留。
- Core 不拥有独立 gRPC Service；Common 帧功能（`src/core/infrastructure/common_config.py`）为宿主复用的纯函数，无服务注册。
- `GetConfig` 只回最后成功生效的类型化配置（`common_config.active_config` 读 `manager.current`；Configuration 自身回 `ConfigurationBootstrapConfig`，脱敏、无 `sqlite_path` 字段）；`ReloadConfig` 四态原子语义正确、失败保留旧配置与 Hash；`Watch` 首帧/序号/Gap/容量/鉴权/取消/释放符合 Common v1_8。
- 全局配置版本仅由 `config_hash` 表示；`meta_config_revision` 已从生产写路径退役（rehearse 迁移中 DROP）；`meta_db_version` 仅作 Schema 标识。
- SVC-01（EnergyManager 主 View 投影）已随 v2_19 收口：`serv_energy_manager_view` 含 `farm_name/farm_enabled/effective_enabled`（迁移候选库实测确认）。

**待用户/设计裁决（不阻断开发，阻断"全绿"声称）：**
1. **HASH-BOUNDARY**：全局 Hash 契约按设计 §8.3 仅覆盖 22 个正式 View。实测发现 `inst_broker`、`inst_dev_ext_ads/iec104/modbus`（喂给 `GetServiceRuntimeConfig` 的 Broker 身份与设备协议参数）不在任何正式 View 内，其内容变化不改变全局 Hash（`src/configuration_service/sqlite_repository.py` 的 `_broker`/`_device` 读取它们）。与验收项"任一实际配置内容变化引起 Hash 变化"存在作用域缺口。修复需扩 View/改冻结设计，按治理流程移交。pt_group（仅描述元数据）与点组成员（经 `pt_table_view` 的 `group_concat` 覆盖）核实无缺口。
2. **TREE-DRIFT**：`src/core/infrastructure/common_config.py` 不在 Core v2_19 §5.1 的 68 文件目录树内（功能符合设计语义）。建议受控修订设计目录树或收敛进既有文件。

## 三、Proto 契约：PASS

| 检查 | 结果 |
|---|---|
| `python scripts/generate_rpc.py --check` | EXIT 0（临时目录再生成、字节级比较，工作区无副作用） |
| Proto/绑定数量 | 10 份 `.proto` ↔ 40 份生成绑定（*_pb2.py/.pyi、*_pb2_grpc.py/.pyi），无多余、无缺失 |
| CommonService | 9 项：GetServiceInfo/GetServiceStatus/GetCapabilities/GetMetrics/GetEvents/Diagnose/GetConfig/ReloadConfig/Watch（Watch 为服务端流） |
| ConfigurationService | 11 项：GetViewSchema/GetServiceRuntimeConfig/GetResource/ListResources/GetSourceResource/ListSourceResources/UpdateResources/GetDatabaseInfo/CheckDatabase/ExportDatabase/RestoreDatabase |
| EnergyManagerService | 2 项：SetControlEnabled/SetControlTarget（energy_manager_config 无服务，仅类型化配置消息） |
| 关键消息 | GetConfigResponse{applied_config=Any, config_hash=3, config_loaded_at=4}（2 reserved）；ReloadResult 四态枚举 0-4；WatchFrame{topic=1, runtime_instance_id=2, sequence=3, emitted_at=4, config_hash=5, oneof{data=10, gap=11}}；UpdateResourcesRequest 无 expected_revision（2 reserved）、Response{results=2, config_hash=3}——与设计一致 |
| 旧契约残留 | ServiceConfigControl 零残留（proto/绑定/生成脚本）；`meta_config_revision`/`config_revision` 引用已清出测试与 CLI。**生产侧 V05 残留见第八节**（6 业务入口+Core runtime_control，P4 范围） |

证据测试：`tests/contracts/test_current_rpc_surface.py`、`test_generation.py`（重写后全绿，含字节可复现断言）、`test_service_matrix.py`（51 方法矩阵+流断言）、`test_field_numbers_and_legacy.py`。

## 四、Core：PASS（1 项移交）

逐文件审查 `runtime_config_model.py`、`runtime_reload.py`、`runtime_config.py`、`runtime_control.py`、`common_config.py`、`common_runtime.py`：
- `ConfigSource` 仅携 `config_hash`+DTO，无 revision ✓（C01）
- `RuntimeReloadManager`：`asyncio.Lock` 串行化 ✓；UNCHANGED/FAILED/RESTART_REQUIRED 均保留旧 Hash ✓；切换失败清理候选、`close_old` 仅在生效后执行 ✓
- `RuntimeBootstrap.from_environment`：强制 `configuration:<port>`、端口 1-65535、禁止 IP 回退 ✓（C02）；`get_runtime_config` 校验身份/oneof/64 位小写 Hash ✓
- `common_config.py`/`common_runtime.py`：GetConfig/ReloadConfig/Watch 帧纯功能、UTC 时间戳、ProcessIdentity 重启换 ID、`effective_status` 不冒充候选 Hash ✓
- **移交项（V05 一部分）**：`src/core/infrastructure/runtime_control.py` 整文件仍为退役 `ServiceConfigControlServicer` 适配器（10-11 行导入已删除模块，41 行引用不存在的 `outcome.revision`），且被 6 个业务入口注册（`ServiceRuntimeControl` 调用方清单见第八节）。属跨模块契约收敛（P4），按任务书边界不擅动。

测试：`tests/core/lifecycle/test_runtime_reload.py` 4 例已从旧 `revision` 夹具迁移到 Hash 语义并强化"失败保留旧 Hash"断言，全绿。

## 五、Configuration：PASS（校验缺口已收口，2 项移交）

十一项专属 RPC + 九项 Common RPC 全部实现（`src/configuration_service/server.py`），经真实 gRPC 集成测试逐项验证（`tests/configuration_service/resources/test_current_sqlite_grpc.py`）：
- 同一读事务内 DTO+全局 Hash（`sqlite_repository.get_runtime_config` BEGIN→assemble→`global_config_hash`）✓
- 哈希确定性：View 白名单源自冻结 ViewType 枚举（22 项）、类型标签+长度前缀（NULL/BLOB/±0/非有限值固定处理）、行按编码字节排序（行序无关）、缺 View 失败关闭、必须在读事务内 ✓（`view_snapshot.py`）
- 分页 Token：HMAC 签名、绑定过滤/表/全局 Hash，配置变化即失效；restore 后轮换游标密钥 ✓
- 白名单：表/View 名仅由 proto 枚举派生，仅 equal_to 标量过滤，键字段精确匹配 ✓
- UpdateResources：单事务全成全败、物理主键匹配、类型严格拒绝转换、保护表（meta_db_version/serv_configuration）、9 项跨资源业务校验+扩展表一致性、写事务内对全部 EM 服务重新装配校验、同事务重算 Hash ✓（`mutations.py`）
- GetDatabaseInfo/CheckDatabase/Export/Restore：Schema 2.1.0 校验、integrity/fk 实测、Backup API 一致性导出、SHA-256/大小校验、失败保留原库、restore 不触发业务 Reload ✓（`backup.py`）
- Bootstrap：admin token ≥32 可打印 ASCII、hostname 固定 `configuration`、公开 DTO 脱敏、RESTART_REQUIRED/UNCHANGED/APPLIED/FAILED 语义正确 ✓（`main.py`/`server.py`）

**本轮生产小修（低风险）**：
1. `energy_runtime.py` 装配校验补强（设计 §9.3"缺项、重复、周期正有限与上下调一致性，错误必须整份拒绝"）：UP/DOWN 同模式通道 `cycle_s` 一致性；event_triggers 去重/仅正式枚举/强制 PERMISSION_CHANGED 不可禁用；enabled 模式拒绝 UNSPECIFIED target_source/control_law；策略拒绝 UNSPECIFIED strategy。同时清理 mypy 变量复用噪声（25→0）。
2. `resources.py`：ViewType typing 修正 + 文档行宽；`main.py`：导入排序+行宽。
3. `src/cli/configuration_commands.py`：删除退役 `ServiceConfigControl` reload 捷径（设计 X06 明令禁止），改走 `CommonService.ReloadConfig`；3 处 Schema 版本常量 `1.0.0`→`2.1.0`（与 `backup.py` 对撞的陈旧常量）；CAS 措辞清理。

**移交项**：
- **ABORTED-MAP**：并发冲突语义。设计 CFG-UR03-E01 要求"并发冲突 ABORTED"，现 `UpdateResources` 将 `sqlite3.IntegrityError` 映射 FAILED_PRECONDITION、锁超时映射 UNAVAILABLE（`server.py:168-177`）。属错误码语义收敛，建议 P4 一并裁定。
- **WATCH-REVOKE**：Watch 流建立后鉴权仅在入口校验一次，进程内 admin token 静态，权限撤销无法中途探测并以 PERMISSION_DENIED 结束流（Common v1_8 表 5-4）。需令牌版本化/回调机制，属增强项。

## 六、EnergyManager 配置前置：PASS（2 项深度校验待补）

- 五张源表 DDL/PK/FK/唯一索引经迁移候选库原生核验：`serv_energy_manager`（PK id、FK configuration_id/farm_id RESTRICT、startup_control_policy BLOB NOT NULL）、`serv_energy_manager_mode`（PK service_id+control_mode、CHECK 5 模式）、`serv_energy_manager_policy`（PK 4 元组、复合 FK→mode、CHECK P/Q×UP/DOWN）、`serv_energy_manager_device`（PK service_id+device_id、FK inst_device RESTRICT）、`serv_energy_manager_point`（PK id、scope/device CHECK、唯一索引 `ux_energy_manager_point_scope_role`）——与设计 §8.1.15.2 一致。
- 五个正式 View 齐全，主 View 含 farm_name/farm_enabled/effective_enabled，明细 View 带 farm_id，五 View 均入全局 Hash。
- `EnergyManagerRuntimeConfig` 装配（`energy_runtime.py`）：Service 13 字段+端口/周期/容量正性校验、零字节 `startup_control_policy` 为合法默认（全禁用启动许可）、模式键与载荷一致性、策略键/引用/周期校验、设备 Farm/Model 闭合、测点身份/类型/单位/PointTable 归属校验，失败整包拒绝不产半份配置。
- **新增测试** `tests/configuration_service/runtime_config/test_energy_manager_assembly.py` 9 例全绿：合法装配、模式键失配、UNSPECIFIED 拒绝、UP/DOWN 周期不一致、强制触发禁用、重复触发、跨 Farm 设备、点类型/单位失配、**非法 EM 图整笔回滚（经真实 `ConfigurationWriter` 写事务）**。配置变更→全局 Hash 变化另有真实 gRPC 用例覆盖。
- **移交项**：
  - **EM-CMD-ROLE**：`commander_point_id` "只用于实际可写控制角色"（§7.3.2 表 7-18/§8.4）——点角色为自由字符串，缺权威角色表/可写角色枚举，无法实现校验。需设计补充角色登记定义。
  - **EM-STRATEGY-PARAMS**：表 7-19"106 项全字段"级校验（策略参数与所选策略一致性、优化器模型/求解器受控注册标识）未逐项实现，属写路径校验深度问题，建议 P3/P4 按表逐项补齐。

## 七、SQLite 保护与迁移预演：PASS（正式 Seed 迁移仍待授权）

| 检查 | 结果 |
|---|---|
| 正式 Seed SHA256 | `363156224ca99c15c5d7114c28ea711887ac82fa8f05c2e4700cc84fbdba8eb0`（475,648 字节；全程未修改，复核一致） |
| 原生校验 | `PRAGMA integrity_check=ok`、`foreign_key_check` 空 |
| 结构盘点 | 45 表 / 17 View / 56 Trigger / 2,644 行；`meta_db_version=1.0.0` 单行；`meta_config_revision` 在位（迁移中退役） |
| 既有数据 | 2 Farm（farm-a、simulation）、15 设备、全部 Service/Task/业务点/型号/通信资源计数逐表保全（与 P1 盘点一致） |
| 迁移预演 | `scripts/rehearse_configuration_schema.py` 首跑**失败**：UPDATE meta_db_version 撞旧 CHECK(version='1.0.0')。**已修复**（按设计 §8.1.12 原文 DROP/CREATE `CHECK(version='2.1.0')` 新表并置 2.1.0，与 meta_config_revision 同列受控定义变更），复测 EXIT 0 |
| 候选库核验 | /tmp/windhub_configuration_g3_candidate.sqlite3：integrity/fk 干净、49 表/22 View/56 Trigger、EM 五表五 View、全部旧 Trigger/View 定义与行数零差异、`meta_config_revision` 已删、`meta_db_version` 单行 2.1.0 |
| 拒绝路径 | 输出已存在→拒绝；重复迁移→拒绝（基线校验）；损坏输入→拒绝（integrity_check）；三者均无残留输出 |

注意：迁移预演通过 ≠ 正式 Seed 已获授权修改。正式库仍为 Schema 1.0.0/45 表/17 View，受控迁移发布是集成前置（见 V06）。

## 八、静态门禁（真实命令与退出码）

| 命令 | 退出码 | 说明 |
|---|---|---|
| `python scripts/generate_rpc.py --check` | 0 | 再生成字节级一致 |
| `python -m compileall -q src tests scripts` | 0 | |
| `python -m ruff check src tests scripts` | 1 | 唯一残留 `src/sink_service/infrastructure/adapters/outbound/gateway.py:181` SIM102——文件不在分支改动面，**UNRELATED**（main 基线） |
| `python -m ruff format --check src tests scripts` | 1 | 2 文件漂移（`commander/application/queued_executor.py`、`data_generator/application/settings.py`）均不在分支改动面，**UNRELATED**（main 基线，与既有失败基线台账一致） |
| `python -m mypy src` | 1 | 44→16，残余 16 个全部为 V05 退役契约簇（见下），**RELATED=V05 移交项** |
| `lint-imports` | 0 | 19 kept |
| `python scripts/check_test_structure.py` | 0 | 228 测试文件 |
| `python -m pytest --collect-only -q tests` | 2 | 2,204 收集；3 收集错误=V05（见下） |

**V05 旧契约残留清单（P4/ChatGPT 负责，本轮不擅动）**——`service_config_control` 引用：
- 生产：`src/core/infrastructure/runtime_control.py`（10-11/22/41）、`src/collector/main.py`（24/40/152/160）、`src/commander/main.py`（24/106）及其 `infrastructure/adapters/inbound/grpc/service.py`（16/197）、`src/sink_service/main.py`（14/27/93/96）、`src/storage_service/main.py`（15/27/220/224）、`src/industrial_gateway/main.py`（14/107）及其 `service.py`（18/185）、`src/data_generator/main.py`（15/27/134/138）。六入口 CommonService 均缺 GetConfig/ReloadConfig/Watch 实现（mypy abstract 报错各 1）。
- 测试（随生产收敛一并整改）：`tests/e2e/test_runtime_reload.py`（直接旧导入+旧面断言）、`tests/sink_service/delivery/test_current_config_scalar.py`、`tests/storage_service/lifecycle/test_reload_restart_decision.py`（经业务 main 传导）。
- 本轮已收口：`src/cli/configuration_commands.py`、`tests/contracts/test_current_rpc_surface.py`、`test_generation.py`。

## 九、pytest 结果

| 范围 | 结果 |
|---|---|
| 修复前 `tests/core tests/configuration_service tests/contracts` | 收集中断（3 错）；`--continue-on-collection-errors` 实测 714 passed / 17 failed / 1 error |
| **修复后同范围** | **751 passed / 1 xfailed / 2 failed**（33-34s） |
| `tests/cross_module`（真实服务边界） | **47 passed / 0 failed**（configuration_runtime 38 例含 XMOD-TC-002 真实 Configuration→显式 Reload；NATS 真实链路；独立观测；批量管线 load） |
| 新增测试 | EM 装配 9 例、真实 gRPC 哈希/原子性/Common 三 RPC 语义 3 例、XMOD-002 Hash 语义迁移 |

2 个 failed 均为 **UNRELATED**：
1. `tests/contracts/test_dcems_vendor_contract.py::test_oem_device_control_addresses_have_not_drifted`：vendor `third_party/dc-ems/app/server/data.json` 的 `ctrlActPow.highBit=0` 与测试期望 1 漂移；测试与数据文件均不在分支改动面（git diff 证据），确定性失败于 main 基线。
2. `tests/core/lifecycle/test_async_log_shutdown.py::test_concurrent_stop_closes_targets_once`：全量运行下偶发时序 flaky；隔离复测 3/3 通过；文件不在分支改动面。

1 xfailed（strict）：`test_shipped_seed_is_canonical`——挂账 V06（正式 Seed 1.0.0），Seed 受控迁移发布后该断言将强制转绿并触发 xfail 复核。

## 十、跨模块测试（真实环境证据）

| 套件 | 环境 | 结果 |
|---|---|---|
| configuration_runtime（ST-20/26/30/40/45/47 + XMOD-TC-002） | 真实 gRPC + 真实 pyads/Modbus/IEC104 协议回环栈、真实 Configuration | 38 PASS |
| acquisition_delivery（NATS 真实链路 + 批量管线） | 真实 NATS | PASS |
| independent_observation | 真实消费/对账路径 | PASS |
| XMOD-UC-001/003/004、E2E-UC-001~007 全链场景 | 需完整 Compose 全链 + DCEMS 许可 + 业务服务进程 | **BLOCKED（V05 业务入口不可导入；DCEMS/全链场景另需许可与授权运行）**，不得伪报 |
| 硬件/性能/长稳/Release | 独立可选流程 | NOT_RUN（本轮范围外） |

## 十一、未解决问题台账

| 编号 | 严重度 | 位置 | 问题 | 责任方 |
|---|---|---|---|---|
| V05 | P1 | 第八节清单 | 六业务入口+Core runtime_control 仍注册退役 ServiceConfigControl；CommonService 缺 GetConfig/ReloadConfig/Watch；mypy 16 错、3 测试模块收集错误由此产生 | ChatGPT（P4 全链路契约收敛） |
| V06 | P1 | `deploy/windhub_configuration.sqlite3` | 正式 Seed 仍 Schema 1.0.0/45 表/17 View；新 Configuration 启动校验要求 2.1.0，环境不可运行；迁移预演已通过待授权发布 | 用户授权 + ChatGPT 执行受控迁移 |
| HASH-BOUNDARY | P1 | `view_snapshot.py`/冻结设计 §8.3 | `inst_broker`、`inst_dev_ext_*` 喂 DTO 但不在 22 View，变化不改全局 Hash | 用户/设计裁决（受控修订或接受边界并文档化） |
| EM-CMD-ROLE | P2 | `energy_runtime.py`、设计 §8.4 | `commander_point_id` 可写角色校验缺权威角色表 | 设计补充 → ChatGPT 实现 |
| EM-STRATEGY-PARAMS | P2 | `energy_runtime.py`/`mutations.py` | 表 7-19 全字段级（策略参数-策略一致性、优化器注册标识）校验未逐项实现 | ChatGPT（P3/P4） |
| ABORTED-MAP | P2 | `server.py:168-177` | 并发冲突错误码与 CFG-UR03-E01（ABORTED）不一致 | ChatGPT |
| WATCH-REVOKE | P2 | `server.py` Watch | 流内权限撤销无法探测（token 进程静态） | ChatGPT（增强） |
| TREE-DRIFT | P3 | `common_config.py` | 不在 Core v2_19 冻结目录树 | 用户/设计裁定 |
| UNRELATED-1 | 基线 | dcems OEM 测试 | vendor data.json highBit 漂移（main 基线） | 记录忽略/另行处理 |
| UNRELATED-2 | 基线 | ruff gateway.py SIM102、format ×2、async_log flaky | main 基线既有 | 记录忽略 |

## 十二、最终裁决

**READY_FOR_ENERGY_MANAGER_DEVELOPMENT = YES**（带约束）

依据：10 Proto/40 绑定与九/十一/二项 RPC 契约经编译级校验；Core 六模块经代码审查+测试实证（四态语义、串行化、失败保 Hash、固定 DNS）；Configuration 十一项+九项 RPC 经真实 gRPC 逐项验证（同事务 DTO+Hash、确定性哈希、白名单、分页失效、事务全成全败、鉴权、导出恢复）；EnergyManager 五表五 View/DTO/强类型解码/回滚经迁移候选库与 12 例新测试实证；迁移预演修复后全绿且正式 Seed 未动。V05（六个既有业务入口）与 EnergyManager 新模块开发可并行不阻断，EM 应直接按新九项 Common 契约实现其 CommonService，不得参照旧入口写法。

约束：EM 开发只使用隔离 Schema 2.1.0 副本；不得依赖/复制 V05 旧注册写法；HASH-BOUNDARY 裁决前，EM 控制资源相关性以五 View 覆盖内容为准（EM 配置全部在 View 内，不受该边界影响）。

**READY_FOR_ENERGY_MANAGER_INTEGRATION = NO**

阻断原因：
1. V05：六业务入口+Core 旧契约未收敛，全链集成的对端不可导入、3 个测试模块不可收集，mypy 16 错；
2. V06：正式 Seed 未完成受控迁移发布（2.1.0），新 Configuration 无法在正式库上启动；
3. XMOD-UC-001/003/004 与 E2E-UC-001~007 全链场景 BLOCKED（依赖 1/2 及 DCEMS 许可），未获得真实全链证据；
4. HASH-BOUNDARY 等设计裁决项未闭环。

以上阻断项关闭并复测前，不得启动全链验收或宣称生产准入。
