# AR91 第六阶段独立复测

**不具备功能签发、生产发布或进入第七阶段的资格。** 两种控制源均实际驱动过三台物理模型，正常窗未完整达到 600 秒。断连时停 Sink 后可靠角色仍不可用。全部判断以各自窗口为限。

## 版本和证据

同一开发分支 feat/system-implementation-20261218。初始 GitHub HEAD 为 ed58144f2f911f327b18bff2a4191d7d994c357a，Tree 为 b0ada3e15738cd29257e863776b37de7263963d3。相对 8a0aafd08 变更 30 文件，新增 784 行、删除 115 行。委托、父提交和各树见 [版本](AR91_independent_evidence/versions.tsv)。已复核历史摘要与压缩包，详见 raw/prior81、prior、prior45。

|候选|范围|
|---|---|
|ed58144f2|B0、B1、A1、D1、E、F 原始复现|
|0183a4164fc3909fcdf7aaa8dcba171af6065c8b|Tree 92ba668f52bb040d1d94a6029a2c48cf3854f041。生产修复后实际镜像双场景和 D、G，含其余中断窗|
|35d806dde5a9147f75dc5be77141b19cedda2ec9|Tree 03fc2acd13b371dec31e01ed0eb908f58441ff0a。仅 Storage 测试，重收集、静态与该文件实库复验。raw/finalbinding 对比 src、deploy、tests/support 无差异。未以此提交重跑双场景|
|本报告|审计 SHA 由本文件首次提交确定，见 git log -1 --format=%H -- docs/audit/AR91_independent.md|

[命令与退出](AR91_independent_evidence/commands.tsv) 记录封装调用，子命令、容器、时间及返回见对应日志。目录名 raw、scripts、out 与 ar91 开头的项目路径通过 [索引](AR91_independent_evidence/index.tsv) 定位到压缩包。保留原件摘要及脱敏副本摘要，脚本为诊断记录，不能直接用于现场。命令行参数展开后记录，部分早期 clear 日志复用文件名，已保留退出码，缺原文不推定。监测、交互检查和上传不全在命令表。样本原件是独立消费者输出的身份、时标、质量、摘要和选取的值，未复制完整数据库或全部消息载荷。

## A 场景

用户后一次授权为本机隔离部署、三台模拟风机读写和管理员签发安装最短一年许可。官方两镜像、MANIFEST 和镜像清单 ID 经校验。最初把 config digest 与容器引擎 manifest ID 混比，见 raw/official 与 official3。固定 dc-ems 项目、独占内部 plant_control、第三层覆盖，网络 ID 319e7cd108dec50f0d78ae2a5438a0f6ee15482fd20bfc8b508df3682918af68。依次核对空网、G1、仅 G1 与服务端、标签、实际端点及服务端解析。官方辅助容器断外网，服务与数据库限额分别 768 和 512 MiB。隔离调整未改官方归档。三机只读 data.json SHA256 为 7e443fe1d33f6a59d212f9bf442beccaa0570257b73c5fa6358a4c0a8824f998。

V0 因挂载检查中止，V、A3、A 各在独立新库完成官方冷部署、签发一年、安装、重启、许可计数 1 及登录。V 的探针选错凭据方向，未放行手工阶跃，早期日志曾有 FactoryPoints.calTheoryPower 栈，raw/vtrace 不能单独证明持续故障。按本套联验凭据方向修正后 A3 实控成功，但审查脚本跨文件系统 rename 失败。A 用预置探针重取。最终隔离容器、卷、网络及本轮临时许可载体已清理，未输出机器码、许可正文或私钥。未接触现场。原厂系统存在自动周期指令，未把所有流量计作手动指令。

A 项目 ar91e65f3bc5。Sink 将遥测更新至 G1，厂商服务端读取动态计量并经 G1 Modbus 下控，再由 Commander、G2 到模型。以发出至收到厂商响应之间唯一 G1 入口记录关联请求和命令，按命令 ID 查 DG 执行步，再从评价主题取最近 +25 秒的 good 实测值。六条均 SUCCEEDED、CONFIRMED_SUCCESS、APPLIED。关联不等同于跨系统共用请求号。

|厂商目标与 G1 端口|物理协议|500 kW 执行步及实测 kW|750 kW 执行步及实测 kW|
|---|---|---|---|
|d10001 / 15021|Modbus|1011 / 518.198|2175 / 713.412|
|d10002 / 15022|IEC104|1032 / 494.246|2196 / 688.240|
|d10003 / 15023|ADS|1052 / 497.393|2216 / 637.898|

[实控明细](AR91_independent_evidence/Amanual.tsv)、raw/Atargets、Aphysical500、Aphysical750 和 raw/A 可重查。开始于 Unix 1798038486.045423，最后 WINDOW 488.282 秒，23:16:33 交换余量 196240 KiB 触发保护。未运行同窗浏览器和窗后抓包。A1、A2 是无厂商的软件窗，各有 630.378 和 612.686 秒及浏览器 MATCH，均在后续触发保护，A2 抓包不完整。不能代替 A。

## B 场景

B4 项目 ar91d073fa6a 于 1798036635.890274 开始，561.346 秒后开始保护停机。EM 对 GRID_SIM01 的 1500、2250、1200 kW 目标均实际获接纳，含两次 2250→1200 对照。三机经 Commander、G2、模型、独立反馈链有 18 条 CONFIRMED_SUCCESS 和 CONFIRMED。[反馈](AR91_independent_evidence/B4feedback.tsv) 与 [并网点快照](AR91_independent_evidence/B4control.tsv) 分列。两次 1200 请求约 14 秒后分别为 1173.002、1114.999 kW。目标有效期仅 5 秒，快照已超期。30 秒延长尝试被拒绝，表中 1500+ 仅记录尝试，不能当作有效调节。一次 STEP 与 STDIN 日志交织，按时间数字提取，未补写原日志。不能用指令值、晚到快照或 EE 首次响应证明连续精度、5 秒达标或复现历史 6.8 秒。未验证独立 AVC 正式试验。

B 项目 ar91c95cc2c4 于 1798039167.837816 开始，最后 WINDOW 263.121 秒，23:24:02 交换余量 191980 KiB，274.575 秒后开始停机。此窗只计 1500 和 2250，三机共六条确认，首组三机反馈各约 499998 W，后组约 540577、540328、512310 W，分配与总目标有差距。B0 约 545 秒，B1 最后 WINDOW 599.702 秒、开始停机约 600.794 秒，缺独立窗末抓包。B2、B3 启动阶段触发压力保护。均未替代最终 B。

## 采集、交付和归档

原周期 100 ms，逐点 6000 槽，最大间隔 300 ms，未减少变量或降低 FULL。A1 原版软件窗独立对账 41978 批、125934 条，ADS、IEC104、Modbus 代表点唯一时标分别 5997、5997、5996，最大间隔 354906、268227、381324 微秒。详见 [A1](AR91_independent_evidence/A1points.tsv)。实际 A 可靠端记录三机跳槽 7、7、8，接纳 P99 峰值 63.751、69.699、67.109 ms，持久化 P99 峰值 39.722、60.123、40.895 ms，见 raw/measurements。没有完整原件可还原实际 A 全窗每个槽。

B 的独立消费者在约 199 秒开始顺序采集。只以共同前 190 秒计算短窗，见 [逐点](AR91_independent_evidence/B190_points.tsv)、[分位](AR91_independent_evidence/B190_age.tsv)、out/B190_batch.tsv 和 raw/B190。114 点各 1900 唯一时标，ADS 13 点、IEC104 12 点无显式缺采，Modbus 89 点同一槽 not_collected。三机最大间隔依次 155154、171574、175931 微秒。缺采槽 1798039247670450，唤醒偏差 77.205 ms 加读 29.883 ms 已跨周期，前两次接纳 255.624 和 187.235 ms。PubAck 于 15:20:47.736786 UTC，seq 8843，评价分区 3 位点 3789。相邻约 5.54 秒可靠容器节流累计仅增加 210 微秒，宿主累计 iowait 增加 314 ticks。未取得该槽独占写锁时长，不能将共享调度、浏览器启动或 SQLite 任一项定为唯一原因。用户提供的锁阻塞实验只作背景。

三路为 power_history_sim、business_history_sim 至 windhub-history，以及 evaluation_sim 至 windhub-evaluation。前 190 秒 13300 批逐批匹配 PubAck、独立流序号、三路一次投递、Kafka 39900 条有序摘要及设备，最大源年龄 547432 微秒。单路 ACK 顺序另查 raw/orderB。out/Bpoints.tsv 等按原 600 秒框架扫描未完快照，截断尾部和跨主题抓取时间差不是实测丢失。Kafka 确认不等同于 TDengine 落库。

A 发端 44 条，B 三实例 4029、44271、12 条，B4 另为 4178、86849、58 条。各自 final 与去重后 stored 数相符，未见 final dropped。见 raw/bizA、bizB、bizB4。缺停控后的完整 Storage 逐实例集合，未签归档完整。普通 AGC 不赋予试验号和轮次。

## EE、CLI 和真实 Web

[在线与历史 A](AR91_independent_evidence/Aevaluation.tsv) 有六条手动阶跃相关有样本事件，另有启动期 INCOMPLETE。首组 Modbus 在线和重算均 221 个样本、延迟 0.100594 秒。IEC104 首组登记 219，简化代理为 220，仍需核对窗口边界。代理按事件前一秒至结束取 good 有功样本，以相对基线同向超过 1000 W 计算延迟，不代替完整冻结算法。A 全机曾返回 PARTIAL，六段仅一段完成，删除和写入各一，历史质量或边界不满足覆盖条件。未将未覆盖段计为成功。

[B](AR91_independent_evidence/Bevaluation.tsv) 三机在线样本 220、220、221，所取 Modbus、ADS 重算分别与在线相符。B4 独立窗 ADS、IEC104、Modbus 延迟 1.500449、1.499983、1.399627 秒，前两机重算同值。普通事件 NOT_APPLICABLE 不代表正式试验合格。ee_event JSON、算法和配置摘要、试算、替换、左闭右开删除、冲突、队列与取消见 raw/A、B。B4 观察 340 个检查点，慢活跃水位年龄代理 P99 0.981 秒、最大 1.178 秒。缺持续有事件的同条件锁等待、提交及完整恢复轨迹，不能签在线隔离或全部历史归因。

两窗 EE QUERY 操作任务被拒绝，TASK 停至 STOPPED、启动返回 WAITING。真实 CLI、跨场拒绝、操作查询及 Common 调用见原日志。B 使用独立五种凭据与 Storage 只读绑定，真实 HTTPS 浏览器访问 Admin、全场、分组、设备、事件和参考曲线，切换近一年、半年、月、周，1440 和 390 宽度无整页溢出。导出 7070 字节，Collector 任务与 CLI 同为 RUNNING、修订 0。精确范围查询为空。浏览器会话 API 三项 202 后请求取消，两项 StartReplay 最终 CANCELLED，DeleteResults 已 COMPLETED。未证明删除了非空结果。完整编辑发布、历史版本、无 Storage、撤权迟到及每条曲线一致性仍缺证，API 调用不代替页面点击。

## 故障与修复

1. D1 的 sink.stream 和 F 的 sink.restart 可见 InvalidStateError，分别有三路 0/3603/0、5955/0/0 未清。raw/late_before 在 nats-py 的 _process_pong 复现已取消的 Future 被回填。0183a4164 修改 src/sink_service/infrastructure/adapters/inbound/reliable_message.py 和 tests/sink_service/delivery/test_reliable_window.py。每个 Durable 至多一个在途 flush，等待期限只限制等待，客户端自行结算，保留 ACK 规则。raw/late_final 两项通过，Sink 套件 347 项通过，D、G 无同类异常。迟到 PONG 根因可信度高，不能据此解释全部积压。
2. D 首次 Kafka 重启从 1798035862.003845 至 1798035907.899340，45.895 秒恢复，3213 批、9639 条摘要及三路顺序可查 raw/reconD、orderD。第二次断连在途停 Sink，30 秒容器宽限内耗时 19.497 秒，退出 1，OOM false。19 秒受控期结束可靠进程仍未结算，重启报 previous I/O not released，末次积压 8337/8337/8344，lag 为零时数据年龄仍约 117.9 秒。隔离有效，自动恢复失败。需保留责任记录、核实外部写入和原生完成，再按授权恢复。未解除围栏或重发未知写入，缺完整线程栈和受控解锁证据。
3. G 串行重启 EE、G2、可靠 Collector、健康 Sink、Kafka、TDengine，六次均有 RESUMED True。G2 失租时模型停止输出。G 的 Storage 有精确读回 1 行，初版 E 单独重启另有 2 行。不能代替全分片、所有活跃连接及组合掉电试验。
4. raw/suite_storage_service 原测试双行均落库、精确读回后仍要求阻断。35d806dde 仅修改 tests/storage_service/ingestion/test_backend_multitable_real.py。真实部分绑定必须保持围栏，完整写入但读回不可用必须四次只读后保持围栏，完整命中仅执行一次并连续确认 0、1。补测首版在未决表读取时遇预期拒绝，改用独立 SQL 核对物理行并断言业务读被拒绝。raw/rerun_receipt2 全文件 12 项通过。两个修复均为自修自验，未代签 FIRST 或 SECOND。未修改部署、种子、设计、验收标准或门禁。

## 回归与剩余资格

Python 3.12.16。干净导出结构 353 文件，Ruff、格式 1095 文件、mypy 584 文件、26 条架构契约、Proto 与 API 生成物通过。原工作区存在历史退役目录，结构检查失败，未清理无归属缓存。Vue 类型、ESLint、Prettier、Vitest 75 文件 258 项、Playwright 真实与 Mock 各 1 项及生产构建通过，保留分块大小警告。TDengine 专项选取 28 项通过，登记与 CLI 80 项通过，挂载受限 18 项另在私有命名空间通过。测试导出树仅对专用 TDengine 施加 768 MiB 上限。原候选 [3598 项](AR91_independent_evidence/nodes0183.tsv) 去重 3430 通过、1 失败、167 未执行。[更新后 3600 项](AR91_independent_evidence/nodes.tsv) 按节点历史汇总 3433 通过、167 未执行，含新增 2 项。未重新运行全部未变套件。未执行项含 E2E、硬件、INT、恢复与负载前提，不计通过。

[资源](AR91_independent_evidence/resources.tsv) 及 [峰值](AR91_independent_evidence/peaks.tsv) 为采样值。场景最低可用 2085964 KiB，最大 Swap 使用 1905172 KiB，单容器工作集最高观察 664.6 MiB，未观察到新增 OOM。B3 在容器数据形成前即触发 PSI，详见项目 stats。磁盘时序 raw/io 自最终 A 中段起补采，非全程。两场景、构建与重型套件串行，未运行 taosdump。自设 SwapFree 保护线在各次诊断由 1000000、786432、524288、327680 至 196608 KiB 逐次调整，保留可用内存、快速换页、容器及 PSI 保护。正常窗已因保护提前拆除，未完成原定全部停控排空取证。[退出](AR91_independent_evidence/shutdown.tsv) 中 inspect 为秒级上界。短窗不足以排除泄漏。

[127 项裁决](AR91_independent_evidence/matrix.tsv) 和 [逐项字段](AR91_independent_evidence/verdicts.txt) 保留历史列。见 [本轮及 AR81](AR91_independent_evidence/findings.tsv)、[跨轮问题](AR91_independent_evidence/issues.tsv)、[131 行台账](AR91_independent_evidence/carry.tsv)、[AR44/45](AR91_independent_evidence/legacy.tsv)、[授权](AR91_independent_evidence/authorization.tsv)、[八项暂缓](AR91_independent_evidence/deferred.tsv)。raw/denominator.tsv、reverse.tsv 记录设计与接口定位，2716 条反查中 177 条重点，未完成全部逐语义复核。未逐项重现的旧问题保留原责任与关闭条件。仍需在资源充足的独立环境按原约束完成双窗、确认未决写入的正式恢复路径、补齐正式试验配对、AVC、INT/D12 和独立审批。无需再为本轮模拟控制补授权。

从 docs/audit 执行 `sha256sum -c AR91_independent_evidence/sha256.txt`，再按 index.tsv 的 archive、path 和 archive_sha256 复核包内文件。摘要清单不含自身。
