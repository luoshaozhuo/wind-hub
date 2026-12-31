# AR480 证据还原

使用 Linux、Bash、Python 3.12、GNU coreutils、tar、zstd、gzip 和 diffutils。在本目录运行 `bash verify.sh` 或传入独立空输出目录。先检查 SHA256SUMS，按 evidence 文件名前缀及数值顺序串联分片，解压并核对每个 .files 清单。raw 保存去敏输入及原计算结果，result 保存独立重算输出。四组 EM 先从原始输入重建计划和关联表并逐字节对比，再计算分窗、严格反馈、采集、Redis、EE、分区、D12 和容器身份。核验 JUnit、网关和核账汇总、原始补丁摘要及两棵结果目录。退出 0 只表示可复现归档值。

- baseline 保存首次领取、父链、子树、环境和历史复算。matrix 保存判据及常用表。results.sha256 相对 raw/results，patches.sha256 相对解压补丁目录。
- raw/ar480b 为八窗共载，ar480hz5sig 为首轮红例，ar480hz5 为重新起场，ar480hz10 为十赫兹，ar480a 为隔离厂商实测。b3、b4 及其余目录以 window 时间和 windows.tsv 为准。各场名下保留去敏帧、源批、资源、时标、日志和可导出物理账。raw/levels 为 D12，raw/gates 包含门禁、专项、命令输出和退出码。缺项见报告，空文件保留空输出。
- raw/results 下的 strict.tsv、cycles.tsv、decisions.tsv、slots.tsv、pollwire.tsv、pttl.tsv、partitions.tsv 和 ee.tsv 可逐项定位。各场子目录含对应统计、异常与计时。分位顺序为 P50、P95、P99、最大值，具体量纲见表头和 reproduce。墙钟记录按原始精度保存，同进程单调时钟仅用于计算段内耗时。
- probes 仅作采证命令和观测代码留档，依赖本机隔离环境，勿直接在生产执行。日志中的工作区、用户目录和敏感行已替换或移除。无原厂介质、密钥或授权。补丁仅供审查，复算无需应用。回读时校验的提交号和树在本次提交生成后才能取得，见交付回执。
