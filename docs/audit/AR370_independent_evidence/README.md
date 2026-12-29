# AR370 证据说明

进入本目录执行下列命令。公开复算只依赖 Python 3.12 标准库和 sha256sum，按槽生成固定分母，逐笔关联受理、终态、协议请求应答、安装截止与 APPLIED，保留所有偏差。

```bash
sha256sum --quiet -c SHA256SUMS
python public.py | cmp - controls.txt
python summary.py | cmp - resources.tsv
```

## 文件及口径

- source 逐行给出提交、Tree、父提交。environment 末行是隔离十机配置种子的摘要。src.sha 对照各场 9 个第一方容器内的源文件。运行场次和散列检查见 provenance.tsv。checks.sh 给出产品及定向测试的核对命令，counterexample 为修复前反例。resp.py 检查真实 asyncio.StreamReader 解析，Redis 服务端测试另在 pytest 中执行。
- cold1 至 cold6、healthy1 至 healthy6 分别打包。1–3 为首轮，4–6 为次轮。ANCHOR、BEGIN、END 是投入返回、主窗起止 epoch ns，左闭右开。clock 为墙钟、单调、墙钟夹读。images 记录镜像 ID、NanoCPUs 和端口。source.sha256 为主机受限文件的摘要。
- internal.tsv.gz 按代次、内部槽、计划时刻、相对槽、计划数、受理数、决策 JSON、命令列表排列。plan.tsv.gz 按相对槽、起点、内部槽、设备、轴、分类、命令、独立反馈排列。commands.tsv 为阶段、请求、命令、设备、点、值、受理、终态时间、终态、协议结果、执行、步、代次。配对依 AR360 wire.py 使用 FC16 事务、端口、寄存器、数值与受理至终态窗口，paired.tsv 末两列为请求及响应时刻。chain.tsv.gz 依 AR360 links.py，前十列为命令、下行请求、协议请求与应答、网关入口、DG 收到与预订、截止、步、安装返回。installation 的 no_output_link 仅指反向发送关联不足，独立反馈不在本次门槛内。
- inputs.tsv.gz 依 AR360 age.py，列为相对槽、内部槽、MGET 起止、控制 now、设备、点、质量、值、采样、源帧时间字段、发布时间、回调起止、适配器起止、样本。适配器仅联结批首尾身份，0 表示无时标。use.tsv 为内部槽、轴、反馈前后、计算结束、分配前后和通道返回。public.py 以分配结束 T17 对同槽全体键再计算年龄，给出控制计算期间的保守上界，不能推断每个键都实际进入了每条公式。expiry.tsv 为本场缺失台账，空文件表示无 NIL。所有阈值按未舍入的时间差比较。
- controls.txt 的每一组为键次、P50、P90、P95、P99、P99.9、最大毫秒、达到 100/200/300/400/500 ms 的数量。分位数取升序第 ceil(q×N) 项。request、return、now、P、Q 分别为请求、返回、控制判定时标和双轴分配完成。跨界项逐键打印 BOUNDARY。age.json 沿用旧五元统计，只有数量、P50、P95、P99、最大值。
- collector.tsv.gz 为设备、计划、读起止、跳槽数、校验完成、采样、批号、载荷发布标记、实际发送、PubAck 回调、Sink 回调入口。collector.json 按设备统计准时和间隔。late 依采集计划单调时钟与 100 ms 周期比较。采集和发布的统计时间分别按计划和样本取窗。cpu 为 cpu.max 和每约 50 ms 一行的 epoch ns、usage_usec、user_usec、system_usec、nr_periods、nr_throttled、throttled_usec。相邻限流计数跳升界定发生区间，累计限流时间可跨线程累计。
- path370.json 的 ms 与 collector.json 同为数量及六个分位数（最后为最大值）。decode 从回调收到至解码返回。route_yield 含投影及末尾让出。callback_adapter 按每个批次内不同源帧计，从回调结束至适配器入口。lock 是写入权请求至取得，select 为取得至选样后进入写函数，selected_adapter 包括后续调度和配额，quota_* 单列配额等待。pre_socket 含编码和检查，socket_return 包含网络、服务器、应答、协程调度与结果结算。GC 按各 Python 进程代次合计墙钟暂停，loop 为实时消费循环 20 ms 定时器超调。不同段可能重叠，不能简单相加。drop_delta 取回调结束时引擎累计 dropped_total 增量，其中包含未确认覆盖，也可能含到期等。它不是可靠丢失计数。批次以返回时刻入窗，非采样口径。
- redis.window 由 Redis INFO commandstats 在两端夹读，resources.tsv 的 eval_us 和 mget_us 为差分平均微秒，截面存在命令启动偏差。metrics.gz 约每两秒记录一次运行指标。backlog_peak 是快照中各交付 backlog_messages 同时合计的最大值。finaljs 为场末流和消费者状态。reliable.tsv.gz 为流序号、等级、消费者、Kafka 条数、ACK 次数、按分区位置和摘要定位的确认日志时间、发送 ACK 日志时间、消费者确认下界。可靠核验含主窗外启动及收尾全部捕获帧，并要求确认不晚于 ACK。未执行 TD 物理表恢复专项。

## 历史证据和复现

recalc.log 为 AR360 replay.sh 全包复算。recalculated 为三场原始 diagnostic、grab、sink.clock 重建输入和过期记录的输出，verified 表示与公开包解压数据逐字节相同。nil360.tsv.gz 由 ledger.py 生成，依次为场、槽、设备、点、请求、返回、前值、前采样、原截止毫秒、超出毫秒、后可见采样、领取、决策、缺轴和后续源帧列表。每帧给出采样、载荷发布标记、批号、回调起止、适配器起止。0 仅代表缺证。历史源帧覆盖截至下一次 MGET 可见样本。

history.txt 每行依次为组、源场及 JSON。hista 使用 afcbdcd9，histb 使用 f097387f。frames 为全段发送数，counts 及 cpu 取 60 秒主窗，lag 为实际 MGET 发出相对重放计划的偏差。request 和 returned 为有效键年龄，ge 按返回统计。两组都将对应 Git 归档的完整 sink_service 目录只读覆盖在候选同依赖镜像，保留 NATS、JetStream、Redis、Kafka、配置、Storage 与 TDengine。每组依次回放三段，组内复用服务。原消息由历史 NATS 挂载只读复制后在独立网络导出，逐序号、主题和二进制 SHA256 与 grab 核对。整数秒平移帧头采样和发布，重建帧校验及消息 ID，保留原始点列、质量、逐点附加时标和顺序。按载荷发布标记调度，无法恢复每次历史网络实际发送时刻。MGET 以原请求时序及键列表发出，未模拟控制计算。该对照不作为联合场次。

公开材料不含受限输入库。analyze.py、collect.py、reliable.py 需放入本地工作根并使用原始数据及 pub 子目录。probe.py 和 formal.py 是历史及正式函数边界探针，gc_observe.py 用于 EM 和 Commander，cpu.py 在宿主读取 cgroup。replay.py 需隔离网络与受限输入。ledger.py 在仓库根执行并读取 AR360 本机受限目录。其余沿用 AR360 同名取证方法。取证脚本格式已整理，原始执行副本与全部日志留存本机。

provenance.tsv 各列为场次、锚点、起止、配置种子 SHA256、源文件摘要清单 SHA256、已比对第一方容器数、运行服务容器数。overlap.py 从本机原始时标计算每场各段达到自身 P99 的区间数、与限流计数递增区间重叠数、与实时进程 GC 重叠数及两者均重叠数。50 ms 轮询粒度只能证明时间邻近。

复核三场历史归因请从仓库根执行 `python docs/audit/AR370_independent_evidence/ledger.py` 的副本，输出在该副本旁。不要直接改动已封存的压缩文件。
