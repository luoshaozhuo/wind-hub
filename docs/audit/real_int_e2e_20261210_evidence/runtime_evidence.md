# 真实 INT/E2E 运行时证据汇总（2026-12-10，run 20261210-3c9f27a1b6e4）

## 环境与镜像

- Git HEAD = `0ca60ed44ed409353fc5e39c8a1d48d89dca6595`（工作树干净时构建）
- OCI 候选镜像 `windhub-int:0ca60ed44ed4`
  - Id=`sha256:df44330bd04d345b78bdc6aab280257b0bdbcf490a19c03b6b21474aa5a65214`
  - `org.opencontainers.image.revision`=`0ca60ed44ed409353fc5e39c8a1d48d89dca6595`（==HEAD 实证）
  - 所有第一方服务共用该单镜像（manifest 签发器逐角色复核一致）
- Docker 29.2.1 / Compose v5.0.2；WSL2 单 daemon
- 三个隔离 Compose 项目：`windhub-int-{config,infra,business}-20261210-3c9f27a1b6e4`
- 运行时专属网络：`{windhub,device_field,plant_control}-20261210-3c9f27a1b6e4`
  （device_field 为 bridge 192.168.40.0/24 顶替 macvlan，G2 绑定 192.168.40.10）

## 配置供给（测试副本，发行源零改动）

- 发行源 `deploy/windhub_configuration.sqlite3` SHA256 `36315622…` 全程不变
- 第三方 DCEMS JSON `45622fbd…` 全程不变
- 配置副本经 `scripts.rehearse_configuration_schema` 迁移 1.0.0→2.1.0（Configuration 仅接受 2.1.0）
- 三协议 G2 设备/任务：WTG_SIM01(modbus:15321)、WTG_I104_SIM(iec104:2404)、
  WTG_ADS_SIM(ads:48898)；DG 三场景（wind-plant-{physical,iec104,ads}）
- NATS 流：WH_HISTORY(wh.hist.batch.>,file,limits)、WH_DLQ(wh.dlq,max_age=2592000 精确匹配 sink 契约)
- Kafka 主题 windhub-history（3 分区，auto-create 关闭下预建）

## Manifest 签发（tests/cross_module/attest_manifest.py，只读签发）

- `/tmp/int-signed.json`，0600，O_EXCL 一次性
- source_sha==HEAD、config_hash 来自真实 GetDatabaseInfo（`d19acc20…`）
- 12 角色全部真实容器 + 逐角色 OCI revision 标签==HEAD + 第一方单镜像一致
- 占位符递归扫描通过；项目隔离与 run 后缀绑定通过
- （构建期 3 次签发迭代：redis 段补全、TDengine SQL 别名修正；终稿为 v3）

## 真实数据链实测（预热代际 16s 窗口）

| 证据 | 实测 |
|---|---|
| DG 真值录制 | `/tmp/windhub-int-recordings-…/<generation_id>.jsonl` 生成 |
| NATS hist 批（modbus） | `wh.hist.batch.simulation.collector-reliable.WTG_SIM01` 22433 字节 |
| NATS hist 批（ads） | `wh.hist.batch.simulation.collector-reliable.WTG_ADS_SIM` 1110 字节 |
| NATS hist 批（iec104） | **空**（FIND-C：listen 模式无 hist 通路）|
| Redis 实时键 | `windhub:simulation:collector-realtime:<device>:<point>`（TTL 新鲜度语义，生成窗口内存活）|
| TDengine 库 | `wh_simulation_f1f604fc141a8b4c`（Storage 自建）|
| TDengine 宽表 | 6 supertable（含 modbus `st_pt_cda67bc4…`、ads `st_pt_b134eb8b…`；iec104 无——FIND-C）|
| TDengine 行 | 891+ 行（WTG_SIM01），值 1,979,334.5W，质量位图 0x55…=good，2bit/点 qindex=57 |
| Storage Kafka 消费 | 组 storage-main 分配 3 分区 |
| Sink 交付指标 | ems_power_sim delivered 23778/成功率1.0；power_history_sim 288/1.0；gateway_meter_sim 6930/1.0（Common RPC GetMetrics 真实读取）|

## 生产缺陷（移交 ChatGPT）

- **FIND-A** windhub_entrypoint 业务角色 argv 不剥离 → `serve collector` 启动即崩
  （`docker run --rm windhub-int:0ca60ed44ed4 serve collector` 复现；入口测试缺正向用例；
  测试环境以 `python -m collector.main` 启动接线绕行）
- **FIND-B** G2 ADS codec 输入词表（canonical float32/…）与 schema 强制词表
  （meta_protocol_datatype('ads')=BOOL/REAL/INT/DINT，FK 强制）矛盾 → 迁移点集 gw2mw
  全表不可服务（`unsupported ADS scalar type … REAL`）；测试副本以词表别名行+
  自建 canonical 点集实测（透明标注）
- **FIND-C** collector 可靠通道拒绝非 poll 计划（iec104 恒 listen）→ iec104 无
  wh.hist.batch 通路（TC-003[iec104] 与一切 hist 观测不可达）
- **FIND-D** inst_dev_ext_iec104 列名（t0_ms…t3_ms，NOT NULL）不在 IEC104 驱动
  选项词表（t0…t3）→ 按 schema 填值必致设备降级；测试副本以 NULL 省略+放宽约束绕行
- **FIND-E** inst_dev_ext_ads.route_auto_add（NOT NULL 整型）被 ADS 驱动严格
  bool 校验拒绝；SQLite 无法往返 bool → 任何 ADS 设备按 schema 填值必降级；
  测试副本以 NULL 省略+放宽约束绕行
- **FIND-F**（夹具教训）TDengine `AS value` 为保留字语法错误；sink 流校验要求
  WH_DLQ max_age 精确等于 dlq_max_age_seconds(2592000)；DG controller_mode 位于
  模型定义（需 local 克隆）；G2 disabled control 不得携带 simulation 块；
  DG 场景必须有授权网关输出；仓储跳过 NULL 参数列；sink 启动须晚于建流否则
  fail-closed 且账本需清卷

## E2E / D12

- D12 完整 Manifest 需真实外部 DCEMS（server+db 容器与许可）——本环境不可得
  （部署文档明示第三方现场提供）→ D12 签发拒绝/正式 E2E 保持 BLOCKED，不伪造
- tests/e2e 47 项 fixture 级 `BLOCKED: WIND_HUB_D12_MANIFEST is required`（fail-closed）

## FIND-G（冻结测试↔生产契约错位）

- 冻结 INT-11 测试以 `Diagnose(target_id=service_id)` 探测九方法；
  collector/sink/gateway-g1/gateway-g2/generator 五服务返回
  `NOT_FOUND: unknown diagnostic device`（其诊断目标语义为设备级）；
  configuration/storage/commander 三服务接受服务自身目标。
- 影响：`test_int11_common_nine_methods_and_watch_first_frame` 五例无法通过；
  需服务支持自诊断目标或测试契约增加每角色诊断目标字段（交 ChatGPT 裁定）。

## 夹具装配迭代史（透明记录，判据全程未放宽）

Manifest 签发 5 次迭代（终稿 v4）：redis 观测段补全→TDengine SQL 库名时机→
`AS value` 保留字改名→NULL 值过滤→容差 1s（reconcile 契约 ≤1s）；
另：test_env 的 TDENGINE_URL 须含 /rest/sql、REDIS_URL 不带 /0。
其余夹具坑见 FIND-F。E/R 对账 `physical Storage time tolerance must be <= 1 second`。

## 测试战役三轮

| 轮 | 修正 | 主套件 | E/R | INT-11 |
|---|---|---|---|---|
| 1 | SQL 库名 None + AS value | 2P/5F | 1P/8F | 16P/11F |
| 2 | TDengine URL /rest/sql | 3P/4F（003[modbus] 转绿） | 1P/8F | 16P/11F |
| 3 | NULL 过滤 + 容差 1s + reload 批准 | 见终局 | 见终局 | 见终局 |
