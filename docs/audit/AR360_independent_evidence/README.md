# AR360 证据复算

在证据目录执行 `bash replay.sh`，使用 Python 3.12 标准库、tar、gzip 和 Bash。临时目录解包并按未改动的 AR350 strict.py 重算全部独立反馈，再按固定计划复算 axis360.py、summary.py 和 aggregate.py。其他采集及源数据关联脚本需本机受限资料。检查原始 SHA 时使用各场 source.sha256。runs.tsv 为节点、北京时间起止、返回码，首次启动前的 Compose 校验失败另列 preflight.txt。checks.sh 依赖本机 run 记录器，具体命令和结果见 checks.log、tests.tsv。

每个包同名目录内，时间未注明时为 UTC epoch ns，槽号从零开始。未观测的时标填 0，不能作实际零延时。

- ANCHOR 为模式投入返回后锚点，BEGIN、END 为左闭右开窗。clock 为 realtime、monotonic、realtime 三次读数。change 为管理调用前后时标。images 依次为容器、镜像、NanoCPUs、宿主映射。
- internal.tsv.gz 为代次、内部槽、计划时刻、相对槽、应发数、实发数、决策 JSON、命令列表。决策内含单调时钟领取、截止、P/Q 选源、跳槽及异常。timing.gz 和 allocation.tsv 保留过程及分配。plan.tsv.gz 为相对槽、窗格起点、内部槽、设备、轴、分类、命令、回读。deviations.tsv 为相对槽、内部槽、设备、轴、偏差、命令、计划时间、领取时间、是否在切换调用中、决策、异常输入。以此为准，missing.tsv、redisgap.tsv 仅辅助诊断。
- inputs.tsv.gz 按槽列相对槽、内部槽、MGET 发出和返回、控制 now、设备、点、质量、值、采样、源批完成标记、发布字段、Sink 回调进入及结束、批写适配器进入及返回、样本身份。expiry.tsv 为缺口读时、设备、点、前样本、推算截止毫秒、超过毫秒、后样本。age.json、path.json 统计数组为数量、P50、P95、P99、最大毫秒。latency.tsv 末列为负差数量。
- commands.tsv 为墙钟阶段、请求、命令、设备、点、设值、受理、终态时刻、终态、协议、执行、步、代次。fc16、paired、pages、match 分别为线帧、配对、Gateway 分页、DG 关联。chain.tsv.gz 为命令、下行请求、协议请求及响应、Gateway 提交入口、DG 接收及预订返回、截止、步号、安装返回、同一步输出入口、反向发送、网关处理返回、匹配状态及样本。next.tsv.gz 为命令、生效步、首个不早于生效步的输出步、输出入口、发送、网关处理返回。只表示时间关联。
- grab.gz 保留现场风机 P/A 行供重算。strict.tsv.gz 为墙钟阶段、命令、设备、轴、值、开窗和关窗微秒、判定、样本序号、采样微秒、值。exceptions.jsonl 包含主窗每笔失败的相邻命令与前中后样本，样本依次为采样微秒、序号、值、质量、批完成标记。g 表示 GOOD。按内部槽归属而非墙钟阶段统计。
- resources.tsv 为场次、Sink 限流次数增量、累计限流秒增量、指标快照数、风机 Redis 接收/交付/丢弃/失败计数增量、观测到的最大滚动 P99 毫秒。快照在窗内首末采样间取差，累计限流时间可跨线程累加。summary.txt 每场依次为槽、计划、缺位、额外、受理、配对、成功、执行、匹配、未匹配、NIL、未匹配中未同步输出数。
