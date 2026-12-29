# AR380 场景 A 启动补证

2026-12-30 北京时间。**隔离 DCEMS 启动 PASS，场景 A 全链仍为 PARTIAL。** 原审计 23893e69c 在未使用厂商签发流程的情况下将缺少预签发许可列为环境阻断。该判断有误。原轮未执行项仍按原分母保留。

独立项目 ar380dcems 和 ar380v1 使用新数据库、十机配置、原 d610746a 候选镜像与 G1。沿用仓库本地构建镜像，以 scripts/deployment/stage_dcems.py --local 校验本地两份归档及厂商其余文件，未修改厂商源码。首次容器部署返回机器码，在私有工作区使用 third_party/dc-ems/gen-license.sh 从标准输入为本机签发一年期测试许可，再次部署由厂商程序写入数据库并重启。未复用历史数据库。厂商原件、签发材料及登录凭据未归档到 Git。

- Server 于 07:22:53 启动，数据库健康。device、edge_server 各 11 行，proface_server 为 0。容器验证了只读数据挂载，plant_control 为内部网络，仅 G1 和厂商 Server 在网。HTTPS 仅绑定 127.0.0.1:19443。
- HTTPS API 登录返回 200。入口 /dc-ems/ 返回 200 且页面与包内 index.html 一致。Chromium 使用隔离管理员账号登录进入 #/dashboard，监控、实时、功率和系统导航可见。测试浏览器会话允许自签证书，独立 HTTPS 和 WSS 客户端以本次部署证书校验。
- G1 的 15020 至 15030 均观察到已建立连接。两段 WSS 共 18 个观测点，实际有功总和有变化。未将连接或同值变化作为命令执行证明，未独立核验 Manager 内部状态或 AGC、AVC、PFR、惯量因果关系。
- 本次仅补启动与登录证据，不追认原有故障、长稳、性能、双授权及完整生产场景。按用户要求保留隔离服务运行。证据见 [启动目录](AR380_dcems_start_evidence/)，私有记录在 ~/.local/share/wind-hub/AR380.work/dcems380/。
