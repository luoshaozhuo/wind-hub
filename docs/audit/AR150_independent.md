# AR150 独立复测阶段记录（未完成）

2026-12-25，分支 feat/system-implementation-20261218。初始 git ls-remote 与本地一致，e9075a5f7eb0271d20bfd1afc91662a31a3adc13，树 f4dd5fba61f3e2607a02b7207269526be27c08bf。委托 SHA256 与交接一致。AR149 树 66684decfd5b6ca7169f3d3458210d86fb7ed132，至委托只有两份文本变更。delta.txt 为两段统计。AR140 外层 sha256sum -c 和 verify_archive.py 通过，57 卷、540 项。issues.tsv 继承原始关闭条件，AR140-verdicts.txt 为历史结果，未逐项重新裁决。设计反查和代码审核未完成。

## 原生 Linux 对照

Ubuntu 26.04.1，宿主与业务容器 7.0.0-56-generic，tsc，chrony active，同步开启，Docker 29.10.2 default。20 逻辑核、123 GiB 内存，8 GiB Swap，工作区可用 357 GiB。未调整时钟。外部对照包未核验。

e9075a5f 上启动 python -m tests.support.functional_clock CLOCK.tsv --seconds 180，退出 0。随后执行 control.tar.gz 中的 run.sh，另开 620 秒三钟采样。测量期间修改仅涉及 E2E 测试，未改已加载的 Worker 或调度代码。三钟增量依次 620.072729540、620.072731271、620.046495075 秒，单调钟相对 RAW 快约 42.31 ppm。无跳变或长暂停。观测期间有定向测试负载。详见 pre.log、full.log 和 run.log。

解压 control.tar.gz，在解压目录执行 sha256sum -c raw.sha256 和 python analyze.py，与 results 对比。两组分别取最晚首时标后 2.05 秒开始的 600 秒半开窗。生产 DeviceWorker 加 FakeDriver，每台一个点，每台 6000 个非空唯一样本及固定槽，最大间隔 102.255 ms。纯调度组每任务 6000 次，覆盖 6000 槽。均无跳槽或回退。未证明三协议或双场达标。

## 整改与回归

4042a43f0a79453b7eeb343b81f04a5078cb1763，树 505d8ad028aa91ba362abdce44d47c9b3f644241。仅调整测试夹具类型检查，拒绝将布尔值作为数值。未修改生产或验收阈值。static4.log 保存首次五项错误。final.txt 记录项目范围 Ruff、格式和 mypy 复查，架构 26 项见 static5.log。首次额外检查整个目录包含历史审计脚本，出现 520 条 Ruff 报告和 24 个格式差异，未改历史原件。

pytest --collect-only -q 收集 3691 个唯一 nodeid，较初始增加 test_storage_numeric_evidence_rejects_boolean。沙箱内 SQLite 接纳超时、测试挂起，已终止。宿主按 checks 第四个命令运行，整改前 117 通过、4 跳过，整改后 118 通过、4 跳过。补齐 nats:2.10 后 122 通过。另运行 pytest -q -rs tests/cross_module/test_kafka_storage_commit.py，两项通过。仅限这些文件，不能推断完整恢复或控制安全。

## 未完成范围

Docker 首次构建元数据超时。拉取指定基础镜像后 docker build -f deploy/Dockerfile -t windhub:ar150-4042a43f0 . 成功。functional_worlds 已生成 em 与 dcems，尚未部署。功能组输出 2048 MiB、4 CPU、1843 MiB，未核实运行限制。阶段末 Docker 清单无容器和卷，只有默认网络。未生成许可、未下发控制。双场、独立 AVC、历史重算、追溯、故障矩阵、浏览器、完整门禁及审批均未完成。禁止据此放行。Git HTTPS 推送缺少凭据，尚无远端交付。
