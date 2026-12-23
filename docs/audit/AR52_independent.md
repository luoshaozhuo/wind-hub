# AR52 第六阶段独立复测

2026-12-23，上海时间。**功能就绪未通过，正式门禁和第七阶段保持阻断。** 场景 B 在同一套生产容器中运行 630.95 秒，取得三机有功闭环、评价落库、历史重算和应用证据。采样缺口和延迟使该窗口不能签为连续正常运行。场景 A 缺本机 DCEMS 许可与签发授权，仅运行独立分支 253.99 秒。没有将两次 B 或 A 的结果拼接。

[逐项裁决](AR52_independent_evidence/verdicts.txt) · [场景矩阵](AR52_independent_evidence/matrix.tsv) · [问题与复现](AR52_independent_evidence/issues.tsv) · [历史裁决](AR52_independent_evidence/legacy.tsv) · [原台账映射](AR52_independent_evidence/carry.tsv) · [原始证据](AR52_independent_evidence/raw.zip) · [摘要](AR52_independent_evidence/sha256.txt)

## 基线与证据边界

GitHub feat/system-implementation-20261218 首次 fetch 与本地均为 d5b6ce619af98501ea122f4a5c306b5d0d5df59e，树 e8ee440e26b51ffec78908fbb56430fa08f23d23。main 基准 c9d68ca 是祖先，27682647 → 0798f0b3 → d5b6ce61，差异 88 文件。Python 3.12.16。初始工作树干净。详见 versions.tsv、log/source、review、permissions、prior、priorread、zip。AR45 清单七个文件逐一通过，系统无 unzip，改用 Python 校验 ZIP 全部条目。宿主 cgroup 根缺少 memory.events，另读 init.scope。

初次运行 tests/energy_evaluator/test_crash.py:193 失败。两次独立计算的四个 EventDetail 在原有规范化后仅 computed_at 不同，见 log/compare。ledger.py:423–424 从实际系统时钟写入。单独提交 c050014c6dfc42fe628cf550299e169dd98e692f，仅改该测试，在跨运行比较前按真实运行区间校验时间，保留同库重启原件比较。复跑通过，含四个故障切点。最终被测树 e072828827ae1afd12585f50513af4ab747dae53。两轮镜像均从 git archive 构建，实际场景仅使用后者，见 log/identity。原版定向测试归 d5b6ce61，复跑和联验归 c050014c，未重跑无变化的所有模块。审计 SHA 见远端包含本报告的提交，避免自引用。

## 场景 B

1. log/B，ar52a14fa870。真实三机、共享 GRID_SIM01、G2、双采集、可靠及实时分发、历史协议数据、独立业务主题、EE 在线跑通。最后成功节点是在线查询和协议历史回读。首个历史失败为试算“历史数据为空”。Storage 只订阅历史目标，EE 只查业务级。B 原版未作为 600 秒验收。导出探针误按 UTF-8 解码 ZIP，后续按二进制核验。该批初查序号未包含场站设备 simulation，不能据此认定丢失。
2. log/B2，ar52d5b9f448。仅在新隔离配置副本追加 business_history_sim，由生产 Sink 同时向历史目标交付业务级，保留协议级与单独 windhub-evaluation，未写入业务数据或修改生产代码。详见 supply。Configuration 启动同步后使用实时库只读快照运行 preflight，先 audit 再逐机 start、stop。在线哈希 d99a76f413d6c23bc4a923b4ab891617eb3242572d6807393abeec477a1cee67。通用探针误选令牌产生 UNAUTHENTICATED，改用 EE 专属身份核实。独立 QUERY、CONFIG、TASK、REPLAY、DELETE、Storage EE 凭据与新卷。
3. 先在任务未开时请求控制，再重启 EM 并开任务。授权仿真 RPC 切换模式，三次 APPLIED。AGC 1500、2250、1200 kW，审计流共 15 个不同 CONFIRMED_SUCCESS，三机各五次 output 与 dispatch。IEC104 读取 demand_feedback。证据为 B2 的 STEP、SAMPLE、windhub.commander.audit、CONTROL 和 Redis 读回。未取得第一次接纳前拒绝的完整摘要与后续状态关联。Commander server.py:350 返回绑定请求的摘要，EM commander_client.py:483–488 仅在权限拒绝且摘要匹配时结算。测试中的模拟拒绝不能代替真实丢回执、旧未决和摘要错配验收。没有 AVC 闭环证据。
4. 停控后通过只读 taosws 游标扫描 control_trace，不按大结果集排序。Storage 重启前后均为 3812、98355、15 条，合计 102182。各实例从 1 至末序无缺口，重复与错误 evidence_id 均为零。包含 132 条 compute、15 条 output、15 条 dispatch。未发现 AR45 backlog 3328 再现。未获得独立生产端末序及全部逐条 ACK，无法排除未入库尾部缺失。

## 时效与评价

B2 BEGIN 1797987105.055128，按最初 600 秒左闭右开，扫描评价主题至取证时的分区末端。下表单位为条、毫秒，未采集列按单个必需信号计数。乱序为相邻到达记录时标倒退次数。详见 census 与 log/B2 中 CENSUS。

| 设备 | 唯一样本 / 理论槽位 | 未采集 | 中位周期 | P99 | 最大间隔 | 乱序 |
|---|---:|---:|---:|---:|---:|---:|
| Modbus | 5283 / 6000 | 526 | 100.105 | 292.934 | 706.813 | 169 |
| ADS | 5936 / 6000 | 39 | 100.064 | 156.417 | 562.431 | 181 |
| IEC104 | 5924 / 6000 | 53 | 100.006 | 168.481 | 501.261 | 194 |

- 最大间隔均超过任务绑定 300 ms，可靠 Collector 曾报告 late_discarded 889、skipped_slots 1289。末端年龄一度超过 17 秒，随后恢复。分区末端年龄不能代表每个设备的延迟。未全量比对 Redis 和 Storage 的所有测点。bizcheck 故意以协议数据查询业务级确认有无供给，转速和扭矩等单位不同。相同等级核验见 match3、biz。
- 首个阶跃 ADS 与 IEC104 在线样本 217、219，历史为 220、221。在线封窗后迟到 3、2 条。Modbus 在线 214，包含缺证，结果 INCOMPLETE。独立脚本 truth、online、qc 读取原始 Kafka 信号，以前一秒均值及有双侧证据的左端前值保持重建基线，按方向首次超过 1000 W 计算延迟，人工边界不计样本。ADS 幅度 879337.2 W、延迟 0.505436 s，IEC104 幅度 867879.5909090908 W、延迟 0.600025 s。与线上、历史一致，均满足 5 s 条件。首轮 log/B 的数值另存于 SAMPLE 和 RESULT。未独立覆盖全部算法、规则组合和连续账期。
- EE v1_3 BR-04/05 采用当前试算、覆盖、删除规则，未使用旧复核与采用机制。ledger.py:67 起读取算法实现文件构造摘要，结果 JSON 存于 ee_event，检查点、未决、操作分表。见 SCHEMA、RESULT、log/analysis52。未单独变异源码验证每个摘要依赖。新旧版本混接、变更规则及跨账期边界未全覆盖。
- B2 首次整段回放因质量条件拒绝。对有证据的 ADS 与 IEC104 窄窗口试算和覆盖成功，写入两条。ADS 起点 00:51:46.453850 UTC，前后各取一微秒区间，作为右端未删除，作为左端删除一条。重算补一条，多机删除两条再补两条。显式全选在零事件小区间执行。原始失败和部分成功见 phase2、phase3、phase4、narrow、long。队列满返回 RESOURCE_EXHAUSTED，异权取消受拒；未充分证明全过程 FIFO、崩溃后分段续跑和操作中配置切换。
- 三组 TICK 共 165 次，约每秒采样，组内相邻总位点至少增加 40。活跃分区最慢水位年龄 P99 14.838 秒、最大 15.730 秒。只读 SQLite 检查点查询最长 4.84 ms。十段重算完成四段后因质量 PARTIAL。水位年龄包含上游积压，非纯算法耗时。未测得每次写锁持有时长及精确提交间隔，不能签发在线隔离。见 log/analysis52、log/B2 LAG、TICK、history。
- CLI 实际调用任务、事件、统计和操作查询，试算 67fdbeea7b8948a2a618e3157aad5e13 完成。net health 仅限登记服务。Web 中登录、任务查看、角色分配、跨场拒绝、注销后迟到响应 401 均有浏览器证据。通过会话 API 执行 EE 写入和取消，未覆盖所有页面点击路径。

## 场景 A 与恢复

log/A，ar528360aff5，独立网络、卷与身份，采用同一业务历史供给方法。G1 在 192.168.50.10 监听 15021–15023，G2 在 192.168.40.10。三协议物理模型、采集、分发、Storage、EE 消费、零事件试算、应用查询和取消均已执行。最先阻断于 Vendor 控制实例的许可和签发权限，见 authorization.tsv。未用 EM 代控，未生成受控阶跃，不能据空结果确认在线评价正确。初始状态探针字符串拼接错误和空审计流读取序号 0 错误保留在原件，分别用 statusA、auditA 重查。

浏览器 EEWRITE 的三个操作经 OPDB 复核均为 CANCELLED。停 Storage 时四分区位点推进，试算失败并返回 _InactiveRpcError，恢复后同区间新请求完成。该错误未给出明确业务原因，建议返回可识别的下游故障分类。恢复证据以 STOPPED、inspect、GetTaskState 和后续回读为准，不能从重启命令成功推断业务恢复。

### 恢复失败与责任边界

- A 故障阶段保持客户端运行，依次重启 Storage、EE、NATS、G1、Configuration、G2、实时及可靠 Collector、Sink、Kafka、TDengine、Redis、Data Generator。G2 30.375 秒后退出 137，Docker 未标记 OOM。Data Generator 报失去目标租约并拒绝输出，未绕过保护。最终先停采集端再停 G2 时退出 0。详见 52-07。
- Kafka 中断后出现 NodeNotReadyError。09:12:28 和 09:12:41，EE 处于 FAULTED / INPUT_FAILED，Kafka 末端有新鲜业务样本，分区 0/3/5/10 的积压由 760/1199/380/427 增至 1019/1587/509/556。异常观察器没有输出导致任务终止的完整异常链，不能推断为 AR45 微秒问题复发。见 52-08。
- TDengine 重启后，历史读回仍可执行，写入出现 STMT2 异常、未确认和分区阻断。读通不能证明写入恢复，也不能将未确认记录直接判为永久丢失。见 52-09。
- NATS SIGINT 退出 0，保留重启前后流状态。独立无网络容器以 SIGTERM 退出 1，见 log/term。B2 中 Storage 重启前停止耗时 1.329 秒，A 为 0.454 秒。Kafka 和 TDengine 容器退出 143，未据此签发全部优雅停机。没有执行 taosdump。

## 资源与证据说明

- 宿主 7712412 KiB、Swap 2097152 KiB。峰值按总量减可用量估算，包含其他进程，不能当作单一模块 RSS。resources.tsv 为约四秒一次的宿主采样，CPU 按相邻 /proc/stat 差分；peaks.tsv 按容器 Docker stats 工作集、CPU 和 PID 取样本最大值。容器执行期另见每项目 stats。日志计时用本地时区，业务事件及部分容器为 UTC。并非所有短时容器都采到峰值。无全局泄漏排除结论。
- B2 在长范围归档分页期间 TDengine 工作集从约 356 MiB 快速升高，cgroup 触限计数达 389，无 OOM。暂停再次大范围排序查询，宿主可用约 2.7 GiB 时仅给该隔离实例从 768 调至 960 MiB，未加 Swap、未禁用保护。后续匿名内存从约 735 回落至约 527 MiB，峰值工作集 774 MiB。不能声明原预算稳定通过。分配器、排序缓存和真实泄漏仍需区分。log/tdmem 首次 shell 展开失败，tdmem2、tdmem3、tdwatch 补证。
- raw.zip 仅含脱敏文本、诊断脚本、命令和运行输出，排除引导密码、私钥、真实凭据和库副本。index.tsv 对照原文件与脱敏条目 SHA256。commands.tsv 的批次返回码不代替内部 RPC、容器和用例裁决。场景日志含嵌套命令与退出码；部分临时脚本在批次间调整，收录末版，不能据此逐字重建所有中间操作。原有失败保留，未补造缺失证据。测试局部失败、未执行或证据不足的分项见 verdicts.txt、issues.tsv。

## 检查范围与未闭合事项

- Ruff check、format check、mypy src 584 文件、架构 26 条、RPC 和 API 生成校验通过。3532 项收集完成。首轮 CLI 6、契约 114、核心配置 7、跨模块 2、EE 34 通过及 1 失败、EM 19、登记 50、部署 2、Storage 1。修复后另跑崩溃恢复 1、Commander 58、EM 106、Web 与 Common 契约 74、ADS 互操作 7。首次 tests/web_server/webapi 空目录返回 5，改用实际 tests/contracts 节点。单元替身仅作为模块证据。未执行 3532 项全集。
- 生产 Web 镜像执行 vue-tsc 与 Vite。ESLint、Prettier、Vitest 74 文件 245 项、Playwright 默认 390 和 1440 宽度 2 项通过。默认浏览器测试的会话故障证据不计入生产场景。真实容器交互另见 log/A、B2、eeweb.cjs、safe.cjs。
- 重点审查 EE 输入、持久化、覆盖与取消，Commander 摘要边界，EM 客户端，Storage 批写和 Web 调用方。未完成全设计逐条签证。103 项、R1 15 项、新增 4 项与 9 项缺口按原表定位，字面匹配仅供追溯，不能关闭历史问题。原 16 项及 AR45 复核另见 legacy.tsv。未重新签发旧问题关闭资格。
- 未覆盖的重点包括授权 Vendor 实控、AVC、所有迟到与异常边界、EE 在线配置代际与连续账期、全部历史操作中断恢复、全量发布与落库逐字段比对、控制未知结果及末端应发分母、全页面操作和逐角色撤权。正式环境、FIRST 和 SECOND 缺失。八类专项保留原阈值与失败，见 deferred.tsv。System Gate、Release Gate 未签发，也未生成独立审批材料。

### G2 最小复现

log/ads31 使用现有互操作测试的设备配置和真实 DeviceAdsServer，在回环地址建立一个 TCP 客户端，保持连接，调用 stop。31 秒后仍有一个客户端，协程停在 ads/server.py:200 和 Python 3.12 asyncio/base_events.py:405。对端关闭后 stop 返回，任务数归零。现有代码先 wait_closed，再取消任务，而客户端可能无限等待读取六字节头。已独立确认该停机次序缺陷；未采集 G2 被强制退出瞬间的进程栈，不能排除其他协议也阻塞。请在有活跃会话时先终止并回收现存读写，再等待 listener 结束，保持原超时复验。

本轮清理记录见 log/post、images、recycle。最终宿主抽样峰值 5121704 KiB，最低可用 2590708 KiB，Swap 峰值 487364 KiB。未观察到新 OOM。唯一 137 发生在 G2 停机超时，未标记 OOMKilled。
