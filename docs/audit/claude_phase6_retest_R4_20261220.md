# wind-hub 第六阶段独立复测 R4 · AR21

2026-12-20，独立结论为不通过。架构与评审门禁有可复现反例，Storage 正式适配器批次出错，系统和发布均退出 1。软件、双管理机、INT、D12、现场硬件均不具备放行依据。不建议进入第七阶段或生产发布。

## 版本与方法

指定与最终被测均为 3b96cf4d190b2e47816b092852e006d0512365ec，Tree db64f26de5053ab7d87216b02146ba8bfabb3dd2，父 ee83b007ba7349a9808ae3b5784f28b98bafa69e。独立 detached 工作树，wind-hub Conda Python 3.12.16。无测试修复提交，无生产、设计、数据库或判据修改。写入基线 0b078e96821a3e4e11e1a2806a07b47bc2d7ffa7，Tree 8068b347d88d3de731b05ac235b3e6dc2351ca06，仅审计目录前移，已另获追加授权。审计提交及树见推送后回执。main c9d68caadc9e10cd6f7cf89ff286603972f6179c。

R3 cb2ca46e71658b6bf22f732d9ceeaa3b615e1f23，审计 a13c74c92a231eea45bfe032294c562a2843f045。完整历史，R3 清单 28/28，R2 104/104，e4a2236685a4faa95aba5f1c4cbf8dd1fc8e9444 历史 SQLite blob 729ea51d06ab3d67c4deea145cad55e889149af6。AR10 输入 SHA256 2092dc93688723b9dde8518c04f79cbfd44822314b188ca6149af3c8e7787881。十次提交涉及 130 路径，+3577/-2413，含 86 源码、16 设计。参见 raw.zip 的 versions、diffs、changes.diff、design.diff 和 design_changes.tsv。历史结果仅作比较。

## 阅读证据

[同名证据目录](claude_phase6_retest_R4_20261220_evidence/) 中执行 sha256sum -c sha256.txt。index.tsv 按路径区分原件与脱敏件摘要，commands.tsv 对应命令、时间、输出及退出码。受控原件在本机 /tmp/windhub-ar21.kfsfwJgR/E，限授权持有人按索引复算，临时目录无永久保留保证。raw.zip 含日志、门禁记录、评审和采样，junit.zip 保存逐节点结果，negative.zip、drivers.zip、browser.zip 对应负例、外部驱动和截图。按命令记录重建隔离目录和环境后运行驱动。部分诊断沿用旧探针解释器并指定候选源码路径。domain、owners、fault2、fault4 的接口失配、late 的 cookie 复制及 ready 的环境变量缺失均保留，仅外部驱动适配后再测。正式结果不跨批次补齐。

下列同目录 TSV 构成本报告逐项附件。responsibilities、architecture、decisions、findings、ee_tc、cli_tc 包含条款、定位、命令、观察、责任、建议、再验及原件指针。设计文本检索锚点仅供导航。受限通过仅覆盖实测子集。review.tsv 为脚本输入评审，四项失败、十一项阻塞，未作完整签署。

## 架构和业务

538 文件扫描未发现立即加载环，区分 6 处类型依赖、3 处立即和 30 处延迟跨模块依赖，三种加载顺序成功。OpenAPI 前后摘要相同，契约、proto 和 SQL 对比无差异。消息投影探针及 EE 事件对照仅支持所测路径，随机结果 ID 有差异。ARCH-01、09、13、15 失败。55 项中 WS-01/02/03/06/07/09/12、CFG-02、OTHER-04 失败，DEP-05/06 阻塞，44 项受限。DEC-05/07 失败，02 阻塞，另四项受限。

- Web 入站 identity.py:221、routes.py:50、project.py:45、runtime.py:370、deployment.py:255、publication.py:94 仍参与规则判断或协调。lockprobe 在 routes.py:153 的任务读取中注入慢处理，独立会话读取同等等待约 500 ms，两者 200。应将决策下沉用例，按资源协调，重验慢读与无关会话并发。late2 登出后迟到请求及旧凭据均 401，偏好重放 200/200/409。confirm 两连接竞争一成功一冲突，五种不匹配均拒绝。
- Configuration persistence/domain_policy.py:76 混合派生规则、SQL 和协议，应保留存取和翻译，抽离规则并对照两条编辑路径。extra4 编码失败回滚库字节一致。1024 项进程缓存可逐出，重启后同键会重新执行，强幂等需要另批持久化设计。EE 千组有理数计价对照及授权 3 允 9 拒通过。EM 见 timing1–3，复制、撤权与恢复仍限所测组合。
- physical、jobs_final 覆盖 14 种方法及半循环、0.0635/0.064/0.0645，单独或同步篡改至 0.128 被拒，无新增成功产物。Watch 默认与继承忽略信号、整组及发布所选用例通过。CLI-TC-06 仅单端点，tests/scripts/ci/test_module_tc_ledger.py:710 所需现场覆盖未齐。
- GATE-01 见 neg4.log，自洽但无关或重新绑定的 XML 可获局部通过。GATE-02 见 replay.log，60 项原件一致，但阶段重算可接受 1 改 17 或无关 XML，缺件和退出冲突被拒，整体仍 NO。应绑定候选实际调用、预期节点与原始计数，逐一重放负例。GATE-03 的通过仅指漏项核账正确。

## 门禁及首败

静态检查和 wheel 通过。modules.tsv 双列，脚本 9/15，Configuration 独立失败，另八项受限。gates.tsv 和 invocations.tsv 给出每批选择、未选、退出与 XML。R3→R4 系统跨模块 31/78、全链 2/50、安全 166/166 均相同，前两组分别阻塞 47、48。Release 后端 3002/3040→3010/3048，均阻塞 38，矩阵均 17/17。两轮系统和发布均退出 1。R4 性能 69/69 退出 0，有界 soak 427/436，阻塞 9，退出 1。

transitions.tsv 全量 3471→3479，新增 8，无删除移动。最差结果 3368 通过、95 阻塞、15 失败、1 未授权 ADS 硬件未执行，软件未执行 0，无 pytest 跳过。414.tsv 与 omitted.tsv 逐名核对，Release 两阶段并集仍漏 414，无新增。可靠性 316 中 285 通过、31 阻塞，其余 98 中 71 通过、26 阻塞、1 未执行。其他批次结果不计入 Release。

R3 Storage 适配器 157/158，发布器失败。R4 主测 536/536，适配器 143/158，test_missing_wide_table_real.py 的 15 项在 Docker 端口 49665 映射时返回 500，均为 setup 错误。issues.tsv、mixed.tsv 与 retest/adapter.xml 记录诊断复跑 15/15。测试方核查端口竞争并重跑整个正式门禁，保留首败。

## 容量、恢复和环境

- test_storage_capacity_publisher.py:190 串行入队异步收回执，含排空计时。单分区 300×600×500、幂等全确认、180000 行、四份样本，4861.55 行/秒超过 2850。legacy64 复现超时，对照 64/128/256 为 4157.231/4770.230/5298.702。发布器未入 Release。Sink 见 cross.xml 两项，Storage 三次 30×500×10 Hz×600 秒各 18 万行、9000 万点，确认提交落库相符，积压冲突未知均零。详见 storage_pytest-292/293/313 对应 JSON。未证明 D12 三出口。
- EE 新组 0→5→9 两事件。rebalance 双分区中断本地 6、Broker 5 后恢复至 9，assignment 为模拟。正式 TC 台账除 05 外有八项缺口，独立 TC-01/04/09 阻塞，余六项受限。load.tsv 基准 30 台 10 Hz 三轮 P99 为 886.607/198.548/206.333 ms。12.5 Hz 首轮 80 ms 与 100 ms 绑定不符，tracking.py:263 精确回看 200 ms 无样本，StatisticsError，中止变频。fixed.py 固定 10 Hz，每档三次各 600 秒，18/22.5/27/31.5/36 万行，最高档 17940 事件，P99 为 193.895/178.430/189.944 ms。存在并行负载，未独占资源，不能据此定容量上限。
- Web 全新安装、API、类型、Lint、格式、构建、Vitest 245 和 Playwright 2/1/1 通过，截图未穷尽角色与断点。正式 INT 六次下载超时，Web 正式配方依赖 numpy 下载超时。离线轮子诊断镜像 HTTPS 首页 200、匿名 401、登录 200、预览 404，SQL 16/15 和隔离计算可加载。须在依赖可达环境重建正式镜像并复验完整业务、重启、回滚。
- 单 Docker 引擎。fault5 注入 RuntimeError/SystemExit 记录 completed、unknown、blocked 及冲突 409。须提供两台独立可信引擎与管理机，核实身份、漂移、互斥及未知状态后再试。另需隔离 INT 与 D12 完整清单、反馈值链和三出口对账，现场另行授权。未借用业务栈。仅清理本轮临时容器与按身份确认的镜像，见 clean4.log。未对既有业务做全量前后快照。
