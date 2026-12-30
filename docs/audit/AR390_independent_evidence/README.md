# AR390 证据与复算

从仓库根运行 `bash docs/audit/AR390_independent_evidence/check`。使用 Python 3.12 标准库、GNU coreutils、gzip 和 diff，留足临时空间和数 GiB 内存。全量运行约数分钟。脚本校验清单、设计、部署与判据，重建帧和回读输入，重新匹配 FC16，调用原版 strict.py 与原计划脚本或仅扩展时长的 axisextra.py，比较解压后逐行摘要与 matrix.tsv。actual.py 另按同轴已配对实际下一写计算，只作交叉检验。故障场未配对的 10 个异常写仍单列，不能用补查替代原结果。check 不启动任何服务。

## 场次与格式

- capacity、fault 为同代账本两场。cold、healthy、blocked、reentry 和 stepb 沿用原名。longb 的 prefix 仅取槽 0 至 2999。stationa 以实际主窗受理为分母。BEGIN、END 和 PREFIX 为 Unix 纳秒左闭右开。clock 为墙钟、单调钟、墙钟。runtime.tsv 按场列实际配置摘要、最大并发、RPC 超时秒、录制开关、步长秒。checked 列出源文件清单的 SHA-256 和完成逐文件比对的容器短 ID。
- commands.tsv.gz 依次为阶段、请求 ID、命令 ID、设备、点、设定、受理与终态时刻、状态、结果、DG 执行状态、步、代次。fc16.tsv.gz 依次为纳秒、双端地址代号、源端口、目的端口、TCP 序号和负载。stationa/g1.gz 去掉地址列。grab.gz 投影原 P 与 A，只保留独立读回点名、质量和值，原始批号与设备、采样、发布时间不变。
- internal.tsv.gz 保留 EM 代、槽、due 墙钟、窗内序号、计划与受理数、原决策和归属命令 ID。longb 的 bounds.gz 记录槽、due、领取、返回、跳槽、错误标志和区间内新建请求。resolved 为单列的区间补证。首轮结果 initial.json 及 longb 前缀日志保留。原决策缺口与宽窗多义配对分别由 resolve.py、bounded.py 与 narrowlong.py 处理。failed.log 保留过期拒绝明细。matrix.tsv 的 EXPIRED 列指命令终态，FAILED 下的 EXPIRED 是错误码。
- timeline.gz 为命令、DG 收到、返回、DG 截止、步、安装函数返回。outputs.gz 为命令、快照完成、开始交付、原生调用起止、G2 变量更新时间、提交返回观测、版本、值、首次编码 ready。缺失用 0 或 None。batches.gz 为步、安装返回、快照、前批结束、本批起止。batches.tsv 依次列场、交付数、跳步、等待、重叠、APPLIED 中间步、无后继批、等待 P99 与最大纳秒。native.gz 首行网关顺序，其余为纳秒差和从 1 开始的带符号网关号，正为进入、负为返回。native.tsv 列全局、风机、单 ID 峰值和未结束。
- exceptions.jsonl.gz 含异常前后命令、严格微秒窗口和邻近样本。context.gz 依首列区分 chain、versions、match、inputs、cm390、帧与 GC。长场用 `cat longb/context.gz.part* | gzip -dc`。chain 保留命令、网关键、真实写及应答、提交、收到、返回、DG 截止、步、安装、交付、发出、G2 返回及反馈。versions 含命令、步、安装、outputs 各列、判定与许可事件。未发槽无命令可关联，见 inputs、internal 和 failures.tsv。late_detail.gz 额外保留跨截止项的进入至返回界及邻近链路。deadlines.tsv 依次统计发帧达到 Commander 截止、所在步达到 Commander 截止、所在步达到 DG 截止。含覆盖项，执行另分。
- resource 中 @ 为采样时标和资源，长场 dg 行为时标、statm、句柄、SQLite 字节、文件数。各容器行为 ID、statm、累计限流次数和微秒。minute.tsv 取接近采样点的最近热表触发，归档行数来自提交观测。summary.txt 先列重入相对 due 的发送、P 起止、Q 起止、返回、领取毫秒，再列主进程 RSS 初末峰值 KiB 与限流增量。age.json 的 ms 数组依次为数量、中位数、P95、P99、最大。observations.tsv 列场、窗内风机采样批数、NIL、错误探针数。stationa/redis.gz 以 01 至 10 号机各四键排列，键序见 observe_redis.py。
- 其他取证、夹具与打包脚本依赖已封存的私有工作目录和测试环境。digests 中 chain、versions 和 inputs 对应私有全量表，公开复算使用上述投影和异常摘录。公开材料可复算反馈、计划、协议配对和部分资源统计，无法从头重建私有消息库、所有安装关联和授权环境。敏感配置、机器码、许可、完整载荷及数据库未提交。
