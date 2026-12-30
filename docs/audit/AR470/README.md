# AR470 证据使用说明

从包含本目录的审计提交还原完整目录。使用 Linux、Bash、Python 3.12 标准库、GNU coreutils、diffutils、gzip、tar 和 zstd。预留 10 GiB 空间。指定一个全新的输出目录，执行以下命令。

```bash
cd docs/audit/AR470
bash verify.sh "$(mktemp -d)"
```

首行打印输出目录。检查 SHA256SUMS 后依次拼接 evidence 下每组按编号排序的分片，在 raw 下展开并校验每个原始文件。原始 plan 和 joined 同时保留为 .original，以抓包、受理和观察结果重新生成并 cmp。重算 result，和 results 逐文件比较。再重算 matrix 下的窗口、按实际采集调用绑定的反馈、容器清单及 JUnit 汇总，并核实解压补丁。成功退出只代表证据复算相符。无需运行容器或访问网络，禁止将探针直接用于现场。

- baseline 记录领取、链、变动文件、运行环境和 AR469 复核。subtrees 每行依次为提交、树、src、tests、docs/design。AR469.first 为初次缺解压输入记录。复核以 AR469.diff 为准。
- raw/ar470b 和 raw/ar470fix 为分开的八窗，b3、b4 分别代表 A1、B1。raw/ar470hz5、raw/ar470hz10 各有一个 b3 长度 600 秒。raw/ar470a/field 是厂商场。window 为同机 Unix 纳秒半开区间。以绝对时刻读取超出计分窗的前滚和观察尾段。*.frames 为观察端时间、地址、端口、TCP 序号和十六进制应用负载，非完整网卡镜像。joined.tsv 未发送和未受理采用不同的尾字段，解析见 reproduce/axes.py。
- 每场 out 保存实际镜像、挂载、运行配额和源码摘要。metrics 是进程、控制组及记录状态采样。按设备轴和窗口的计数、尾部分位与差值在 results 各场 axes、latency、metrics。cycles 记录同周期最慢 P 和 Q 余量。反馈独占和 DG 替代分别判定。poll 和 slots 分列采集准时率，tracking 单独计算读取区间包含的源样本。fresh 的分位依次为 P50、P95、P99、最大，单位毫秒。nil.tsv、em.nil 没有异常时只有表头或为空。表格包括空格和制表符两种分隔，以表头及对应脚本为准。
- 原始批次核账见 nats.rows、windhub-history.rows、control_trace.rows、td.rows、trace.rows、recordscan.rows。保留协议、业务、身份和内容的比较摘要以及重复次数，不能从摘要逆推出全部业务值。trace.rows.1、.2 和错误日志为导出中间状态。lagseries、lagstop、prestop、restartlag、drain 和 lastlag 为分区快照。end.log 及 stop-events 为两次退出。raw/levels 与 raw/gates/d12 保存 D12 查询、源数据及模型对照。
- raw/gates/gate、diag、release、restore、newdiag 是原版门禁、诊断、原版重跑。fix 和 g1 前缀对应两个隔离副本。extra/logs 保存专项。out 下有调度记录、构建、红绿例、命令与状态。门禁结论以入口输出和退出码为准。JUNIT.tsv 逐份枚举，不累计重复文件，INVALID 表示空文件或损坏片段，blocked_marker 仅统计消息文字。脱敏重写后文件摘要以本包为准，日志引用的执行时摘要未改写。
- probes 记录实际脚本与命令上下文，D 表示工作目录，T 为原目标。依次可查看 setup、identity、runB、runfix、runA、freqpair、gates、diagnose.py、recoveryrun、more、g1trial。部分脚本依赖临时环境、私有授权及已清理的资源。日志内路径已替换，敏感行移除。未附配置库、许可证、私钥、口令或镜像。patches 中 candidate.diff 只供审查，禁止套用。每个独立候选均以原目标为基线，lab.patch 仅供对照外部实验脚本。
