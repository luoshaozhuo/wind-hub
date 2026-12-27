# AR240 证据导航

- versions.txt、changes.txt、environment.txt 和 supply.tsv 对应提交、差异、工具与镜像。initial 只含修复前证据及额外接纳假设的原始失败。logs 中 web、webserver、m-web_admin、m-web_server、mapping、sink、strong 归 AR239，negative2 与 fix2 记录修复前后，其他正式结果以 runs.tsv 的 source 为准。
- nodes.tsv 的 result 是最差状态，latest 为时间顺序末次，formal 和 release 是各自门禁的独立结果。timings.tsv 每行一个实际节点，elapsed_s 为会话耗时，不能把并行会话直接相加。modules.tsv 的问号表示本次未执行该部分。额外强杀和 batch.py 属于诊断，不计入仓库收集。
- A 与 B 的 slots 每行依次含批次、设备、槽和样本信息。commands、feedback、execution 按首列命令身份连接，执行步以代次和步号回连 steps。protocol 保留隔离工业帧，registers 对照原始写，values 只列采集旁路实际解码的点。质量位和已解码值的分母见 points.log。windows.py 输出帧邻近时差，不能作为请求身份的单独证明。
- inside 为组合场，cold 为原卷冷读。responsibility 按批次、流序号、设备、微秒时标、槽、源确认、主题、级别、分区、偏移、目标键排序字段，MISSING 是明确未匹配。offline 包含叠加故障和强杀，kafka-only 为双暂停，offstart 为离线启动。isolated.py 末两列分别表示 Kafka 同键记录数和匹配的持久化元数据数。
- 受限包在本机，解压至隔离目录。主包 final 是本轮工作根，附加包包含两个独立实验，按目录名读取。不要重放现场或历史写入。复核附加测试使用 python -m pytest -q --asyncio-mode=auto -p tests.commander.conftest 跟本目录 batch.py 的绝对路径。复核 DLQ 先导出 WIND_HUB_SINK_SEMANTICS_DIR 指向独立空目录。正式发布未使用这个补测环境。
