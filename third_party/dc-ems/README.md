# DC-EMS 1.1.4-583d5da

构建 Commit：583d5dae6887f2a871f0a99b0c686803258b6877；构建时间：2026-09-12T21:31:48+08:00。

## wind-hub 固定 Modbus 部署约定

本发布包作为 wind-hub 的下游，只通过 Gateway G1 的 Modbus TCP 接入工业测量与控制。设备实际协议、现场 IP、物理型号与原始点名由 wind-hub 屏蔽。DCEMS 的对外 SCADA Redis 同步表初始化为空；wind-hub 自身 Redis/Kafka/TDengine 出口不受影响。

首次部署前按需编辑 `app/server/data.json` 的 `devices` 与 `edgeServers`：现行样例为一台风机 `d10001`，唯一服务器 `gateway-g1:15021`。风机变量的 49 条 `edgeaddrset`、`turbPoint` 和 `emsPoint` 保持固定；增删风机时仅复制/移除设备实例、配置对应 Gateway 监听端口，并同步 wind-hub 标准 SQLite 的 `inst_*`/`task_*` 实例映射。不得将源设备真实 IP 填入 DCEMS。

DCEMS `DbStructService` 在首次空库启动时从 `data.json` 建表并初始化数据，已存在的表不会因重新启动而逐行覆盖。因此需要改变设备数量时，应在**未投入使用的全新隔离测试数据库**中重新初始化；已有业务数据库必须另行执行经确认的数据维护，不允许自动删除数据卷。无须也不提供 `trim-db.py`。

部署流程：配置 `.env` 中独立数据库密码 → 配置 `data.json` 设备实例 → 启动容器并等待自动建表 → 获得实际运行时的机器码与正式授权 Key → 写入 Key → 重启应用容器 → 验证 Modbus/AGC/AVC/PFR 业务。管理员使用 `gen-license.sh` 生成授权码：`./gen-license.sh - < machine-code.txt` 默认有效期 20 年，`./gen-license.sh - 10 < machine-code.txt` 指定 10 年（每年 365 天）；只要求 Bash 与 OpenSSL，无需 Java 或外部 PEM。脚本内置原 `LiscenceUtil` 的固定 RSA 1024 位私钥，**属于管理员敏感工具，不得提供给终端客户、不得放入 DCEMS 运行镜像或客户发布包**；业务服务 JAR 本身仍使用 Java。

## 发布包与部署源码

仓库 `deploy/` 只保存现场部署所需资源；`tools/release/` 保存构建和打包阶段辅助脚本，不复制进发布包。构建结果保持在 `server/dc-ems/target/`、`web/dist/`。最终发布包仅生成于 `release/`，重新打包仅替换同版本目录及归档。

```text
app/server/dc-ems.jar
app/server/data.json
app/web/
config/log4j.properties
config/env.template
config/ssl/README.md
runtime/containerized/compose.yaml
runtime/host-based/dc-ems.service
deploy.sh  start.sh  stop.sh  status.sh
MANIFEST.sha256
VERSION  README.md
```

VERSION 来自构建成功生成的 `.build-info`，包含构建开始时 Commit、dirty 状态、构建完成时间及产物摘要。打包校验实际产物摘要，不把打包时 HEAD 当作旧产物来源。dirty=true 表示构建含未提交源码或构建脚本修改，Commit 不是完整源码快照。

## 现场配置

需要 Bash、Docker Compose 和证书生成能力。复制 `config/env.template` 为包根 `.env`，填写密码、镜像和证书 SAN 等参数。仅支持 `KEY=value`，无 Shell 表达式、变量展开或引号规则。实际 `.env`、db.property、JKS 和运行数据不得提交 Git 或重新加入发布归档。

`deploy.sh` 根据模板生成 config/db.property，容器化连接 dc-ems-db:5432，宿主机连接配置的 DB_HOST/DB_PORT。实际 driver 使用 org.postgresql.Driver；应用 DbService 会回写此文件，因此容器通过可写配置目录和符号链接使用它。已有配置冲突时停止，不覆盖密码。

证书按 config/ssl/README.md 提供或生成。预构建 JAR/Web 原样复制，未修改其中内嵌应用默认配置，不复制旧 ems 文件、现场 db.property 或私钥。

## 容器化部署（Containerized Deployment）

容器模式使用已发布的 `dc-ems-server` 和 `dc-ems-timescaledb` 两个镜像，部署脚本仅加载这些镜像，不会重新构建 Vendor JAR。业务镜像采用 Java 8 运行时，首次启动从外部只读挂载的 `app/server/data.json` 初始化数据库。修改仓库模板后只有全新空数据库才会读取完整的新初始化内容。

两个容器职责：

- **dc-ems-server**：Java 业务与 HTTPS API，通过 Compose 默认网络访问数据库，加入外部 `plant_control` 网络，通过 Docker DNS `gateway-g1` 连接固定 Modbus TCP 地址，并将 HTTPS 端口发布给宿主机。
- **dc-ems-db**：TimescaleDB，仅向内部 Compose 网络提供 5432，不直接暴露宿主端口。

启动前创建/验证 wind-hub 正式 `plant_control` 外部网络，并确保 `gateway-g1` 处于同一网络、指定 Modbus 端口实际监听。不得使用 host networking 遮蔽 DNS/网络契约问题。

执行 `./deploy.sh --mode containerized` 时加载两镜像、校验 `MANIFEST.sha256`、准备 `.env`/`db.property`/JKS、检查 Docker Compose 配置，随后创建容器。数据库与业务数据使用命名持久卷；实际 `data.json` 从当前发布目录只读挂载，运行时密钥文件不加入 Git。


Compose 项目固定 dc-ems；拒绝覆盖其他发布目录管理的同名容器。重复部署同一目录允许，但升级迁移、跨目录切换及数据库备份/回滚需要现场安排。

## 宿主机部署（Host-based Deployment）

先安装 Java 8+、PostgreSQL/TimescaleDB、psql、systemd；脚本只验证数据库认证连接，不自动安装数据库。执行 `sudo ./deploy.sh --mode host-based`。安装到固定 `/opt/dc-ems`，以专用 `dc-ems` 用户运行 systemd service，WorkingDirectory 与 Java 相对路径一致，并授予绑定 80/443 的 capability。

已有非本包管理的目录/service 不会覆盖。同包重复部署先停止 service，再更新应用并保留运行数据；没有自动回滚，安装失败需检查现场后重试。改变数据库密码或模式需人工规划；不自动覆盖旧配置。

## 启停与验证边界

部署编排成功后才写 `.deploy-mode`。随后直接使用 `./start.sh`、`./stop.sh`、`./status.sh`，从任意当前目录均可执行；脚本自动识别模式。禁止直接切换已有部署模式。

现场最小依赖如下：

- 容器化部署：Bash、Docker、Docker Compose Plugin、sha256sum、openssl。
- 宿主机部署：Bash、Java、keytool、PostgreSQL/TimescaleDB client、systemd、sha256sum。
- Python 不是现场 Runtime Prerequisite。

DCEMS 原生 DbStructService 负责首次启动自动建表和从 data.json 填充数据；必须验证初始化完成及关键业务表存在，不能将数据库 SELECT 1 当作业务就绪。现场无需配置 SCADA Redis 接口，仍须配置实际 Gateway Modbus 端口和合法授权。容器启动、数据库 SELECT 1 或 systemd active 都不代表 HTTPS/API/数据库业务链路验收通过。

默认 HTTP 重定向假设外部 HTTPS 端口443；若在 Compose 修改 HTTPS_PORT，需另行配置匹配的入口转发策略。正式证书信任、业务验收、备份/恢复、跨版本迁移和回滚不由本轮基础脚本自动完成。