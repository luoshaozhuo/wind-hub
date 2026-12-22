# AR45 第六阶段独立功能复测

2026-12-23，分支 feat/system-implementation-20261218。功能资格未通过。两套容器都复现 EE 消费失败。A 缺 DCEMS 授权，B 已实测三机有功下发与反馈。两场景均无全链就绪起点，600 秒合格窗口为零。未将离线模型、分段运行、跨轮重试或性能暂缓计为通过。

## 基线与方法

远端顺序为 6d281eb9490effe6f337420d4cc49646d54ac0be → 30df8b5243c073ec041080d6d7e90741a2d81bea → 12b0bdb123ab7784104bb4d20e912cae6b554b03。最后一步仅委托。原始联验绑定 12b0bdb，夹具修复及后测代码树绑定 a3e73bc476e3a6378ed9321eeb51b5636cbcf429，Tree 0994cd057bcc666919479b39396ec83916fbb544。修复只改 tests/support/functional_worlds.py 与 tests/cross_module/test_functional_worlds.py。审计提交以本报告的 git log -1 回读。生产树和设计与 AR44 相同，复用已有镜像并检查实际容器 ID，未重建。核对 v1_1 第16章、AR31 和相关模块实现，未对全部设计、代码逐行重新审定。

证据在 AR45_independent_evidence。raw.zip 内 commands 说明调用，log/run、各批日志和各 run/stats 记录执行情况。index.tsv 区分脱敏前后摘要。历史原件见 AR44，22 项外层摘要和三包共 678 个成员核验通过。carry.tsv 绑定原表，不改历史。Python 3.12.16。六个改动 Python 文件 Ruff 检查及格式通过，场景测试 4 项、登记 50 项通过，全树收集 3525。修复后再跑场景 4 项通过。Sink 6、EE 7、Web 24 项回归通过，Web 有一条警告。专项登记命令退出 1，九项保留。未全量运行或完成全树类型检查。

## 实际链路

- A 的 a1、a2 为原始供给，aw 为修复后独立应用批。G1 在 192.168.50.10 监听 15021～15023，G2 在 192.168.40.10 监听 15321～15325、2404、48898。三个风机模型和两路采集运行，CLI 身份写模式被拒，授权模式切换 APPLIED。可靠流两消费者有 ACK 推进，也出现重投和确认超时。Kafka 协议及业务主题独立。最后成功节点为历史样本查询和 TDengine 实读（amatch、atd），评价分支在 EE 处理业务输入时失败（aee）。控制分支缺 Vendor 许可和受控实例清单，未启 DCEMS、未测试其下发。A 未启动 EM。G1 修复后仅验证配置及监听，未证实控制。
- B 不启动 G1 或 DCEMS，三风机共用物理场景与 GRID_SIM01。b1 证明运行意图与启用配置分离。未启 Commander 任务时接纳失败，后续恢复受阻。b2 在新项目显式启动任务后受理，但 G2 调 DG 报 AioRpcError，产生 WRITE_UNKNOWN。审计流缺失同时触发 NoStreamResponseError。未解除原项目安全栅栏，停机后用新隔离项目重测。
- 夹具原出站身份错误。G2 配置原引用 Gateway 接收 DG 的身份，DG 更新要求 GENERATOR_GATEWAY（src/data_generator/application/settings.py:274，src/industrial_gateway/infrastructure/adapters/outbound/grpc/generator_client.py:47）。G1 对 Commander 同类问题。仅修正临时配置生成器的出站引用，保持角色独立并新增装配断言。b3 另按配置预建 COMMAND_AUDIT，未绕过安全检查。两项同时改动，不能单凭前后结果归因全部异常。
- b3 通过 SetTaskState 启动三个任务，分别核验模式和远控 APPLIED。查询身份控制拒绝，过期目标拒绝。EM 接收 1500 kW，重复提交同回执。bcalc 是前轮分配证据，每台 500 kW。b3audit2 独立记录两轮三机各 500003.028289795 W 和 500006.3432464599 W，6 个命令均 CONFIRMED_SUCCESS。Watch 中间帧含 UNKNOWN/PENDING，保留过程。Redis 和 Kafka 回读三机设定值约 500006.34 W，IEC104 使用 demand_feedback。b3zip 中 IEC104 实际值从 641580.0625 W 变化至 478001 W、513266.5625 W。证明实际响应，未证明稳定精度、全窗或 AVC。最后成功节点为指令结算、独立遥测和历史导出。EE 输入失败早于完整场景计时。
- 各批由独立内部网络、项目、卷、令牌与消费域隔离。Configuration 启动按 deploy/configuration.yaml 同步自身五个字段，种子摘要与在线摘要不同。log/localhash、imagehash、livehash 和 change 定位 A 仅 serv_configuration_view 变化，见 src/configuration_service/main.py:109–120。B 见 bchange、b3change。b3 实际版本 72065d9f68dc14d6f0ec151b148a15d53b222379de3b5643f160c09ce2e248a2。未把种子摘要当在线版本。

## 数据与应用
通用状态探针对多身份容器按环境变量顺序选凭据，b2 的两次 EE 探针被拒。保留 rc 1，任务裁决使用指定 EE 查询身份的 GetTaskState 和实际结果库。容器主流程返回 0 只表示脚本执行结束。

两路采集配置均为 100 ms。可靠流有实际时标间隔波动，实时 Redis 是串行快照，未证明全程每设备 10 Hz。七设备采集组中只有三台风机参与有功控制。b3trace 按 Kafka 分区检查设备键和等级，历史为 protocol，评价为 business。b3js 系列反映两个消费者及 ACK 进度，不能证明最终排空。b3match 三机首条样本点数为 12、88、12。bmatch 里 Modbus 八处差异为整数的字符串与数值表示，未改原断言。b3td2 逐条读回 925 行。join 以设备和微秒时标匹配功率，历史 56 个、业务 52 个抽样全部定位，55 和 51 个分别为 good 且数值相等。同一 Modbus 时刻 23:34:20.848479Z 两主题均为 not_collected、TD 为 NULL，未计好值。抽样未证明所有列质量或零丢失。导出 39911 字节，ZIP CRC、长度、SHA256 匹配。b3coverage 各设备控制归档只取首 10 条。

aw、bw 分离运行生产 Web 镜像、自签 TLS 和 Chromium。真实登录、页面访问、任务查询、最后管理员限制、只读身份、跨场拒绝、暂停恢复、等待期间注销及迟到 401 有记录。CLI GetTask 与 Web API 状态均 RUNNING、revision 0。页面抽屉计数为零，不能声称所有界面操作成功。未完成全链配置更新、全角色审计、所有业务回放和强制断线恢复。

## 交生产方处理

1. **EE 输入时标不兼容，阻断 A/B**。启动真实业务主题与 tracking-sim，执行 raw.zip 中 ee 和 diagnose。后者在相同容器用独立消费域和空临时 Ledger 调生产 Consumer，不写原组。真实微秒样本可通过 decode_business，但 ingestion.py:149、200 → application/use_cases/ingest.py:29 → domain/services/tracking.py:194–196 对微秒除 1000 有余数即抛错。infrastructure/service.py:171–185 记 INPUT_FAILED，三目标重复追加同一缺失依赖。bdiag、b3diag 直接复现，重启后 b3ee3 再次 FAULTED。预期保留原事件时间、顺序和证据，按冻结窗口判据计算并持久化。建议统一在线和回放时间精度、测试同毫秒不同样本及跨分区回滚，不在夹具截断时标。
2. **EM 控制证据缺口**。b3 三机正常频率下，b3em 从序号 8416 起报告缺口，停机 backlog 3328。src/core/infrastructure/control_archive.py:104–110、117–155、160–170 对队列满、提交重试耗尽及停机未排空报告缺口。期待全量可追溯，退出 0 不能抵消丢失。需拆分队列等待、Storage 确认延迟、状态及重试计数，核查可持久化恢复。尚不能唯一归因 Storage 或宿主机。
3. **EM 拒绝后恢复风险**。新卷 Commander 未启动任务时，经 EM 请求，admission.py:47 拒绝。src/energy_manager/infrastructure/adapters/outbound/commander_client.py:467–480 先持久登记未决再 RPC，重启后 service.py:331–341 查询旧请求 NOT_FOUND，Commander 自身 READY 而 EM 降级。见 bcmd、btasks、bevents2、bcstatus、bclosed2。建议区分确定拒绝与未知副作用，提供安全核销，不能盲目重发。未证明自动恢复。
4. CLI-TC-06 仍缺有界批量，复现见 special。Storage 本轮均在 30 秒界限内退出 0，未复现历史超时。NATS 收到 TERM 并记录 Server Exiting 但退出 1，Kafka、TDengine 退出 143。未验证无未确认写入。关闭控制后尚有积压，整体停机不通过。

## 资源及资格

场景严格串行，未运行 taosdump 或容量专项。每容器 768 MiB、1 CPU、512 PID。监测内存、Swap、PSI、容器状态和采样用量，低于 1050000 KiB 可用内存、1000000 KiB 空闲 Swap 或 full avg10 超 2 时触发停止。七个批次最低可用 3058084 KiB，以总量减可用估计峰值约 4.44 GiB。peaks.txt 为采样下界，无完整逐进程 RSS，额外模块夹具监测不完整。没有新 OOM，无法排除长期泄漏。post 与 final 保留回收结果。原始秘密、数据库、完整容器卷不入库。独立授权目录及 FIRST/SECOND 不可用，未生成 CHECK。文件摘要不替代独立签发。

```text
SOURCE_SHA_VERIFIED = YES
FROZEN_DESIGN_UNCHANGED = YES
STATIC_CHECK = PASS (targeted)
AR45_FIXTURE_ACCEPTANCE = PARTIAL
MODULE_FUNCTIONAL_ACCEPTANCE = PARTIAL
DCEMS_EE_SCENARIO = BLOCKED (EE FAIL)
DCEMS_EE_600S = NOT_EXECUTED
EM_EE_SCENARIO = FAIL
EM_EE_600S = NOT_EXECUTED
MODBUS_FUNCTIONAL = PARTIAL
ADS_FUNCTIONAL = PARTIAL
IEC104_FUNCTIONAL = PARTIAL
COLLECTOR_REALTIME = PARTIAL
COLLECTOR_RELIABLE = PARTIAL
SINK_DELIVERY = PARTIAL
REDIS_RECONCILIATION = PARTIAL
KAFKA_RECONCILIATION = PARTIAL
STORAGE_PERSISTENCE = PARTIAL
TDENGINE_READBACK = PASS (sampled)
EE_EVALUATION = FAIL
EE_RESULT_PERSISTENCE = BLOCKED
CONTROL_CLOSED_LOOP = PARTIAL (B AGC only)
CONTROL_SAFETY = PARTIAL
CLI_FUNCTIONAL_ACCEPTANCE = FAIL
WEB_FUNCTIONAL_ACCEPTANCE = PARTIAL
DATA_CONSISTENCY = PARTIAL
AUTHORIZATION_ISOLATION = PARTIAL
BASIC_STABILITY = NOT_EXECUTED
FAULT_RECOVERY = FAIL
GRACEFUL_SHUTDOWN = FAIL
HOST_MEMORY_PEAK = 4.44 GiB (sampled estimate)
CONTAINER_MEMORY_PEAKS = peaks.txt
OOM_EVENTS = 0 observed
MEMORY_LEAK_CHECK = INCONCLUSIVE
AR44_ISSUES_REVIEW = issues.tsv + carry.tsv
REMAINING_PRODUCTION_DEFECTS = EE time precision, control evidence gaps, EM recovery, CLI-TC-06
REMAINING_FIXTURE_DEFECTS = deployment must provision audit stream and start Commander tasks explicitly
ENVIRONMENT_BLOCKERS = DCEMS license, INT/D12, authority and signatures
DEFERRED_PERFORMANCE_ITEMS = 8
OPEN_COVERAGE_ITEMS = 9 registered plus matrix gaps
FUNCTIONAL_READY = NO
SYSTEM_GATE = BLOCKED
RELEASE_GATE = BLOCKED
PRODUCTION_READY = NO
READY_FOR_PHASE_7 = NO
```
