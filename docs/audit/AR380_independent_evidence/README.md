# AR380 复算说明

从仓库根目录使用 Python 3.12，保留相邻 AR350/360 证据目录。无需启动容器。

```bash
set -euo pipefail
E=docs/audit/AR380_independent_evidence
(cd "$E" && sha256sum --quiet -c SHA256SUMS)
sha256sum --quiet -c "$E/manifest"
sha256sum --quiet -c "$E/locked"
python "$E/replay.py" | cmp - "$E/axes.tsv"
python "$E/validate.py" | cmp - "$E/recomputed.txt"
```

- blobs 来自附件，manifest 由冻结 Git 对象生成。locked 覆盖部署、生成器、门禁、E2E 脚本和两份原始匹配器。source 为提交、Tree、父提交，delta.tsv 为基线对父提交。freeze.log 为阶段检查，最终提交和远端校验另在本机。plan.tsv 是开测前快照，保留 §15 的两条重复追溯。matrix.tsv 汇总 63 行，条款行号对应冻结系统验收设计。场次为观测分母，未测子项不计通过。
- origins.tsv 为项目后缀、容器源码摘要一致数、激活后复制的库文件 SHA256、起止 ns。src.sha 为核对清单，build 为镜像标识，config.log 为离线种子和反馈摘要，数据库文件摘要与全局活动配置哈希含义不同。owned.tsv 为项目、容器、名称、网络。volumes 为保留卷。inventory.tsv 对原有容器短 ID 再散列。resources.tsv 用字节，增长速率只按相邻点差分，负增长不推算。long.stats 是 600 秒场约 30 秒一次的 Docker 快照，分母含启动和收尾。
- 13 份包各含按 P/A 行保序提取的源帧、命令、配对、槽、采样、时序、安装、输入、可靠交付与异常。字段沿用 AR360/370 README。replay.py 使用临时目录，先按原 strict.py 复算，再以原 axis360.py 比对计划和结果。longb 仅调用 strict.py，未改 300 槽脚本。axes.tsv 为逐设备轴表。scenes.tsv 末两行是额外 EE 场。late 为从计划至校验完成跨周期次数。wallonly 按墙钟入窗但不属内部槽。可靠交付分母为整次捕获，不限主窗。
- failures.tsv 从左至右为场、相对槽、设备、轴、命令、类别、终态与关窗 µs、协议发回 ns、网关入口、DG 收到与预订、截止、步、安装返回、发出步骤入口、网关 RPC 调用与更新返回、窗内样本 µs、首个窗后样本 µs。RPC 时刻仅作关联。原异常邻居见 exceptions.jsonl。前 13 条为正式场，后 45 条来自 EE 附加场。
- faults.txt 的时长从暂停确认至请求恢复，协议末次成功配对与首个恢复后受理且严格匹配的采样按 ms。wire.tsv 从帧单列 FC16 请求及异常帧，负数代表暂停前。rows.tsv.gz 为设备、等级、采样 µs、JS 序号、Kafka 分区和偏移、源、Kafka、在线、冷读出现数。重复只留末偏移，另附 fkafka/duplicates。physical.txt 数字行依次为四个总量、源相对 Kafka、在线、冷读、在线相对冷读的缺少和多出。未核全部列值。drain 的三个时标是在线导出开始、完成及冷读结束，不能用来证明首次排空。
- longb/windows.tsv 按前后 300 秒列序号、采集数、跨周期数和采样时标减计划时标的 P50/P95/P99/P99.9/max 毫秒。generation.tsv.gz 为容量反例的请求、入口、正常返回、DG 查询状态、步及代次。capacity.tsv.gz 为 Commander 请求、命令、设备、点、终态、毫秒和 I/O 收束标记。ee.json 键 1 至 6 依次为在线、宽窗试算、对照试算、再查、宽窗持久化、再查。未归档授权头和分页会话。
- tests.tsv 是各轮 JUnit 节点，tests、extra、final、focused、focused2、focused3 有交集。check 和 recheck 是最初及修正模块搜索路径后的命令。真实 Web 在候选 git archive 的独立目录执行 npm run build 和 npm run test:e2e:real。其余脚本为现场方法留档，依赖私有目录及隔离配置，勿直接在生产运行。verify 需要私有 W 和 blobs。
