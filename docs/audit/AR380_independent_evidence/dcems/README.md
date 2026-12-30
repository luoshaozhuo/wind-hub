# 场景 A 补测证据

从仓库根运行 `bash docs/audit/AR380_independent_evidence/dcems/check`。Python 3.12 标准库复核摘要、G2 帧与事件和 DG 状态、时间分布、EE、功率阶跃、覆盖组和异常。另在临时目录还原 P/A 采样投影，运行冻结的 strict.py 并逐行比较解压内容。check 不接触运行服务。

- stationa 为 600 秒主窗和同项目扩展记录。BEGIN、END 是 Unix 纳秒左闭右开。commands.tsv 依次为阶段、请求 ID、命令 ID、设备、轴、值、受理、终态、状态、结果、安装状态、生效步、代次。paired.tsv 末两列为协议请求和回复纳秒。match.tsv 第三列为 G2 事件关联键。strict.tsv.gz 记录逐条窗口、状态和命中样本，时间为微秒。分页和原始帧投影见 pages.gz、gateway-g2.gz、actual.gz。initial 保留最初断言失败和排除 NOT_SENT 后的宽窗诊断，最终值见 stationa。
- samples.gz 依次记录源序号、设备、采样、读完时间和质量向量。readbacks.gz 保留原点索引和对应值。rows.tsv.gz 每行是设备、等级、微秒、源序号、分区、偏移、源及 Kafka 及冷热 TD 的次数。reliable.tsv.gz 是逐源逐等级确认。redis.gz 按 1 至 10 号机依次记录实际有功、有功设定、有功反馈、无功反馈，每键保留采样时间、批、质量、值或空。gaps.txt 对应三个时钟摘录。stats 每组 @ 后是纳秒、剩余字节、可用 inode、可用内存与空闲 Swap KiB、换入换出页累计。summary.txt 分布依次为数量、P50、P95、P99、P99.9、最大。
- failures.tsv 为命令、设备、开关窗微秒、窗宽、原因、开窗前后及关窗后首样本的时标、序号、值和质量。overflow.tsv 保留覆盖组全部成员。steps.tsv 为源相对秒、目标 kW、首次同目标 WSS 相对秒、各机首条后继命令最晚相对秒、这些命令合计 kW、段末 300 ms 内各机最后实测合计 kW 及命令 ID。只表示观测顺序。
- fault 为首套项目。ctrl 仅取 main，warmup 是同栈先前历史，不参与该场。ctrl/writes.tsv 按 TCP 序号保留每次写，g1.tsv 只按事务和端点去重，不能用来计重发。net.tsv 是握手摘录，network.json 聚合 IPv4 TCP 头部，未出现的端口计数为零。restart 为服务重启。厂商 HTTP 内容、凭据、配置库及完整抓包均留本地。raw.sha 供本机复查，采集脚本依赖私有工作目录，勿对外部环境运行。
