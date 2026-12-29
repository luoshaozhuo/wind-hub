# AR350 证据索引

时间为 UTC ISO、Unix ns/us 或带时区的本地时间。按 SHA256SUMS 校验。公开包不含厂商资产、原始凭据、私库或数据库。私有运行目录为 ~/.local/share/wind-hub/AR350.work，受限快照包摘要见 private.sha256。

- source.json、chain、diff.tsv、test.patch、design_hashes_* 和 images.tsv 分别记录候选、初始父链、变更、唯一仓库测试修复、冻结摘要和实际容器镜像。configs.tsv 记录各场配置库摘要。build.txt 是首建镜像，后续正式夹具按相同 SHA 重建，不能将首建 ID 当作全场唯一 ID。
- attempts.tsv 为运行组、节点、状态、耗时秒。nodes.tsv 为去重节点、首末状态、尝试次数、失败及阻塞次数。旧文件名归并到移动后名称。selection.tsv 仅对最终收集集裁决。tc.tsv 是 95 个 TC 的节点映射，不可按行数当通过数。commands.tsv 为包装器捕获的组、起止、退出码、转义命令。runs.tsv 保留日志摘要。独立调用的嵌套命令不都带独立时间。非仓库 TTL 探针及人工脚本不计入仓库测试数。
- matrix.tsv 按场列计划槽、计划命令、受理、终态、模型、线帧、严格反馈及事件。A 无 EM 计划，用 0 占位。clock2cpu 独立诊断，排除正式分母。运行 python sum350.py 和 python byaxis.py 可在副本重建 matrix.tsv 和 axis.tsv。axis 依次为场名、内部槽、相对槽、计划 ns、缺失或额外、机号、轴、同设备存在空键或缺少的角色。OTHER 表示未由角色缺失解释，NO_TRACE 表示快照证据不足。missing.tsv 是最初诊断，未扣十号机计划停用，以 axis 为准。change 是管理操作起止 ns。
- cold1 等目录下 commands.tsv 为阶段、请求、命令、设备、点、值、受理与终态时刻、状态、确认、模型、步、代次。paired.tsv 末两列为请求和应答 ns。strict.tsv.gz 包含终态和下一同点写入界限 us。em 下三个压缩包解压后分别在包目录运行 python3 strict.py cold1 等。首场原始 MGET 未保存。expiry.tsv 为读起点 ns、设备、点、上次采样、绝对到期 ms、逾期 ms、下个样本。cpu.tsv 为主窗内限流计数增量、限流累计秒增量、指标截面数、接收/发送/覆盖/失败计数增量、截面最大 P99 毫秒。限流为多线程累计值。
- normal 为离线正常停机，kill 为二次中断强杀，recover 为在线正常停机。time 单位 ns。closed.tsv.gz 依次是来源序号、等级、ACK 次数、Kafka 数、元数据数、物理数、早期截面及位置。ackproof.tsv.gz 含消费者、流、确认下界和位置。中间 join 不能替代关闭后 TD 副本结果。
- verified.tsv 为对象、阶跃微秒、前驱、前后值、本地覆盖、在线结论、实测数量、最大间隔微秒、空值数、独立复算。statistics.tsv 为计算值、独立值及一致性。compare.tsv 为设备、微秒、事件 ID、四统计一致性及有服务查询时两次试算和持久结果的比较。ee/AR340 和 ee/AR340-stats 只复算原数据。ABSENT 属历史在线，不作本轮在线结果。
- collector 下是实际计划槽统计，h5a 和 h10a 保留逐槽。raw/phases.txt 为首槽相位微秒、旧裁剪保留数、新归槽保留数。phases.py 输入为私有联合目录。其余依赖原始库、抓包和服务日志的脚本只供本地复核。
