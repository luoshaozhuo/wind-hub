# AR171 至 AR179 审查

审查范围见 checks/changed，直接比较 74834e0b 与 9b6790509。版本链见 versions.txt。对照 AR170 的 verdict.json、非通过项及历史冷备，在临时目录分别展开 A、B、rerun/A、rerun/B 的逐行字典，保留原摘要复核记录 oldcheck。历史数据不进入本次两场的统计分母。

| 范围 | 核查与发现 | 可复核材料 |
|---|---|---|
| AR171、172 | a84b07284 冻结系统、公共接口、部署、配置、指挥、分发、存储、调度、仿真、网关和验收设计。后续未改冻结目录。分别检查采集身份、业务反馈、物理执行和历史责任。 | checks/design.diff、checks/changed |
| AR173 至 AR178 部署及历史任务 | 旧种子 2.3 仍使用三个采集任务。新编译按模型拆分，启用五个历史及实时共用的采集任务，另外两个禁用。配置编译器维护快照，不能把禁用等同于 retired。核对任务表摘要、网关、设备绑定、历史引用与只读输入。 | checks/db、nodes.tsv 的 task_revision、task_compiler、deployment |
| 反馈覆盖 | EventRepository 限制设备、点、配置、不同目标、后续成功、严格下发顺序及截止时间内的独立确认。已判终态受保护。补测 20 至 300 ms、截止时刻、同值、跨版本、未执行、失败、UNKNOWN、三连发。原请求和后继关系见 A/super。 | methods/test_more.py.txt、checks/more-green、A/identity |
| 归档 | control_archive 将非数值终态放入文本。四条覆盖记录均无数值和反馈时间。时序生产者另有离线丢弃，未进入序列的事件无法通过下游去重恢复。 | A/trace.full、A/jumps、A/super、B/trace.full |
| 可靠恢复 | recovery_window 校验集群、Topic 和位置读回。AR160 原始消费者代次存在差异，AR170 代次一致也缺少唯一的目标命中和正式结算。未修改代次匹配。 | cold、methods/cold.py.txt |
| 转速和频率 | 三协议角速度取自发电机变量。Sink 边界按 30/π 转换。内部调频绑定 grid_frequency_2，独立配置启用 PFR 或 INR，外部目标的成功不能证明内部触发。 | A/speeds、methods/speed.py.txt、methods/freq.txt |
| 强杀 | 三协议各在写前、原生写在途、确认后 SIGKILL，期望物理写次数分别为 0、1、1。重启重交同请求仍为同一身份，次数不增加，保持 UNKNOWN 和设备围栏。此结果仅覆盖真实软件对端和已执行的切点。 | checks/direct、final/direct.xml、tests/commander/execution/test_protocol_process.py |
| AR179 | Web 部署规划、拓扑、模拟运行和测试已切换单 Collector。独立功能测试覆盖文件仍隐式创建无 image 的旧服务，导致 Compose 解析失败。删除旧覆盖段并加入回归。前端 Playwright 各一条，不能代表全部现场运维操作。 | overlay.red、overlay.green、checks/ui-* |
