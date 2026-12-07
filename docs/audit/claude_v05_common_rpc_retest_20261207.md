# wind-hub V05 公共 gRPC 契约整改 — Claude Code 独立复测报告

- 审查日期：2026-12-07
- 仓库：`luoshaozhuo/wind-hub`
- 开发分支：`feat/frozen-design-implementation-20261207`
- 审查依据：冻结设计 Common v1_8 / Core v2_19 / Configuration v2_19 / Collector v2_27 / Commander v2_26 / Sink v2_29 / Storage v2_18 / Gateway v2_27 / DG v2_26 / 跨模块测试 v2_20；上一轮 `claude_energy_manager_entry_acceptance_20261207.md`；交接报告仅作线索。

## 一、Git 基线

| 项目 | 值 |
|---|---|
| 起始 SHA | `532bc45e856178757f5dbfc5d324e2fb94f0a53c`（= 任务书预期，无差异） |
| 最终 SHA | 见提交清单 |
| ChatGPT 整改提交 | 25381972c（watch_status）、dda75eba7（六 Adapter 三项）、30b0dacf6（退役注册/删 runtime_control）、7fc1862ba（导入整理）、532bc45e8（审计记录） |

## 二、V05 清理核查：PASS

| 检查 | 证据 |
|---|---|
| 全仓旧契约搜索 | `git grep -E 'service_config_control|ServiceConfigControl|ServiceRuntimeControl|ConfigControl'`（排除历史审计）：生产代码 `src/` **零命中**；剩余命中仅生成脚本退役清单、否定断言测试、设计文档规范语句（允许类别） |
| `src/core/infrastructure/runtime_control.py` | 已删除（`git ls-files` 0 行） |
| CommanderConfigControl / GatewayConfigControl | 零引用（旧独立配置控制类已随 30b0dacf6 删除） |
| 六业务入口注册面 | 仅注册本模块 Service + CommonService；`tests/contracts/test_current_runtime_registration.py` 已反转为断言 `add_ServiceConfigControlServicer_to_server(` **必须不存在**（6 参数化全绿） |
| CLI | `config reload` 经 `CommonServiceStub.ReloadConfig`（上轮已改，本轮复核） |
| Configuration | 本轮 5 个提交未触碰 `src/configuration_service/`，保持上轮已验收实现 ✓ |
| 旧测试/夹具 | `tests/e2e/test_runtime_reload.py` 重写（见六）；`tests/sink_service/modbus/modbus_dto.py` 两处旧 `revision=`、`tests/storage_service/lifecycle/test_reload_restart_decision.py` 旧 `CurrentStoragePlan.revision`、`tests/data_generator/scenarios/test_pure_generator_settings.py` 旧 `config_revision`、`test_proto_descriptor.py` 六项断言均按新契约修正 |

## 三、Common 九项 RPC 六模块实测矩阵：PASS（经 3 项生产小修后）

新增真实 gRPC 矩阵 `tests/cross_module/common_rpc/test_six_module_common_rpc.py`：34 用例 + 2 strict xfail，每例注册模块**真实 CommonService** 于真实 gRPC 服务器（协议/域协作者为轻量假件，无任何跨服务 Mock）：

| 验证项 | Collector | Commander | Sink | Storage | Gateway | DG |
|---|---|---|---|---|---|---|
| 9 项注册+可调用/同进程 runtime_instance_id 稳定 | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| GetConfig 类型化 Any（各模块 RuntimeConfig）+ 与 GetServiceStatus 同 Hash | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Reload 四态（UNCHANGED/APPLIED/FAILED/RESTART_REQUIRED）+ 失败保留旧 Hash + request_id 校验 | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Watch 首帧=强类型 GetServiceStatusResponse、sequence=1、生效 Hash、变化推送 | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| 非法 Topic/Filter → INVALID_ARGUMENT | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| 客户端取消后订阅槽释放（8 连发探测） | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| 并发 Reload 与 Watch 共存 | ✓ | — | — | — | — | — |

**本轮生产小修（低风险、明确缺口）**：
1. `src/data_generator/infrastructure/adapters/inbound/grpc_auth.py`：`GetConfig` 不在任何权限清单导致恒被 "unknown method" 拒绝（九项契约功能性断裂）→ 加入 `_READ_METHODS`；`unary_unary is None` 直接放行流式处理器导致 **Watch 绕过鉴权** → 拦截器覆盖 `unary_stream` 并逐帧重鉴权（撤销即断流）。
2. `src/storage_service/infrastructure/service.py` + `main.py`：`StorageCommonService` 绕开既有 `AuthorizationPolicy` → GetConfig/Watch 接 `storage.read`、ReloadConfig 接 `storage.operate+storage.admin`（global_scope），Watch 每轮状态读取重鉴权（撤销即断流）。
3. 六模块 `GetCapabilities.features` 均未声明 `watch:service.status`（Common §1.2.4 明文要求）→ 全部补齐。

**watch_status（`core/infrastructure/common_config.py`）专项审查**：
- 并发准入：`Semaphore.locked()` 检查与 `acquire()` 快路径之间无挂起点，asyncio 单线程下原子；实测 8 订阅满后第 9 个被 `RESOURCE_EXHAUSTED` 拒绝（无挂起等待、无超发）✓
- `context.abort()` 为同步抛异常语义（`await` 不可达），实测 INVALID_ARGUMENT/UNAUTHENTICATED/RESOURCE_EXHAUSTED 均正确终止 ✓
- 异常/取消路径 `finally: slots.release()` 必达；实测取消后 8 连发探测全部可建流 ✓
- 状态读取→发送无竞态（帧取自同一次状态响应）；`emitted_at` UTC；每轮 `read_status` 重读真实状态，不缓存候选、不轮询造库压（0.2s 下限）✓
- **P2 遗留（见第八节 WATCH-GAP）**：合帧（轮询/背压期间状态多次变化被合并）时不发 Gap 帧，与 DG/Sink/Gateway 设计"丢失变化以 Gap 明示 / 溢出报告 Gap"存在语义张力；按"不得虚构 Gap"原则未擅自补假 Gap，移交设计裁定。

## 四、鉴权实测：4/6 PASS，2/6 安全阻断

真实 gRPC 验证未授权、错误权限、授权后撤销（非仅代码存在性判断）：

| 模块 | 设计要求 | 实测 | 结论 |
|---|---|---|---|
| Commander | SR-01：query/reload 分离 | GetConfig/Watch=query；ReloadConfig=reload；匿名 UNAUTHENTICATED、错角色 PERMISSION_DENIED、撤销后 Watch 流终止 | PASS |
| Gateway | GW-SR-01：读/配置/启停分离 | GetConfig/Watch=read；ReloadConfig=lifecycle；同上三项实测 | PASS |
| DG | §7.4.2 受控令牌全覆盖 | 拦截器修复后 unary+stream 全覆盖；GetConfig=read、ReloadConfig=generation_manage；撤销后逐帧拦截断流 | PASS（经小修） |
| Storage | §8.7 Bearer+权限类 | 接入既有 AuthorizationPolicy 后 reader/operator 分离实测通过；撤销后 Watch 断流 | PASS（经小修） |
| Collector | COL-SR-01 鉴权 | **零鉴权基础设施**：GetConfig/ReloadConfig/Watch 及全部旧 Common 方法均无 Bearer 校验 | **安全阻断** |
| Sink | §8.11.1 query/control/config | **零鉴权基础设施**：同上 | **安全阻断** |

Collector/Sink 缺失鉴权已以 strict xfail 显式挂账（`test_common_rpcs_require_authentication[collector|sink]`），该缺口属模块权限架构新建（令牌供给/角色映射），按责任边界移交 ChatGPT。GetConfig 回显脱敏复核：仅回类型化 RuntimeConfig+Hash+生效时刻，无令牌/密钥字段。

## 五、Reload 语义实测

六模块矩阵四态全覆盖（共享 `RuntimeReloadManager` 真实语义 + 各模块真实适配器映射），跨模块端到端见第六节；并发 Reload 由管理器锁串行（双发/五发 gather 实测无竞态、无半生效）；FAILED/RESTART_REQUIRED 均保留旧生效配置与旧 Hash；UNCHANGED 不触发资源重建（activate 未被调用）✓。

## 六、E2E 跨模块 Reload 重写：PASS

`tests/e2e/test_runtime_reload.py` 按 6.2 要求全量重写（2 用例）：
- **真实链路**：真实 Configuration gRPC（Schema 2.1.0 迁移副本）+ 真实 `get_runtime_config` + 真实 `collector_plan` 转换 + 真实 `RuntimeReloadManager`（镜像 `collector/main.py` 的 fetch/prepare/activate/`_static_signature` 装配）+ **真实 `CollectorCommonService` gRPC 面**。协议驱动为轻量假件，无跨服务 Mock。（`configuration` DNS 别名在测试机不可解析、全容器形态依赖 V06 全链授权，进程级冷启动标记 NOT_RUN 而非伪报。）
- **四态 × 实际生效状态**：UNCHANGED（无变更不重建）→ APPLIED（真实 UpdateResources 禁用任务，未 Reload 前生效配置不漂移；Reload 后 `GetConfig` 内 `tasks[0].effective_enabled=false` 且 activate 记录新 Hash）→ 并发双 Reload 均 UNCHANGED → RESTART_REQUIRED（真实改 `serv_collector.port` 触发 `_static_signature`，保留旧 Hash/旧状态）→ FAILED（停 Configuration 依赖，保留旧生效配置）。
- **Watch**：业务服务首帧强类型状态 + sequence=1 + 生效 Hash。

## 七、静态门禁（真实命令与退出码）

| 命令 | 退出码 | 说明 |
|---|---|---|
| `python scripts/generate_rpc.py --check` | 0 | |
| `python -m compileall -q src tests scripts` | 0 | |
| `python -m ruff check src tests scripts` | 1 | 唯一残留 `sink_service/.../outbound/gateway.py:181` SIM102 = main 基线 UNRELATED（上轮已判） |
| `python -m ruff format --check src tests scripts` | 1 | 2 文件（`commander/application/queued_executor.py`、`data_generator/application/settings.py`）= main 基线 UNRELATED |
| `python -m mypy src` | **0** | **上轮 V05 的 16 错清零**（Success: no issues found in 306 source files） |
| `lint-imports` | 0 | |
| `python scripts/check_test_structure.py` | 0 | 229 测试文件 |
| `python -m pytest --collect-only -q tests` | **0** | **2,256 collected，上轮 3 个收集错误清零** |

## 八、pytest 结果

| 范围 | 结果 |
|---|---|
| 九目录 + cross_module + e2e（终态） | 总计 **1,955 passed / 3 failed / 80 skipped / 3 xfailed**（另有 tests/e2e 全容器场景 47 例在无 Compose 栈环境下夹具 ERROR，归 BLOCKED/NOT_RUN）。任务书 6.1 范围（九目录）+ cross_module = **1,953 passed / 3 failed / 80 skipped / 3 xfailed / 0 error** |
| 其中上轮已验收面（core/configuration/contracts + cross_module/configuration_runtime 等） | 保持全绿；上轮 1 xfail（V06）与 UNRELATED 基线维持 |
| 新增/重写 | 六模块矩阵 34+2xfail、E2E 四态 2、上轮遗留收口 |

3 failed 全部为 UNRELATED 基线（dcems OEM ×1、sink lease 错误码 ×2，见下）；3 xfailed 为显式挂账（Collector/Sink 鉴权安全阻断 ×2 strict、上轮 V06 shipped-seed ×1 strict）。

UNRELATED 基线（不计本轮回归）：dcems OEM highBit 漂移、sink lease 错误码期望漂移（GATEWAY_LEASE_*，两字符串均止于 main@f806c7d52）、ruff/format 基线 3 项、async_log_shutdown flaky。

## 九、遗留问题台账

| 编号 | 严重度 | 位置 | 问题 | 责任方 |
|---|---|---|---|---|
| AUTH-COLLECTOR-SINK | **P1（安全阻断）** | `src/collector/.../service.py`、`src/sink_service/infrastructure/service.py` | 两模块无 Bearer 鉴权基础设施，新增 GetConfig/ReloadConfig/Watch 未鉴权，违反 COL-SR-01/Sink §8.11.1；strict xfail 挂账 | ChatGPT（新建模块权限架构） |
| WATCH-GAP | P2 | `core/infrastructure/common_config.py::watch_status` | 轮询/背压合帧不发 Gap，与 DG/Sink/Gateway"丢失变化以 Gap 明示"存在语义张力；需裁定状态快照流的 Gap 规则（候选：事件计数式如 Configuration 的 epoch/Gap） | 用户/设计 → ChatGPT |
| WATCH-REVOKE（上轮继承） | P2 | 同上 | 权限撤销断流已实现（Commander/Gateway/Storage 每轮重鉴权、DG 逐帧）；仅"令牌版本化"级撤销机制仍是增强项 | ChatGPT |
| V06（上轮继承） | P1 | `deploy/windhub_configuration.sqlite3` | 正式 Seed 仍 Schema 1.0.0；迁移预演绿、发布待授权 | 用户授权 → ChatGPT |
| HASH-BOUNDARY（用户暂裁） | P1 | 冻结设计 §8.3 | 22→26 View 裁决前不处理 | 用户 |
| EM-CMD-ROLE / EM-STRATEGY-PARAMS / ABORTED-MAP / TREE-DRIFT（上轮继承） | P2/P3 | 见上轮报告 | 维持移交 | ChatGPT/用户 |

## 十、裁决

**V05_PASS = NO**

迁移本体（旧契约零残留、九项 RPC 六模块落地、静态/收集恢复、测试面修复）已达成；但任务书第 4.3 条"缺失鉴权属于安全阻断"为硬性判据——Collector/Sink 两个业务模块的新增 GetConfig/ReloadConfig/Watch 至今无任何鉴权，且冻结设计明文要求鉴权（COL-SR-01/§8.11.1）。按"不以功能基本可用代替契约符合"的原则，判 NO；阻断关闭（两模块接入令牌鉴权并经真实 gRPC 撤销/越权复测）后可转 YES。

**READY_FOR_ENERGY_MANAGER_DEVELOPMENT = YES**（带约束，维持上轮）

V05 阻断不影响 EnergyManager 新模块开发面（契约/Core/Configuration 前置仍有效）。约束追加：EM 的 CommonService 必须自带鉴权（不得复制 Collector/Sink 的无鉴权写法），Watch 语义按 WATCH-GAP 裁决结果实施。

**READY_FOR_ENERGY_MANAGER_INTEGRATION = NO**（维持）

阻断：AUTH-COLLECTOR-SINK、V06 Seed 未发布、全链 XMOD-001/003/004 与 E2E-UC-001~007 仍 BLOCKED（V05 修复未覆盖业务进程冷启动/全容器链路），HASH-BOUNDARY 等设计裁决未闭环。
