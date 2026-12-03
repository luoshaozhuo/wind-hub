# wind-hub R4/R5 独立复测报告

日期：2026-12-03　执行：Claude（独立复测）　交付对象：ChatGPT（R6 整改输入）

## 0. Git 一致性

| 项 | 值 |
|---|---|
| 基线 HEAD（任务指定） | `f9e3495d6fdeba1fe8e9d2689135d9f1955f6630` |
| 实测 HEAD | `f9e3495d6fdeba1fe8e9d2689135d9f1955f6630` ✓ |
| 工作区 | clean ✓ |
| 远端 `origin/refactor/e2e-design-r3-closure-20261203` | 同 SHA，ahead/behind = 0/0 ✓ |
| 环境 | `scripts/dev.py env` PASS（wind-hub conda，Python 3.11.16；typer 0.27.3 / click 8.5.1） |

本轮被测新增 = 上轮（`9f624fe91`）之后的 41 个提交：Protobuf 转换下沉 infrastructure（collector/commander/gateway/generator/sink）、CLI 交互模式与镜像入口、Storage Reload 决策抽取+9 用例、标准 Seed/身份漂移检测、test.env.example 限 ADS 硬件、设计文档 v1_38/v1_42 冻结。

## 1. 静态门禁（R4_STATIC_GATES，证据 `r4r5_retest_runs/01_static_gates.txt`）

| 门禁 | HEAD | main 基线 | 新增 vs main | 处置 |
|---|---|---|---|---|
| ruff check | 157 | 168 | **0 同路径新增**；6 文件为 git R100/R094 迁移携带（5×`*/infrastructure/runtime_config.py` + `windhub_entrypoint.py`） | 本轮已修 8 处新增（I001×6、F401×2，均迁移产物）；携带项留待随 CLI 缺陷修复 |
| ruff format | 92 | 93 | 同上 6 文件为携带漂移；4 个新测试文件漂移 **已修** | 测试侧零新增 |
| mypy src | 119 / 22 文件 | 120 / 22 | **新增 1**：`src/cli/main.py:425`（`typer._click.core.Command` vs `click.core.Command`）= CLI 生产缺陷的类型面；其余为 application→infrastructure 同错误换路径 | 属生产缺陷，移交 |
| lint-imports | 18 kept / 1 broken | 15 / 4 | 无新增 broken | 修复 3：new core 三层、cli 入口、industrial gateway 三层；残留 1：data generator 业务层→core.configuration.typed_domain→pb2 传递债 |
| collect | 2116，零收集错误 | — | +30 / −0（明细 §3） | — |

CI 权威命令与上轮一致（ci-static = ruff check/format + mypy；lint-imports 本地入口；CI 不跑 pytest）。

## 2. Core 架构边界 / Protobuf 转换迁移（R4_CODE_VALID 依据之一）

- **迁移形态干净**：`git diff --name-status` 显示 5 个转换模块为 R100/R094 纯移动（collector/commander/industrial_gateway/sink_service 的 `application/runtime_config.py`→`infrastructure/runtime_config.py`；`cli/entrypoint.py`→`windhub_entrypoint.py`），data_generator 翻译层移入新建 `infrastructure/runtime_config.py` 后 application 侧仅留纯 Plan 记录。
- **旧路径引用 = 0**：全库无指向已删除 application 转换模块的 import；`core.application.runtime_config_model`（新增）为传输中立 ConfigSource。
- **分层清零**：`src/*/domain/` 与 `src/*/application/` 中 `_pb2` 引用 = 0（grep 实证）；lint-imports 从 4 broken 收敛到 1（data_generator 经 core 的传递依赖，属 core 侧债）。
- **循环导入**：7 个组合根（collector/commander/sink/gateway/generator/storage/windhub_entrypoint）importlib 烟测全通过。
- **测试**：`tests/core/architecture/` + `tests/core/application/test_runtime_reload.py` 24/24 绿（含新增 pb2 权限钉死、退役 generic YAML adapter 拒绝用例——上轮 3 个既有架构红已闭环）。

## 3. CLI 复测（单命令/交互/help/多级帮助/补全/错误恢复/镜像入口）

| 能力 | 用例 | 结果 |
|---|---|---|
| 单命令 + help | `test_single_command_help_is_available`、`test_current_cli_contract`（14） | PASS |
| 交互 help / 多级帮助（真实参数 schema） | `test_interactive_help_shows_registered_commands`、`test_interactive_nested_help_uses_real_parameter_schema` | PASS |
| exit/quit、畸形引号隔离 | `test_interactive_exit`、`test_interactive_malformed_quote_does_not_execute` | PASS |
| Docker 镜像入口（组合根、未知角色拒启、业务角色拒 service-yaml） | `test_image_entrypoint`（3，subprocess 真实执行入口） | PASS |
| **错误恢复（非法命令不退 REPL）** | `test_interactive_invalid_command_does_not_exit` | **FAIL（生产缺陷）** |
| **补全来自注册命令** | `test_interactive_completion_comes_from_registered_commands` | **FAIL（生产缺陷）** |

**生产缺陷（同根，移交 ChatGPT）**：typer 0.27 起 vendored click（`typer._click.core.Command` 独立类层级，`TyperGroup` 非 `click.Group` 子类，实测 MRO 证实），而 `src/cli/main.py` 仍按独立 `click` 包捕获/判型：

1. `_run_shell_command` 的 `except click.ClickException` 无法捕获 `typer._click.exceptions.UsageError`（`_run_shell_command("invalid-command")` 直接抛出而非打印错误并返回 True）——**REPL 错误隔离失效**；
2. `_command_tree` 的 `isinstance(command, click.Group)` 恒假 → 补全树恒 `{}` → **REPL 补全为空**（`_interactive()` 用其构造 `NestedCompleter`）；mypy 已在 `cli/main.py:425` 报同源类型失配。

最小修复方向：`src/cli/main.py` 的异常捕获与 Group 判型统一改用 typer vendored 类（或双层级兼容捕获）；测试第 59 行 `isinstance(command, click.Group)` 须与修复后的基类一致（与生产修复耦合，一并交 ChatGPT）。**本轮未动生产代码。**

## 4. Storage Reload（UNCHANGED/APPLIED/RESTART_REQUIRED/FAILED + 语义重绑定）

- **重启决策**（`test_reload_restart_decision.py` 9 参数化，全绿）：`_reload_requires_restart` 已按上轮建议从 `serve()` 抽取；revision/hash/双变 → 不重启（UNCHANGED 通道）；farm/kafka/settings/config/data_root → RESTART_REQUIRED。上轮 S-2 要点 4/5 覆盖缺口**已闭环**。
- **四结果**（`tests/core/application/test_runtime_reload.py` 4 测，全绿）：UNCHANGED（不重建、不调用 discard/close_old）、RESTART_REQUIRED（旧资源保留）、APPLIED（切换后关旧）、FAILED（activate 失败→discard 候选、不切换）——失败资源所有权有断言。
- **语义重绑定**（`test_semantic_repin.py` 3 测，全绿）：新旧身份并存、非法候选零部分绑定、跨农场/重复表拒绝。
- 注：四结果的 UNCHANGED/APPLIED/FAILED 目前由管理器通用单测+决策单测组合覆盖，Storage 端到端 reload 仍属 E2E（BLOCKED）。

## 5. test.env.example（仅 ADS 硬件）

**PASS**。`tests/test.env.example` 仅含 `WIND_HUB_TEST_ADS_*` 7 个现场 TwinCAT/PLC 参数；头注明确业务配置唯一来源为 `deploy/windhub_configuration.sqlite3`（隔离运行副本）、中间件地址属 RuntimeConfig/显式进程变量、"This file is never used for full-chain E2E configuration"。实现面：`tests/support/env.py:load_test_env()` 只放行 `WIND_HUB_TEST_ADS_` 前缀键（`os.environ.setdefault`，进程环境优先），`redis_address_from_env()` 只读进程环境；`tests/tooling/test_env.py` 8 测钉死（含"本地 test.env 不得成为第二配置源""硬件变量与操作员环境隔离"）。

## 6. 标准 SQLite Seed 实测审计（R5_SEED_VALID / R5_SERVICE_TOPOLOGY，证据 `r4r5_retest_runs/02_seed_audit_sql.txt`）

### 完整性（通过项）
- `PRAGMA integrity_check` = ok；`PRAGMA foreign_key_check` = 空（外键闭包完整）；56 个 Trigger（dev/inst/pt/meta 全套 insert/update/delete 守卫）在位。
- **跨表重复服务 ID = 0**；任务引用闭合全部通过：`task_collector→serv_collector`、`task_commander→serv_commander+task_gateway`、`task_data_generator→serv_data_generator`、`task_gateway→serv_gateway`、`task_delivery→serv_sink+serv_collector+inst_sink`；跨 Farm 违例（delivery sink↔collector、commander↔gateway）= 0。
- `inst_sink`（ems_redis/history_kafka/modbus_view/gateway_view）+ 四类扩展、`serv_storage_farm`（storage-main↔simulation）、R3 轮修复的 `gateway_view→gateway:gw-g1-wtg` 均保持正确。

### 服务身份缺失（失败项，测试 `test_standard_service_inventory` 实证）
设计 v1_38 §499："`serv_*.id` 使用实际 Service 身份（**须与 Compose 的 `SERVICE_ID` 一致**）"。对账 `deploy/env.example`+`deploy/compose.yaml` 8 个业务身份：

| Compose SERVICE_ID | serv 表 | 现状 |
|---|---|---|
| collector-realtime / collector-reliable | serv_collector | ✓（farm-a / simulation） |
| storage-main | serv_storage | ✓ |
| data-generator | serv_data_generator | ✓（farm-a；另有 -sim） |
| **sink-main** | serv_sink | **✗ 缺失**（仅 `sink-west`） |
| **commander-main** | serv_commander | **✗ 缺失**（仅 `commander`/`commander-sim`） |
| **gateway-g1** | serv_gateway | **✗ 缺失** |
| **gateway-g2** | serv_gateway | **✗ 缺失**（仅 `gateway`/`gateway-sim`） |

### 任务世界语义错配（内部闭合但与 Compose 运行身份不符）
`task_delivery.sink_service_id` 全部 = `sink-west`（3 行）；`task_commander.commander_id` 全部 = `commander-sim`；`task_data_generator.generator_id` = `data-generator-sim`；`task_gateway.gateway_id` = `gateway-sim`×5 + `gateway`×1。Compose 默认栈以 `sink-main/commander-main/gateway-g1/gateway-g2/data-generator` 运行时**找不到对应任务行**。

### G1/G2 角色归属（设计 v1_38 §1781）
`gateway:gw-g1-wtg` 监听 `192.168.50.10:15021` = `G1_PLANT_IP`（plant_control 网）→ 语义属 G1；`gateway-sim:gw-*-sim01` 监听 `192.168.40.10:1532x` = `G2_DEVICE_IP`（device_field 网）→ 语义属 G2。即旧名 `gateway`≡G1 角色、`gateway-sim`≡G2 角色，与 Compose 的 `gateway-g1`/`gateway-g2` 一一对应。

### 最小修正方案（**未执行**——按任务约束 SQLite 实物实质修改移交 ChatGPT）
方向：Seed 跟随 Compose 身份（"fix source SQLite, never add per-test service aliases"），不重建库、不删行：

```sql
-- 方案 A（保守，纯新增 + 任务行迁移，需 ChatGPT 裁定 farm 归属后补齐 NOT NULL 列）
INSERT INTO serv_sink (id, configuration_id, ...) VALUES ('sink-main', 'configuration', ...);
INSERT INTO serv_commander (id, ...) VALUES ('commander-main', ...);
INSERT INTO serv_gateway (id, ...) VALUES ('gateway-g1', ...), ('gateway-g2', ...);
UPDATE task_delivery SET sink_service_id='sink-main';
UPDATE task_commander SET commander_id='commander-main';
-- 方案 B（贴合角色约束，旧身份改名 + 引用同步；两方案均需人工裁定下列映射）
UPDATE serv_gateway SET id='gateway-g1'  WHERE id='gateway';       -- 角色实证见上
UPDATE serv_gateway SET id='gateway-g2'  WHERE id='gateway-sim';
UPDATE task_gateway SET gateway_id='gateway-g1' WHERE gateway_id='gateway';
UPDATE task_gateway SET gateway_id='gateway-g2' WHERE gateway_id='gateway-sim';
UPDATE task_data_generator SET generator_id='data-generator' WHERE generator_id='data-generator-sim';
```

**待 ChatGPT 裁定项**：① `commander`（farm-a，无任务）与 `commander-sim`（simulation，持 D10 控制任务）哪个等价于 Compose 的 `commander-main`（或两行去留）；② 标准拓扑应落 `farm-a` 还是 `simulation`（现 collector-realtime/data-generator/commander= farm-a，collector-reliable/sink-world= simulation）；③ 改名 vs 新增（方案 B 保持"一套标准拓扑"，方案 A 遗留双世界）；④ `serv_storage_farm` 与 sink 改名后的 farm 对齐。以上均涉生产数据语义，超出"明确的单条数据错误"授权范围。

## 7. 全量回归（TEST_REGRESSION）

权威运行 `python -m pytest -q --timeout=600`：**2116 collected = 1985 passed + 3 failed + 80 skipped + 48 errors**（xfail 0）。nodeid +30/−0：`test_reload_restart_decision`(9)、`test_cli_interactive`(8)、`test_runtime_reload`(4)、`test_image_entrypoint`(3)、`test_standard_configuration_seed`(3)、`test_standard_service_inventory`(2)、`test_env`(1)。

失败分类：

| # | 节点 | 分类 | 说明 |
|---|---|---|---|
| 1 | `test_standard_service_inventory::test_standard_seed_contains_each_compose_business_service` | **生产缺陷（SQLite 数据）** | 4 服务身份缺失，§6，新测试如实捕获 |
| 2 | `test_cli_interactive::test_interactive_invalid_command_does_not_exit` | **生产缺陷** | REPL 错误隔离失效（typer vendored click），§3 |
| 3 | `test_cli_interactive::test_interactive_completion_comes_from_registered_commands` | **生产缺陷** | 补全树恒空（同根；断言第 59 行 isinstance 与修复耦合） |
| 4 | 80 skipped（`test_tdengine_wide_probe` D2 探针） | 环境/设计 opt-in | "enable isolated D2 probe explicitly"，默认不执行，非掩盖 |
| 5 | 48 errors（`tests/current_e2e/`） | **环境阻塞** | `WIND_HUB_D12_MANIFEST` 缺失 → `pytest.fail("BLOCKED: ...")`；缺 DCEMS 许可/工业网络 |

测试缺陷：本轮未发现（3 红均为真实生产/数据缺陷，用例目标与断言成立）。上轮 3 个 core 架构红已由本轮提交闭环。无 skip/xfail 掩盖、无删断言。

## 8. Collector/Commander 退出告警（不修，仅检查）

`tests/commander/component/test_persistence_service_health.py` + `tests/collector/component/` 运行时 stderr 仍出现 **2 处 `Task was destroyed but it is pending!`**（`commander:audit` = `AuditDelivery._run`@`src/commander/application/audit.py:124` 与一个 `Event.wait()`）。`AuditDelivery._run` 设计上在 `stop` 后仍须排空 journal 至 deadline（仅 PubAck 退休批次的可靠投递约束），强制取消/吞告警会破坏该安全约束——按任务要求**不处置**，记 P2 进程/测试生命周期卫生（建议：测试侧在 teardown 以 drain deadline 收敛，或 worker 在循环空闲段让出被跟踪的任务句柄），移交评估。

## 9. 完整 E2E（NO_MOCK_FULL_CHAIN）

**BLOCKED（维持）**：48 节点全部因 `WIND_HUB_D12_MANIFEST` 缺失在 `live_e2e` 夹具处 `pytest.fail("BLOCKED: ...")`，需隔离实栈（真实 DG→G2→Collector→NATS→Sink 三出口 + DCEMS Vendor 控制反馈、vendor 许可、工业网络）。本轮零 Mock 替代；`tests/current_e2e/` 及 D10 冻结矩阵（E2E-01~10、CTRL-01~10）本轮**零改动**（git diff 实证）。

## 10. 证据路径与最终 SHA

- 证据：`docs/audit/r4r5_retest_runs/01_static_gates.txt`、`02_seed_audit_sql.txt`、`03_full_suite.txt`
- 测试前 SHA：`f9e3495d6fdeba1fe8e9d2689135d9f1955f6630`；测试后 SHA：本报告与小修所在提交（推送后见分支头）。
- 本轮修改面：仅测试格式 4 文件 + 迁移产物 I001/F401 8 处（src 机械 lint）+ 本报告与证据；**生产逻辑、SQLite 实物零改动**。

## 最终裁决

| 标签 | 裁决 | 依据 |
|---|---|---|
| R4_CODE_VALID | **FAIL** | Protobuf 迁移与 Storage Reload 重构有效（§2/§4 全绿、旧路径零残留），但 CLI 新代码存在 1 个生产缺陷（typer vendored click 致 REPL 错误隔离失效+补全恒空，§3），需 ChatGPT 实质修复 |
| R4_STATIC_GATES | **FAIL** | 相对 main 零同路径新增且本轮清掉 8+4 处新问题，但仍有未清项：mypy 新增 1（上述 CLI 缺陷类型面）+ 6 个迁移携带漂移文件（既有内容换路径）；整体门禁非全绿（157/92/119 为 main 既有族） |
| R5_SEED_VALID | **FAIL** | integrity/FK/Trigger/唯一性/内部引用全部通过，但 4 个 Compose 标准服务身份缺失（sink-main/commander-main/gateway-g1/gateway-g2），违反 v1_38 §499；SQL 证据与最小修正方案已提交，未擅动数据库 |
| R5_SERVICE_TOPOLOGY | **FAIL** | 内部 Service/Task/Farm/Gateway/Collector/Sink/Storage 引用闭合且跨 Farm 约束为 0 违例，但任务世界绑定旧身份（sink-west/commander-sim/gateway-sim/data-generator-sim）与 Compose 运行身份错配；G1/G2 角色归属实证为 gateway↔gateway-g1、gateway-sim↔gateway-g2，映射待 ChatGPT 裁定（§6） |
| TEST_REGRESSION | **FAIL** | 2116 节点 1985 绿、0 测试缺陷、0 掩盖；3 红全部为真实生产/数据缺陷（1 Seed 身份 + 2 CLI）、80 opt-in、48 环境 BLOCKED——红不消除即不能判绿 |
| READY_FOR_R6 | **PASS** | R4/R5 复测完成、失败全部分类、SQL 证据与修正方案齐备，R6 整改输入明确：① CLI vendored click 生产修复（含 mypy:425、测试 isinstance 耦合）；② Seed 标准身份补全/迁移（4 项待裁定）；③ 既有静态债与携带漂移清理；④ 告警 P2 与 data_generator 分层传递债。**此 PASS 仅表示移交就绪，不表示产品可合并。** |
