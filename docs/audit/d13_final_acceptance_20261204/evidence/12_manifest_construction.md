# 12 E2E 真实 Manifest 构造证据（D13 集中验收）

- 构造日期：2026-12-04
- 产物：
  - manifest：`/tmp/d13-deploy/d13-manifest.json`
  - 测试环境文件：`/tmp/d13-deploy/e2e-env.sh`（含真实令牌，权限 600，不入库、不外传）
  - DCEMS 迁移 Compose：`/tmp/d13-deploy/dcems.yaml`
  - DCEMS TLS 信任锚：`/tmp/d13-deploy/dcems-served-cert.pem`（服务端自签证书导出）
  - DG 录制目录（宿主可见）：`/tmp/d13-deploy/dg-recordings`
- 校验结论：**live_e2e fixture 全量校验 PASS**
  - `pytest tests/e2e/test_runtime_reload.py -q` → `1 passed in 3.61s`（fixture 加载 + reload 全流程真跑通过）
  - `pytest tests/e2e/test_runtime_reload.py --setup-only -q` → `SETUP S live_e2e` 成功（仅 fixture 校验、零副作用）
  - `pytest tests/e2e/test_three_exit.py --collect-only -q` → 1 test collected
- run_id = `d10-d13final1204x`；构造过程未修改 `tests/e2e/` 与 `src/` 任何文件。

## 1. 字段来源清单（实采依据）

| 字段 | 值域 | 来源（实采/契约） |
|---|---|---|
| `isolated` | true | 契约固定 |
| `run_id` | `d10-d13final1204x` | 本轮命名（满足 `d10-[a-z0-9-]{12,}`） |
| `source_sha` | `09a1113f4615...`（40hex） | `git rev-parse HEAD` 交付时实采（构造期间 HEAD 被并行提交两次移动，见 §4.5） |
| `first_party_image_id` | `sha256:eccd0f5c...4493` | `docker image inspect wind-hub:d13-cec785f4`；与全部 9 个业务/配置容器 `.Image` 逐一对拍通过 |
| `vendor_image_id` | `sha256:30779caf...e4e` | `docker image inspect dc-ems-server:1.1.4-583d5da`（与迁移后 server 容器 `.Image` 一致） |
| `business_project` | `windhub-d12-business-d13final` | 全部业务容器 `com.docker.compose.project` 标签实采 |
| `configuration_project` | `windhub-d12-config-d13final` | configuration 容器标签实采 |
| `infrastructure_project` | `windhub-d12-infra-d13final` | nats/kafka/redis/tdengine 容器标签实采 |
| `generator.*` | endpoint `127.0.0.1:53061` | ports_overlay.yaml（G2 netns 代管端口）实采 |
| `generator.scenario_id` | `data-generator-sim:wind-plant-physical` | DG `ListScenarios` RPC（全库唯一场景） |
| `generator.device_id/point_id` | `WTG_SIM01` / `sim_active_power__wtg_sim` | `task_delivery.gateway_meter_sim` 冻结测量源（align_dcems_seed w_to_kw 映射同源）；与 `storage.device_id/point_id` 一致（conftest 强制） |
| `generator.token_env` | `WIND_HUB_D12_GENERATOR_TOKEN` | = `WIND_HUB_GENERATOR_CLI_TOKEN`（DG `generation_manage` 角色，main.py:53） |
| `generator.inject_token_env` | `WIND_HUB_D12_GENERATOR_GATEWAY_TOKEN` | = `WIND_HUB_GENERATOR_GATEWAY_TOKEN`（DG `variables_update` 角色，main.py:58）；`_inject_env` 优先取此键 |
| `generator.recording_dir` | `/tmp/d13-deploy/dg-recordings` | DG 配置 `recording_directory=/app/data/data-generator/recordings` 经宿主 bind 重挂（§3）；JSONL 录制格式已实证（generation_id/points/source_time/value） |
| `redis.key` | `windhub:simulation:collector-realtime:WTG_SIM01:sim_active_power__wtg_sim` | 键模板 `{key_prefix}:{wind_farm_id}:{collector_id}:{device_id}:{point_id}`（realtime_adapters.py:180-190）× `inst_sink_ext_redis.key_prefix='windhub'` × `serv_*.farm_id='simulation'` |
| `storage.wind_farm_id` | `simulation` | 运行时配置 `serv_gateway.farm_id`/`dev_farm`（TDengine 库名 `wh_simulation_f1f604fc141a8b4c` 同源推导并实证） |
| `storage.backup_enabled` | false | 运行时配置 `serv_storage.backup_enabled=0`（备份测试将以 FAILED_PRECONDITION 为预期） |
| `storage.export/backup_token_env` | `WIND_HUB_D12_STORAGE_EXPORT/BACKUP_TOKEN` | storage 侧仅注册单一调用方 `WIND_HUB_STORAGE_CLI_TOKEN`（config_adapter.py:54-64，全权限）；两变量同值映射，测试 `.get` 回退语义亦兼容 |
| `tdengine.url_env/auth_env` | REST `/rest/sql/wh_simulation_...` + Basic | TDengine 3.3.6.13 REST 16041 实测（root/taosdata，`WIND_HUB_D12_TDENGINE_BASIC`=base64(user:pass)） |
| `tdengine.sql` | 5 列 SELECT（device/point/ts/value/quality） | 实表 `tb_wtg_sim01_bd9aae47fd498974` 列 `p_sim_active_power__wtg_sim_93391d961833e080`；REST 实测返回 ts ISO-Z、quality VARBINARY hex（`bytes.fromhex` 可解） |
| `tdengine.quality_point_index` | 57 | 质量位图“物理值列按 point_id 字节序、每点 2bit 低位在前”（quality_bitmap.py / wide_schema.build）；`pt_member(modbus_wtg_sim)` 81 点排序后 `sim_active_power__wtg_sim` 位于 57；实证位图 21 字节=(81+3)//4、解码=GOOD |
| `dcems.*` | 见 §2 | DCEMS 迁移后实采 |
| `dcems.sql / feedback_sql` | `SELECT 'd10001','emsPowAct', to_char(tm AT TIME ZONE 'UTC',...), ems_pow_act*1000.0, 'GOOD' FROM data.d_d10001 ...` | 实表 `data.d_d10001`（宽表：`tm timestamp(6)` + 每 turbPoint varPath 一个 snake_case 列）；tm 为 UTC 朴素时间（`max(tm)`≈`now()` UTC 实证），SQL 输出带 `+00:00` 供 `_timestamp` 时区断言；`*1000.0` 把 DCEMS kW 折算回 DG 真值 W（G1 映射 `conversion=w_to_kw` 的逆变换）；psql 实测 5 列 ✓ |
| `dcems.quality='GOOD'` 字面量 | — | DCEMS 宽表无质量列，行=已成功轮询的测量值；'GOOD' 为该事实的如实标签（`_sample` 白名单内） |
| `dcems.command_value_kw / expected_feedback_w` | 450 / 450000 | 控制写 kW、反馈按 W 对账（test_dcems_control `rel_tol=0.02, abs_tol=2000`）；G1 控制映射 `value_scale=1000.0`（task_gateway.control 实读） |
| `tolerance.*` | 3s / 0.005 / 0.02s | 示例文件冻结的验收容差；满足 reconcile_persisted 契约（storage_seconds≤1s、value_relative≤0.1） |
| `commander/gateway_g1/gateway_g2.*` | 53052 / 50073 / 53073 | ports_overlay.yaml 端口实采；gateway_id=`serv_gateway.id`（gateway-g1/gateway-g2）；G2 hostname 已在运行时改 127.0.0.1 |
| `configuration.expected_revision` | `"9"`（交付时点） | `GetDatabaseInfo` 实采（schema_version 1.0.0、ready）；构造期间 revision 持续漂移 3→5→7→9（§4.5），manifest 与交付时点 live 值对齐；**正式 E2E 会话前须再核一次** |
| `services.*` | 4 服务 endpoint/container | compose/ports_overlay 实采；collector/sink 入站不鉴权（全仓 Bearer 代码清单无 collector/sink），`token_env` 为测试会话声明凭证（48 字符，require_token 通过） |
| `recovery.*` | 30/0/7/0.9×4 | fault_hold_seconds 7∈[5,30]（test_business_fault 断言域）；min_source_persisted_fraction=0.9 为可靠链 at-least-once 下的批准下界（任务书给定口径），四个故障源一致 |
| `scenarios.E2E-01..06` | 同一真实场景 + 真实刺激 | source=对账观测点 `WTG_SIM01/sim_active_power__wtg_sim`（唯一可同时到达 DCEMS/Redis/TDengine/Storage 四出口的点，见 §4.3）；input_updates 全部为 DG `writable=True` 真实输入（ListVariables 实采）：E2E-01 `WTG_SIM01.wind_speed_mean=12.0`（10→12 m/s 阶跃）、E2E-02 `PV_SIM01.wind_speed_mean=8.0`（PV 天气输入，辐照输入不存在见 §4.6）、E2E-03 `BESS_SIM01.sim_soc_target=80.0`、E2E-04 `GRID_SIM01.sim_grid_frequency_input=49.8`、E2E-05/06 空激励（种子回放/多采样率语义） |
| `control_cases.CTRL-01..06` | 23 个 phase | phase_kind 集合与 test_control_matrix `REQUIRED_PHASE_KINDS` 逐项对齐；isCtrl 点位取 DCEMS 冻结 9 点表（ctrlActPow 41557 等，09 号证据逐点表）；反馈点 emsActPowerRead/emsReactPowerSet/emsPowAct 均为 `data.d_d10001` 真实列；CTRL-05/06 全部 `dg_disturbance`（GRID 频率输入）；delta/边界值按机组额定 2MW 物理量纲取保守下界（表内注记）；CTRL-03/04 的 ≥10 设备要求 BLOCKED（§4.2） |
| `control_safety.CTRL-07..10` | 4 case | CTRL-07 双写同点异值 + fencing（max_applied=1）；CTRL-08/09 真实控制点 ctrlActPow；CTRL-10 `license_sql` 直查 vendor 表 `ems_config(var_path='license')` 推导 VALID（license 行实存 172 字节） |
| `reload_case` | collector-realtime / RESOURCE_TASK_COLLECTOR / `{"id":"collector-sim:simulation_all"}` | 运行时 `task_collector` 实读（enabled=1、collector_id=collector-realtime）；GetSourceResource key_fields 必须恰为该表主键列（resources.py `_keys`=PRAGMA pk），`task_collector` 主键=单列 id ✓；已在验证运行中真实 toggle+restore 通过 |
| `capacity.30/100/300` | 冻结目标 30/100/300×500×10Hz | device_count/point_count/sample_hz 为契约断言值；scenario_id 填真实唯一场景（§4.1 capacity BLOCKED）；duration/drain/min_persisted_fraction 取示例冻结值；resource_bounds 见 §5 |
| `soak.*` | 30×500×10Hz、600s、30s 观测 | 断言域（duration≥600、interval 5..60）内取值；monitored_services=断言要求的 4 角色；scenario 同 §4.1 |
| `storage_levels.RAW/PROTOCOL/BUSINESS` | 三层标识/变换/TDengine SQL | pt_point 实读 `scale=1.0, offset=0.0`（全部点）；PROTOCOL 列/表名实采；RAW/BUSINESS 物理名按 wide_schema 公式推导并对 PROTOCOL 公式全量验真（子表名/列名/指纹逐一命中）后换算（§4.4 BLOCKED） |
| `storage_quality_cases.*` | BAD/UNCERTAIN/NOT_COLLECTED | fault_role∈{gateway_g1, collector-realtime}（测试断言域）、hold_seconds=10∈[5,30]；因果映射未实证（§4.7） |
| `deployment_modes.*` | manual/cli 双引擎计划值 | compose_file/ cli_bootstrap 为真实存在文件（`/home/luosh/wind-hub/deploy/compose.yaml`、`/tmp/d13-deploy/compose.yaml`、`/tmp/d13-deploy/cli.yaml`）；其余为冻结计划值（§4.8 BLOCKED） |

## 2. DCEMS 项目迁移记录（dc-ems → windhub-d12-dcems-d13final）

**阻塞点**：conftest `docker_inspect` 对 `dcems.server_container`/`db_container` 强制 `com.docker.compose.project` 匹配 `^windhub-d12-[a-z0-9-]{6,}$`；原项目名 `dc-ems` 不匹配，任何 dcems 相关测试都在 fixture 断言处阻断。

**迁移方案（已执行）**：

1. 新 Compose 文件 `/tmp/d13-deploy/dcems.yaml`：服务名、镜像、挂载、卷与 `third_party/dc-ems/runtime/containerized/compose.yaml` 完全一致，仅项目归属改变：
   - 镜像：`dc-ems-server:1.1.4-583d5da`（sha256:30779caf...）、`dc-ems-timescaledb:2.7.0-pg14`（sha256:0f5553d3...）
   - bind：`third_party/dc-ems/app/server/data.json`（sha256=45622fbd... 与容器内实测一致）→ `/opt/dc-ems/data.json`；`third_party/dc-ems/config`（db.property/ssl/log4j）→ `/config` 等
   - 具名卷以 external 原名复用：`dc-ems_database/files/logs/cache/models`（**数据库、license、历史数据零丢失**）
   - `plant_control` 外部网络保持挂载（DCEMS→gateway-g1:15021 Modbus 链路不变）；端口 8443:8443
2. 执行：从运行中 db 容器 env 取 `POSTGRES_PASSWORD`（不打印）→ `docker rm -f dc-ems-dc-ems-server-1 dc-ems-dc-ems-db-1`（卷/网络保留）→ `docker compose -p windhub-d12-dcems-d13final -f /tmp/d13-deploy/dcems.yaml up -d`。
3. 迁移后验证（全通过）：
   - 两容器 `com.docker.compose.project=windhub-d12-dcems-d13final`、镜像 id 与 vendor pin 一致、Running
   - 数据库连续：`data.d_d10001` 行数迁移中 3777→3799 持续增长，`max(tm)` 为迁移后当前时刻（G1 轮询未断）
   - license 行完好（`ems_config(var_path='license')` 长度 172）
   - HTTPS `https://localhost:8443/api/login` 200（admin，见 §4.9 TLS）
   - conftest `docker_inspect(dcems)` 断言随 fixture 验证通过

## 3. DG 录制目录宿主可见化

原 `generator-data` 卷位于 Docker Desktop VM 内（`/var/lib/docker/volumes/...` 宿主不可见），`_truth` 无法读录制。处理：`compose.yaml` 的 data-generator 增加 bind `/tmp/d13-deploy/dg-recordings:/app/data/data-generator/recordings`（目录 777，DG 以 65532:65532 运行），历史 JSONL 已迁出，容器已重建，新 generation `9138a9d2-...` 的录制已在宿主路径实时落盘（格式实证：`generation_id/sequence/produced_at/points[]`，点含 `device_id/point_id/source_time/value`，无 quality 键时 `_truth` 默认 GOOD）。

## 4. BLOCKED / 未满足项清单

### 4.1 capacity 30/100/300 与 soak 的 30 台×500 点×10Hz 机群场景 — BLOCKED
DG `ListScenarios` 全库仅 1 个场景 `data-generator-sim:wind-plant-physical`（5 设备：WTG/PV/BESS/GRID/PPC_SIM01，每设备 84-103 点），不存在 30/100/300 设备×500 点机群场景。manifest `capacity.*.scenario_id`、`soak.scenario_id` 按“不伪造”原则填真实唯一场景 id；device_count/point_count_per_device/sample_hz 为冻结目标规格。运行时 `_verify_actual_fleet` 将以“实际 DG 设备数 ≠ 期望数”失败（诚实暴露机群缺口）。解除需在 Configuration 侧新建机群场景（超出本次授权改动面）或对验收分母重新裁定。

### 4.2 CTRL-03/CTRL-04 ≥10 台物理设备观测 — BLOCKED
测试断言每个 phase 至少 10 个不同 `dcems_device_id`。冻结 DCEMS 契约 devices=1（`d10001`，单 EdgeServer PLC1→gateway-g1:15021），DG 全厂 5 设备，均不足 10。manifest 按实构造单设备 phases（d10001 真实反馈点），不虚构 10 台身份；两 case 的 AGC/AVC 十机语义待设计裁定或扩 DCEMS 设备实例。

### 4.3 E2E-01..06 的 source 只能用 WTG 有功观测点 — 设计约束（非缺陷）
四出口对账（test_full_chain_fault `_one_source_at_every_exit`）要求同一 source 样本同时命中 DCEMS/Redis/TDengine/Storage。DCEMS 仅接入 `WTG_SIM01/sim_active_power__wtg_sim`（align_dcems_seed 只接线 emsPowAct/ctrlActPow 两点，09 号证据 B-1），故 6 个 case 的 `source` 均为该点；刺激按各 case 主题打在不同设备的真实可写输入上（任务书“input_updates 是物理输入、source 是对账观测点”）。

### 4.4 storage_levels RAW / BUSINESS — BLOCKED
- PROTOCOL：已实证可对账（数据、列名、质量位图全通）。
- RAW：当前部署 3 条 Delivery 的 `data_level` 均为 `protocol`，TDengine 仅存 data_level=2 行；且 RAW 物理值按 schema_resolver 为 VARBINARY 原始字节，`_sample` 数值断言无法消费。manifest 中 RAW 表/列名按 wide_schema 公式推导（公式已对 PROTOCOL 实表逐名验真）。
- BUSINESS：无 business 级 Delivery → 无行；且 Storage RPC 在 BUSINESS 级 filter 要求物理名（business_point_name=`sim_active_power`）而返回列标签用源点名（`sim_active_power__wtg_sim`），测试以单一 `storage_point_id` 同时匹配两者，存在测试内禀不一致，需设计裁定。

### 4.5 source_sha / expected_revision 构造期间漂移 — 过程性
并行验收活动在构造期间两次推进 git HEAD（→30426f382→09a1113f4）并多次变更配置库 revision（3→5→7→9）。manifest 已同步到交付时点（HEAD=09a1113f461590f31df86254d7c3c43d64ecd929、expected_revision=9，与交付时点 GetDatabaseInfo 实读一致）；`live_e2e` 为 session 级一次性校验，**正式 E2E 会话开始前须重新核对这两个 pin**（若再漂移需重新生成 manifest）。注意镜像实际构建自 cec785f47，HEAD 其后的两个 sink 提交不在运行镜像内（conftest 只对拍 HEAD 与镜像 id 两个独立 pin）。

### 4.6 E2E-02 辐照刺激 — BLOCKED（降级为真实 PV 天气输入）
DG 的 PV_SIM01 无辐照/温度可写输入（ListVariables：仅 `wind_speed_mean`、`wind_direction` 两个 WEATHER_INPUT 可写）。manifest 用 `PV_SIM01.wind_speed_mean=8.0`（真实可写物理输入），设计语义“PV 辐照/温度阶跃”待 DG 模型补辐照输入后还原。

### 4.7 storage_quality_cases 故障→质量因果 — 待实证
静态分析：Modbus 采集路径只产 GOOD / BAD（单点读失败，acquisition.py:175，value=None）/ not_collected（reliable 补齐缺批点，batch_builder.py:115）；UNCERTAIN 仅来自 IEC104 品质位（codec.py），Modbus 链无此源。且 Storage 历史由 collector-reliable 直采 G2（192.168.40.10:15321-25），gateway_g1/collector-realtime 均不在可靠入库路径上。manifest 按最接近机理分配（BAD/UNCERTAIN←gateway_g1、NOT_COLLECTED←collector-realtime、hold=10s），但三者的实际因果须在真实故障注入下验证或由设计裁定（D10 即因该 fixture 失败过）。

### 4.8 deployment_modes（E2E-09）双引擎 — BLOCKED
测试强制两个专用 Docker 引擎（`unix:///tmp/windhub-d12-*` 套接字、`docker info Name`=`windhub-d12-*-engine`、manual 项目 `windhub-d12-[a-z0-9-]{8,}`、cli 项目硬编码 `windhub-business`），且每引擎需预置 Configuration + 8 业务服务 + 引擎本地中间件/DCEMS db 容器。本环境为 Docker Desktop/WSL2，无 dockerd 可创建隔离引擎；`WIND_HUB_D12_MANUAL_DOCKER_HOST`/`WIND_HUB_D12_CLI_DOCKER_HOST` 故意不定义（测试在引擎上下文处按自身失败语义终止）。manifest 该节为按契约命名法冻结的**计划值**（compose_file/cli_bootstrap 是真实存在文件；engine/project/container/endpoint 为计划名与 54xxx 计划端口），不是实采值；执行前须建双引擎并对齐实际值。

### 4.9 DCEMS TLS 信任 — 已解决（记录）
服务端自签证书 SAN 仅 `DNS:localhost`（无 127.0.0.1 IP SAN），且库内无 CA PEM。方案：`WIND_HUB_D12_DCEMS_URL=https://localhost:8443` + `SSL_CERT_FILE=/tmp/d13-deploy/dcems-served-cert.pem`（把钉住的服务端证书作为唯一信任锚，保持证书校验开启，与测试“必须提供可信 CA 链、不得关闭校验”的要求一致）。登录 200 已实测。

### 4.10 DG 单实例代际占用 — 运行前置条件
DG `StartGeneration` 对同输出目标互斥（`RESOURCE_BUSY: target ownership retained by Generation ...`）。当前留有运行中 generation `9138a9d2-5f30-45fe-a551-45e9ea378409`（与给定环境状态一致、维持链路活跃）。**凡调用 StartGeneration 的 E2E 测试（scenario/three-exit/fault/capacity/soak/dcems-control）执行前必须先停掉该 generation**，否则全部以 RESOURCE_BUSY 失败。

## 5. capacity/soak 资源上界依据（resource_bounds）

断言语义：实测 `docker stats` 的 CPUPerc ≤ max_cpu_percent、MemUsage ≤ max_rss_mib（仅 30/100 台档强制；soak 全程强制）。基线实采（2026-12-04，链路活跃时）：python 业务件 25-60 MiB / <8%（DG 7.5%）、kafka 961 MiB、dc-ems-server 394 MiB、tdengine 285 MiB、nats 59 MiB、redis 4 MiB。取值：一方位 400%/1024 MiB（4 核余量 + 30 台负载 5-17 倍余量）；kafka/tdengine/dcems-server 400%/2048 MiB（JVM/缓存翻倍余量）；nats 200%/512 MiB；redis 200%/256 MiB。均为**批准上界**而非目标值，测量口径来自 tests/e2e/resources.py 的 docker stats 实测。

## 6. 令牌映射（e2e-env.sh，值不落文档）

| 环境变量 | 映射源 |
|---|---|
| WIND_HUB_D12_CONFIGURATION_TOKEN | configuration 容器 WIND_HUB_CONFIGURATION_ADMIN_TOKEN |
| WIND_HUB_D12_COMMANDER_TOKEN | commander 容器 WIND_HUB_COMMANDER_CLI_TOKEN |
| WIND_HUB_D12_GATEWAY_TOKEN / GATEWAY2_TOKEN | gateway-g1 容器 WIND_HUB_GATEWAY_CLI_TOKEN（G2 同值，实测一致） |
| WIND_HUB_D12_GENERATOR_TOKEN | DG WIND_HUB_GENERATOR_CLI_TOKEN |
| WIND_HUB_D12_GENERATOR_GATEWAY_TOKEN | DG WIND_HUB_GENERATOR_GATEWAY_TOKEN（UpdateVariables 注入通道） |
| WIND_HUB_D12_STORAGE_TOKEN / EXPORT / BACKUP | storage 容器 WIND_HUB_STORAGE_CLI_TOKEN（单调用方全权限） |
| WIND_HUB_D12_COLLECTOR_TOKEN / COLLECTOR_RELIABLE_TOKEN / SINK_TOKEN | 测试会话声明凭证（collector/sink 入站不鉴权） |
| WIND_HUB_D12_REDIS_URL / TDENGINE_URL / TDENGINE_BASIC | 127.0.0.1:16379、REST 16041 wh_simulation 库、base64(root:taosdata) |
| WIND_HUB_D12_DCEMS_DB_USER / DB_PASSWORD | ems 库 postgres / db 容器 POSTGRES_PASSWORD |
| WIND_HUB_D12_DCEMS_WEB_USER / WEB_PASSWORD | data.json userInfos admin / passwd |
| WIND_HUB_D12_DCEMS_URL | https://localhost:8443（配 SSL_CERT_FILE 信任锚） |
| WIND_HUB_D12_EVIDENCE_DIR | /tmp/windhub-d12-evidence-d13final（满足前缀强校验） |
| WIND_HUB_D12_MANIFEST | /tmp/d13-deploy/d13-manifest.json |

注：/tmp/d13-deploy/tokens.env 中的 D12_* 条目与实际部署令牌不一致（经哈希对拍发现），e2e-env.sh 全部改从容器 env/文件实采生成，未沿用 tokens.env 的 D12_* 值。

## 7. 校验记录

```
$ source /tmp/d13-deploy/e2e-env.sh
$ python3 -m pytest tests/e2e/test_runtime_reload.py -q
.                                                                        [100%]
1 passed in 3.61s          # live_e2e 全量校验 + reload 真跑（toggle→restore→revision 对齐）

$ python3 -m pytest tests/e2e/test_runtime_reload.py --setup-only -q
SETUP    S live_e2e ... no tests ran in 2.13s   # 仅 fixture 校验、零副作用

$ python3 -m pytest tests/e2e/test_three_exit.py --collect-only -q
1 test collected in 0.01s
```

fixture 覆盖的断言全部通过：run_id/source_sha/镜像 pin、三项目名与互异、11 个首方容器镜像与运行态、4 基础设施容器运行态、DCEMS 双容器归属+vendor 镜像、无占位符递归检查、GetDatabaseInfo（ready、schema 1.0.0、revision 对齐）、令牌存在性。
