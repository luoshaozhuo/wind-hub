# DC-EMS 1.1.4-583d5da

构建 Commit `583d5dae6887f2a871f0a99b0c686803258b6877`；构建时间 2026-09-12T21:31:48+08:00。

## 接入约定

本包是 wind-hub 的下游，只经 Gateway G1 的 Modbus TCP 接入（Docker DNS `gateway-g1:<端口>`）；
设备协议、现场 IP、型号与原始点名由 wind-hub 屏蔽，**不得**把源设备真实 IP 填入 DCEMS。
对外 SCADA Redis 同步表初始化为空，不影响 wind-hub 自身出口。

- **data.json**（`app/server/data.json`）：按需改 `devices`/`edgeServers`；风机变量的 49 条
  `edgeaddrset`/`turbPoint`/`emsPoint` 契约固定。增删风机＝复制/移除设备实例＋在 wind-hub 配置
  对应 G1 监听端口与 `inst_*`/`task_*` 映射。
- 首次空库启动由原生 `DbStructService` 建表并从 `data.json` 初始化；已有表不被重启动覆盖。
  **改变设备数量必须用全新隔离库重新初始化**，已有业务库只能走经确认的数据维护；不提供 trim-db.py。

## 部署流程（容器化）

前置：Bash、Docker Compose Plugin、openssl、sha256sum；wind-hub 正式 `plant_control` 外部网络已建、
`gateway-g1` 在同网且目标 Modbus 端口在监听。

1. **配置**：`cp config/env.template .env`，填独立 `DB_PASSWORD` 及端口/证书 SAN 等。
   仅支持 `KEY=value`（无展开/引号规则）。`.env`、db.property、JKS、运行数据不入 Git 与发布归档。
2. **首次部署**：`./deploy.sh --mode containerized`
   → 加载 `dc-ems-server`/`dc-ems-timescaledb` 两镜像 → 校验 `MANIFEST.sha256` → 生成
   `config/db.property` 与 JKS → 建容器（命名卷持久化；`data.json` 只读挂载）→ 输出**机器码**后
   退出（未提供授权时退出码 1，属预期）。
3. **签发授权**（管理员侧）：`./gen-license.sh - < machine-code.txt`（默认 20 年；
   `./gen-license.sh - 10 < …` 指定年数，1–100）。仅需 Bash+OpenSSL。
4. **写入授权**：把签发的授权码填入 `.env` 的 `LICENSE_CODE`，再次执行
   `./deploy.sh --mode containerized` → 自动写入数据库并重启 server。
5. **验收**：`./status.sh` 两容器在跑；HTTPS/API 可登录；Modbus/AGC/AVC/PFR 业务正确。

> 机器码绑定运行主机；篡改/过期授权均在启动时拒绝（fail-closed）。若装钥后服务未起，
> 查 server 日志的授权提示并重新签发。

## 许可工具与安全边界

`gen-license.sh` 内置原 `LiscenceUtil` 的固定 RSA 私钥，属**管理员敏感工具**：
不得提供终端客户、不得放入运行镜像或客户发布包。业务服务 JAR 使用 Java 运行。

## 启停与状态

```bash
./start.sh    # 启动（按 .deploy-mode 自动识别模式）
./stop.sh     # 停止
./status.sh   # 查看容器/service 状态
```

三个脚本可从任意当前目录执行。**禁止直接切换已有部署模式**；升级迁移、跨目录切换、
备份/回滚由现场安排，脚本不自动覆盖旧配置或数据卷。

## 宿主机模式

前置 Java 8+、PostgreSQL/TimescaleDB、psql、systemd（脚本只验认证连接，不装数据库）。
`sudo ./deploy.sh --mode host-based` → 装入 `/opt/dc-ems`，以专用 `dc-ems` 用户跑 systemd service，
授予绑定 80/443 的 capability。已有非本包管理的目录/service 不覆盖。

## 验收边界

容器 Running、`SELECT 1`、systemd active 都**不代表**业务就绪：必须验证初始化建表完成、
关键业务表存在、HTTPS/API 通、授权状态有效、现场 Modbus/控制业务正确。
默认 HTTP 重定向假设外部 HTTPS=443；改 `HTTPS_PORT` 需另行配置入口转发。
正式证书信任、备份/恢复、跨版本迁移与回滚不由本包脚本自动完成。

## 包内容

`app/{server/dc-ems.jar,server/data.json,web/}`、`config/{log4j.properties,env.template,ssl/}`、
`runtime/{containerized/compose.yaml,host-based/dc-ems.service}`、
`deploy.sh  start.sh  stop.sh  status.sh`、`MANIFEST.sha256`、`VERSION`、`README.md`。
`VERSION` 来自构建期 `.build-info`（Commit、dirty、完成时间、产物摘要）；dirty=true 表示
构建含未提交源码，Commit 非完整快照。发布包仅生成于 `release/`，重打包只替换同版本目录及归档。
