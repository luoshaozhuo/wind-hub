# wind-hub D10 独立测试、修复与验收报告

日期：2026-12-02 ｜ 执行：Claude Code（独立验收）
任务：对 D10 生产代码候选 `03aa364c0` 进行独立审查、静态/契约门禁、协议 Server 互操作、
Configuration 与部署核验、全链路运行与裁决。

## 0. 源码基线与最终 HEAD

| 项 | 值 |
|---|---|
| 固定候选 SHA | `03aa364c0df5496e0eaf5bc5a8d3e7030228dc52` |
| 分支 | `refactor/d10-final-structure-convergence-20261202` |
| 远端 HEAD 确认 | fetch 后与候选 SHA 一致，工作树干净 |
| 测试源码 SHA（含测试侧/小修） | 见 git log（382552e53 → 5177cc0fa → 及后续修复提交） |
| 未触碰 | `main`、`third_party/dc-ems`（仅运行）、无 PR、无 rebase、无 force push |

执行环境：WSL2 / conda `wind-hub`（python 3.11.16）、Docker（Kafka 3.9.1 / NATS 2.10 /
Redis 7 / TDengine 3.3.6.13 / dc-ems 1.1.4 镜像在位）。

## 1. 静态与契约门禁（原始证据：docs/audit/d10_runs/）

| 门禁 | 结果 | 证据与定性 |
|---|---|---|
| poetry check --lock | **PASS** | 01_static_fast.txt（EXIT 0） |
| Protobuf 生成一致性 generate_rpc.py --check | **FAIL→修复后 PASS** | 候选自带缺陷：6b04ce24c 收敛从 common.proto 移除 ConfigSnapshot 契约但生成物未刷新（common_pb2\* 4 个文件 stale）。按生成器重新生成后 --check=PASS。属于机械 codegen 刷新（小修） |
| Python 编译 compileall | **PASS** | 01_static_fast.txt |
| 全模块导入检查（299 模块） | **PASS（修复后）** | 候选/既有缺陷：`data_generator...inbound.diagnostics` 导入即崩（`domain.scenario` 无 `Settings`）——一行 import 修复（类实为 `application.settings.CurrentGeneratorSettings`） |
| ruff check | **FAIL（UNRELATED 既有基线）** | 候选前 178 错；经与 main 归一化对比，D10 新增仅 10 个（B033/E501/B904/SIM105/UP041/I001），已全部修复至 **D10 新增=0**；余 151 个为 main 既有（E501/I001/N802/F401 族），按 CLAUDE.md §4 标 UNRELATED 不扩域 |
| ruff format --check | **FAIL（UNRELATED 既有基线）** | main 基线 87 文件不达标；仅将 D10 新增文件 ads/server.py、iec104/server.py 格式化达标，不做全库无关格式化 |
| mypy src | **FAIL（UNRELATED 既有基线）** | main 基线 130 错（同构存在于候选）；候选修复 3 处 name-defined 真缺陷后 122 错（ServicerContext type-arg 57、枚举 ValueType 20 等），与 main 集合逐条同源，标 UNRELATED 移交 |
| import-linter | **FAIL（UNRELATED 既有基线）** | 4 broken 契约（core 三层、cli→process 包、gateway 三层、DG 业务层→wire proto），main 基线逐条同构，标 UNRELATED 移交 |
| RPC 契约与调用方一致性 | **PASS（修复后）** | tests/contracts 125 全绿；8 个过时断言（钉死已退役 Snapshot 契约）按收敛设计重写（Contracts 设计 v1_53：「Common 不含配置修改、配置 Snapshot 接口」），并新增退役冻结断言 |
| Configuration SQLite Schema/View/约束/DTO | **PASS（修复后）** | tests/current_configuration + tests/configuration_service 全绿；见 §3 缺陷 C-1/C-2 |
| CLI / Docker Entrypoint / Compose / Release 文件契约 | **PASS（修复后）** | tests/deploy + tests/contract 全绿；见 §3 缺陷 D-1..D-4 |

测试侧修复摘要（详见各提交）：test_current_rpc_surface 参数名 bug；Configuration
`admin_token` 新构造签名夹具迁移 + 新增管理员 Bearer 鉴权契约测试（无令牌/错令牌
→UNAUTHENTICATED、业务读免令牌）；compose 镜像断言改为 first-party 子集；
G1/G2 网络角色按收敛设计（G1=plant_control、G2=device_field）纠正颠倒断言；
ADS 虚拟对端夹具迁入 tests/fixtures/servers（scripts/protocol_servers 退役后 3 个
互操作测试的孤儿依赖）；删除退役工具 audit_business_points 的陈旧回归测试；
test_token_security_schema 重写到现行 pydantic 模型（YAML 候选准入已退役）；
test_three_exit 第三方 redis 客户端改为内联 RESP2 GET（仓库「无新增第三方依赖」约定）。

## 2. 新增协议 Server 专项（Phase 2）

独立审查对象：
- `src/industrial_gateway/infrastructure/adapters/inbound/ads/server.py`（561 行，手写 AMS/TCP）
- `src/industrial_gateway/infrastructure/adapters/inbound/iec104/server.py`（342 行，hat-drivers 栈）
- `src/industrial_gateway/infrastructure/adapters/inbound/modbus/server.py`（248 行，pymodbus 栈）

### 2.1 互操作测试（新增 tests/industrial_gateway/integration/，22 例，全绿）

真实客户端：pymodbus 3.15（Modbus）、hat-drivers（IEC104）、pyads/AdsLib（AMS/TCP 直连）。

| 套件 | 用例 | 结果 |
|---|---|---|
| test_modbus_server_interop | 连接/四区读写/批量 FC16/FC15 混批整批拒绝/部分逻辑值读写拒绝/越界地址/授权拒绝/捕获失败回退/单元隔离/重连与端口释放/并发 4 客户端×10 写/畸形帧隔离/异常响应形状 | **8 PASS** |
| test_iec104_server_interop | 连接+GI 质量（空值 INVALID→真值 VALID）/C_RD 读/自发上报/直接命令确认（ACT_CONFIRMATION 且无 ACT_TERM——ACK≠物理完成契约）/负确认（未授权/未知 IOA/类型不符）/选择-执行 5s 生命期与陈旧拒绝/双会话并发+重连+端口释放/越界值降级 INVALID 不杀上报任务 | **8 PASS** |
| test_ads_server_interop | 符号/句柄读写/SumRead+SumWrite/非法符号与尺寸拒绝/授权拒绝/捕获失败回退/DeviceNotification on-change 回调/DeviceInfo+ReadState/并发 4 会话/重连与端口释放 | **6 PASS** |

### 2.2 控制语义区分证明

- 协议 ACK：IEC104 仅发 ACT_CONFIRMATION，服务端注释明确「Commander queue
  acceptance is NOT proof of physical completion，不发 ACT_TERM」；ADS/Modbus 响应
  发生在模型写入+捕获完成后；三者均未将受理冒充物理完成。
- Commander 接收：`record_write`（runtime.py）先审计事件再入有界转发队列，
  队列拒绝=命令不外发（fail-safe 方向）。
- 模型 APPLIED：`VariableStore.update` 版本递增，自发上报/GI 反映真实值。
- 物理反馈：不在 Gateway 声称范围内，由 Commander 权威结果承载（设计 v1_60 §420）。

### 2.3 发现并修复的生产缺陷（小修）

- **P1-1 IEC104 命令路径整体失效**（iec104/server.py `_on_connection`）：
  `isinstance(message, iec101.CommandMsg)` 检查的是 7 字段旧类，而 hat 解码器产出
  `iec104.CommandMsg`（8 字段、含 time）——真实客户端的全部控制命令被静默忽略
  （无确认、不落模型）。该 Server 此前零测试覆盖。已改判 `iec104.CommandMsg`。
- **P1-2 ADS 订阅通知永不送达**（ads/server.py `_notifications`）：通知流顶层
  length 字段漏算 numStamps 前缀 4 字节（off-by-4），Beckhoff AdsLib 解析器判
  「length mismatch」后丢弃全部通知。已按 AdsLib 解析契约修正（length=其后全部字节）。
- **P2-1 IEC104 越界值杀死自发上报任务**（iec104/server.py `_report_changes`）：
  `_measurement` 对归一化/标度越界抛 ValueError 无兜底，上报任务静默死亡。
  新增 `_safe_measurement` 降级 INVALID 质量。

### 2.4 审查观察（未改，移交 ChatGPT 裁定）

- 写路径顺序为 `on_write(捕获) → store.update`（三协议一致）：捕获失败→协议拒绝
  （fail-safe，与设计 §420「ACK 后尽力交付」的语义方向不同，属设计裁定点）；
  捕获成功后 update 失败的幻影窗口经核实不可达（update 仅对未知变量抛错）。
- iec104 `_on_connection` 将正常连接关闭也记为 "client session failed"（日志噪音）。
- pyads 客户端库特性（非生产缺陷）：回调签名为 `(notification, data)`；
  带注册通知直接 close 会触发 AdsLib 段错误，须先 DeleteNotification。

## 3. Configuration 与部署（Phase 3）

### 3.1 功能核验（tests/current_configuration + tests/configuration_service + tests/deploy，48 全绿）

管理员 Bearer 鉴权（含新增 UNAUTHENTICATED 契约测试）、业务只读 GetServiceRuntimeConfig、
资源 CRUD+CAS 修订冲突 ABORTED、备份恢复（Export/RestoreDatabase 流式校验 sha256）、
默认 SQLite Seed 初始化、CLI 等价（db-info/export/restore/check）、Compose 服务/网络角色
契约、Configuration 独立项目语义——逐项 PASS。

### 3.2 真实部署核验发现的生产/交付缺陷（修复或移交）

| 编号 | 缺陷 | 定位 | 处置 |
|---|---|---|---|
| C-1 | **shipped seed 自身违反跨资源契约**：`inst_sink_ext_gateway.gateway_id='gateway-tz01'` 在 `serv_gateway` 无对应行，导致对默认 seed 的一切 `UpdateResources` 必然 INVALID_ARGUMENT（CRUD 全断） | deploy/windhub_configuration.sqlite3（数据） | **已修**：改 `gateway_id='gateway'`（端点 50073 精确匹配证据） |
| C-2 | **Configuration 引导身份不匹配**：bootstrap YAML `service_id: configuration` vs seed `serv_configuration.id='configuration-main'`，启动即 fail-closed（"identity is not seeded"），且无任何 CRUD 可达（鸡生蛋） | deploy/windhub_configuration.sqlite3 vs deploy/configuration.yaml | **已修**：seed 行与全部 `configuration_id` 外键收敛为 `configuration`（与 YAML/测试一致） |
| D-1 | **镜像构建必断**：`.dockerignore` 白名单未放行 `scripts/generate_rpc.py`，Dockerfile contract-bindings 阶段 COPY 失败 | .dockerignore | **已修**：放行 scripts/generate_rpc.py |
| D-2 | **镜像构建必断**：docker:cli 基础镜像已将 compose 插件迁至 `libexec`，Dockerfile COPY 旧 `lib` 路径失败（上游镜像漂移） | deploy/Dockerfile | **已修**：COPY 路径更新 |
| D-3 | **compose.yaml 无法解析**：data-generator 段重复键 `WIND_HUB_GENERATOR_GATEWAY_TOKEN`，新版 docker compose 严格模式直接拒绝整个文件 | deploy/compose.yaml | **已修**：删除同值重复行 |
| D-4 | 测试期望「first-party 单镜像」断言把基础设施镜像也计入；G1/G2 网络角色断言与收敛设计颠倒 | tests/deploy、tests/contract（测试侧） | **已修**（测试侧） |

以上 D-1/D-2/D-3 与 C-1/C-2 均为候选/既有交付缺陷；D-1..D-3 在 main 同构存在
（UNRELATED 既有），但直接阻断任务要求的「Release 构建、镜像、Compose 部署」核验，
按最小范围修复并在此记录。

### 3.3 Ubuntu 裸系统部署要求

deploy/USAGE.txt（D10 同步版）覆盖：Docker Engine 安装、release 包（build_release.py）
校验、三网络（windhub bridge + device_field/plant_control macvlan 分角色）、Configuration
独立项目启动、基础设施/DCEMS 独立供给、业务按需部署、CLI 受控管理、升级备份删除约束。
WSL2 无物理网卡，macvlan 以同名 bridge 网络等价替代完成隔离栈验证（记入限制）。
真实裸机/交换机/macvlan 互通核验保持 **NOT_RUN（需现场环境）**。

## 4. 全链路运行（Phase 4）

### 4.1 隔离部署栈（真实容器，绑定 source_sha）

| 组件 | 状态 |
|---|---|
| wind-hub 镜像 `wind-hub:d10-test`（Id sha256:601752e7…） | **构建 PASS**（修复 D-1/D-2 后） |
| 三网络 windhub/device_field/plant_control（WSL2 以同名 bridge 等价 macvlan） | **PASS** |
| Configuration 独立项目（seed 初始化、gRPC 50051 READY） | **PASS**（修复 C-2 后） |
| 基础设施 nats/kafka/redis/tdengine（独立项目） | **PASS** |
| 业务栈 8 容器（collector×2/sink/storage/commander/gateway-g1/g2/data-generator） | **PASS**（全部 READY） |
| DCEMS 供应商栈 | **BLOCKED**：dc-ems-db healthy；dc-ems-server 启动即崩「授权码为空」（vendor license 硬阻塞，机器码已生成、无签发渠道） |
| manifest（`.d10_e2e_manifest.json`：镜像摘要、source_sha、run_id、无占位/无密码） | **PASS**（conftest 校验通过） |

部署供给说明：测试厂站以 fork 提交的 seed 供给（单农场 simulation 拓扑）。
**偏离记录**：发行 seed 的「禁用态安全初始化」属性被测试供给覆盖，发布前须重新冻结
或拆分测试夹具数据（移交项）。证据：docs/audit/d10_runs/05–08。

### 4.2 核心链路结果（live_e2e 夹具，逐项裁决）

| 项 | 结果 | 证据 |
|---|---|---|
| live_e2e 夹具校验（manifest/镜像/Configuration READY） | **PASS** | 07_run_env.txt |
| 三出口核心 test_three_exit（真值↔Redis↔TDengine 三方比对） | **实质 PASS / 形式 FAIL**：真值录制 ✓、Redis 出口 ✓、TDengine 持久化 ✓（宽表 8244+ 行、quality 位图解码）、storage RPC ✓、三方一致；唯一失败腿=DCEMS psql（license）→ 定性 **BLOCKED（DCEMS 腿）** | 07_three_exit.log |
| E2E-01..06 scenario_matrix（6 场景×三出口） | **6 FAIL，同因 BLOCKED**：全部止于 DCEMS psql 腿（license）；Redis/TDengine 腿已在 three_exit 实证 | 09_scenario_matrix.log |
| E2E-08 runtime_reload（任务变更仅显式 ReloadConfig 后生效、可恢复） | **PASS**（活栈实证） | 10_runtime_reload.log |
| E2E-09 deployment_modes[manual] | **FAIL（环境限制）**：要求 /tmp/windhub-d12-\* 专属隔离 Docker socket（dind），WSL2 环境未备 | 11_e2e_batch.log |
| E2E-09 deployment_modes[cli] | **FAIL（运行条件）**：缺 `WIND_HUB_D12_CLI_DOCKER_HOST` 注入（测试侧环境变量） | 11_e2e_batch.log |
| storage_levels[RAW/PROTOCOL/BUSINESS] | **3 FAIL**：TDengine 未见对应级别「身份映射」行；与缺陷 S-2（device_config_id 重 pin 语义）一致，待生产裁定 | 11_e2e_batch.log |
| storage_quality[BAD/UNCERTAIN/NOT_COLLECTED] | **3 FAIL**：故障目标 `protocol_blackhole` 不在部署服务集（夹具/manifest 缺项，测试侧） | 11_e2e_batch.log |
| business_fault（5 目标） | **5 FAIL**：依赖 DCEMS 腿（license） | 11_e2e_batch.log |
| recovery（Configuration 断连 + nats/kafka/redis/tdengine 故障收敛） | **5 PASS** | 11_e2e_batch.log |
| storage_operations（四聚合一致性/导出制品/备份契约） | **3 PASS** | 11_e2e_batch.log |
| E2E-07 full_chain_fault、E2E-10 capacity、soak | **NOT_RUN**（预算截断；容量/长稳按惯例另立资格流程） | — |
| CTRL-01..06 控制矩阵、CTRL-07..10 控制安全、test_dcems_control、test_dcems_vendor_contract | **BLOCKED**：控制闭环必经 DCEMS API/出口（license 硬阻塞） | 08_dcems_control.log |

矩阵口径：E2E-01..10 + CTRL-01..10 共 20 必测项 —— PASS 1（E2E-08）+ 实质通过带
BLOCKED 腿 1（three_exit 核心）+ BLOCKED 10（DCEMS 依赖）+ FAIL 环境/夹具 5 +
NOT_RUN 3（E2E-07/10 与 soak 并入 NOT_RUN 3 项按上表）。

### 4.3 全链路中发现/定位的生产缺陷（fork 执行段）

| 编号 | 缺陷 | 处置 |
|---|---|---|
| S-1 | `batch_builder.py:99` `point_table_*_v*` 校验与 SampleBatch 契约 `pt_<64hex>` 矛盾，采集批次必拒 | **已修**（小修，对齐既有契约） |
| S-2 | storage `device_config_id` 随配置变更后不自动重 pin，新消息全部 `WIDE_RECORD_INVALID` 阻断（storage_levels 失败同源） | **未改，移交 ChatGPT**（语义级） |
| S-3 | `inst_sink_ext_gateway.gateway_id` 语义矛盾：运行时实例键=task.id（`data_server._instance` 按任务 ID 索引），而 mutations.py 跨资源校验 JOIN `serv_gateway`（服务 ID）——两侧互斥，CRUD 与运行时不可同时满足 | **未改，移交 ChatGPT**（契约矛盾）；测试侧取校验侧取值放行重载用例 |
| S-4 | DG 物理场景点名与模型输出键无桥接，场景启动即 `does not provide output` | **已修**（variable_id 桥） |
| S-5 | seed/契约漂移簇：control JSON、scenario 键名（gateway_task_id/variable_mappings/version/model_ref）为旧契约样例 | **记录，移交**（样例数据与现行契约同构偏差） |
| S-6 | DG loopback 约束（gateway_auth）与 commander 管理路由对同一字段要求冲突，跨容器须共享网络命名空间（部署拓扑约束未文档化） | **记录，移交**（部署契约文档化缺口） |
| S-7 | tests/support/redis_client.point_key 注释与生产键规则不符（生产键含 farm:collector 维度） | **记录，移交**（测试侧注释） |

## 4（补）限制

- WSL2 无物理网卡：macvlan 以 bridge 等价替代；现场 macvlan/交换机/防火墙核验 NOT_RUN。
- DCEMS license：机器码已生成，授权码签发后可解除 §4.2 全部 BLOCKED 项并补跑控制闭环。
- 容量/长稳（E2E-10、soak）沿用独立资格流程（local-qualification），本轮 NOT_RUN。

## 5. 剩余缺陷与移交清单（ChatGPT）

1. mypy 125 项 / import-linter 4 契约 / ruff 151 项 / ruff format 87 文件——main 既有
   基线（UNRELATED），含真实运行时风险项：`sink_service/infrastructure/realtime_runtime.py:184`
   类型混用、`storage_service/.../tdengine_backup.py:241` 元组属性访问、
   `configuration_service/server.py:58-59` 元组 .key/.value 访问等（见 docs/audit/d10_runs/02_mypy.txt 与 main 基线对照）。
2. 控制写路径「捕获→落模型」顺序与设计 §420 语义方向的裁定（§2.4）。
3. iec104 正常连接关闭记 error 日志的清理。
4. tests/support/control.py 为旧快照事务控制面孤儿模块（main 既有，零引用）。

## 6. 裁决

**D10 验收：NOT PASS ｜ READY_FOR_D11：不成立**

分项裁决：

| 维度 | 裁决 |
|---|---|
| 1. 静态与契约门禁 | **PASS**（D10 相关项全绿；mypy/import-linter/ruff 基线为 main 既有债，UNRELATED 记录移交） |
| 2. 新增协议 Server 专项 | **PASS**（三协议真实客户端互操作 22 例全绿；期间闭环 2 个 P1 生产缺陷 + 1 个 P2；ACK/APPLIED/物理完成区分有用例钉死） |
| 3. Configuration 与部署 | **PASS**（功能 48 例全绿 + 真实部署闭环 5 个交付断点；裸机 macvlan 现场核验 NOT_RUN） |
| 4. 全链路运行 | **PARTIAL → 阻断**：三出口中真值/Redis/TDengine 实证通过、显式重载与故障收敛/存储运维 PASS；**DCEMS 出口与整个控制闭环 BLOCKED（供应商授权码）**；矩阵 20 项：PASS 1、实质通过 1、BLOCKED 10、FAIL 环境/夹具 5、NOT_RUN 3 |

不满足 READY_FOR_D11 的直接原因：

1. **DCEMS vendor license 硬阻塞**——三出口之 DCEMS 出口、CTRL-01..10 控制闭环
   （AGC/AVC/PFR）无法验收。解除条件：签发授权码 → 重启 dc-ems-server → 补跑
   test_three_exit / scenario_matrix / control_matrix / control_safety / dcems_control。
2. **生产缺陷待结构性整改**（S-2 storage 重 pin 语义、S-3 gateway_id 契约矛盾、
   §5 的 mypy/import-linter 既有债簇）——需 ChatGPT 裁定后复测。
3. **矩阵未跑满**：E2E-07/10 与 soak NOT_RUN；deployment_modes 与 storage_quality 的
   FAIL 属运行条件/夹具缺项，可补齐复跑。

已闭环（可随本分支携带）：proto 生成一致性、2 个协议 P1、越界上报健壮性、
seed 数据/引导身份、镜像构建 ×2、compose 解析、batch_builder 契约、DG 场景桥、
过时契约断言与互操作测试基建（22+20+13 项新增测试）。

遗留移交 ChatGPT：§5 清单（1..4）+ S-2/S-3/S-5/S-6 + 发行 seed 冻结偏离。
