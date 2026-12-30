# AR400 证据与复算

[独立报告](../AR400_independent.md)给出裁决、场次边界和限制。仓库只保留脱敏投影。请在本次审计提交的干净目录中使用项目 Python 3.12，保留相邻的 AR390_independent_evidence、docs/design 和 src。使用 Bash、GNU coreutils、diff 和可容纳数 GiB 临时文件的 TMPDIR，不使用 Python 优化模式。

```bash
source ai_shared/agent_config/activate-env.sh
bash docs/audit/AR400_independent_evidence/verify
```

verify 首先检查 SHA256SUMS、设计 manifest 和 src.sha，随后重算停机事件差集、进程统计、发布分钟表、网关在途、异常交叉诊断、A 场 Redis 和 G1 关联。check.py 在临时目录逐场展开 FC16、命令和独立读回，调用 AR390 的 wirebig.py、strict.py、axisextra.py、axis360.py，核对解压后逐行摘要、B 场计划结果、实际下一写和矩阵。退出 0 表示证据一致，验收结论仍为 FAIL。单场定位可在本目录运行 python3 check.py longb 或 python3 check.py cold1 stationa。仅 verify 是完整离线入口，其他投影和故障脚本供审阅，部分依赖本机部署、原始流或私有目录，不能在证据目录批量执行。

## 文件与统计口径

- version、remote、diff、build、freeze、registered、long.plan 分别保留版本链、远端、差异、构建、冻结核对、运行前登记和固定窗口。registered 指向实际部署时的私有脚本，公开脚本经过提取和格式整理。runtime.tsv 依次为场次、配置摘要、代次、采集毫秒、有效毫秒、巡检秒、控制秒、输出并发、超时秒、缓冲批数、记录开关和模型秒。
- baseline.log、iso1 至 iso3、recovery1 至 recovery3、races.log 为阻塞复现及回环。collect 目录为采集注入和取样，worker400.log 为监督路径补证。fault 的 inject、rejected、exceptions_fc16、recovery、retry.out 分开记录权限、请求、异常帧、恢复和同身份复交。
- cold、healthy、blocked 各三场，另有 fault、longb 和 stationa。BEGIN、END、PREFIX 为 Unix 纳秒，文本时标保留原偏移。commands.tsv.gz 依次为阶段、请求、命令、设备、点、值、受理、终态时刻、状态、结果、DG 状态、步、代次。fc16.tsv.gz 和 grab.gz 为协议和独立回读。internal.tsv.gz 为 B 槽证据。matrix.tsv 的 wire 只统计成功配对，异常 03 另列。FAILED_EXPIRED 和 DEVICE_REJECTED 是 FAILED 子集，EXPIRED 保留原状态列。no_sample 沿用未严格命中的汇总列名，细分见 classes.txt。prefix 和 A 各轴不能再次累加。
- timeline、context、exceptions、classes、late、late_detail 以各场命令和时间关联。native.tsv 为全局峰值、风机峰值、单身份峰值、截取末尾未配对。batches.tsv 为相邻交付比较数、步缺口、等待、重叠、安装步未独立交付、无后续及等待 P99 和最大纳秒。stationa 下 g1_links 按命令和请求连接原帧及转发，nil.jsonl 保留缺值邻域。初步宽窗关联与最终帧区间结果分存，以最终命令投影为复算输入。
- longb 下 audit400 是累计探针，audit-stream.log 是独立接收和流状态，proc.jsonl 和 resource 为进程、磁盘、容器和中间件采样。publish.tsv 的生成、追加、查询、请求、ACK、标记、失败、重试及清理计数为间隔增量，js_unique 为累计，oldest_ms 为年龄。usage.txt 各容器列为采样数、限流周期增量、限流微秒增量和最高采样 RSS KiB。分钟及进程快照不作为精确事务边界。
- longb/db_ids.gz 与 stream_ids.gz 按记录顺序每条 18 字节，前 16 字节为事件 ID 的 SHA256 前缀，随后为类别和发布标记各一字节。类别 0 至 2 对应 ACCEPTED、EXECUTING、COMPLETED，其他为 255。流侧不使用标记。event400.py 无参数重算唯一性、类别、标记和差集。原件全载荷核验见 longbjournal.log，公开身份投影无法还原载荷。sql.log、stopping、stop.log、exit.log、replay-first.log 和 third.log 分别保留查询计划及失败身份、退出时刻、任务停止、进程日志及副本重放。
- 本地受限原件包括运行配置、原始数据库、完整流、抓包和厂商运行材料。公开复算从投影开始，不重启服务，不替代真实运行、原件投影过程及完整崩溃恢复验证。校验清单覆盖本目录除清单自身和 Python 缓存以外的交付文件。报告及清单自身由 Git 树和回读时的逐文件比对覆盖。
