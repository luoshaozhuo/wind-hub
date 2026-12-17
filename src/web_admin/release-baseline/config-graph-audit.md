# 配置关系图 · 发布结构对照

来源：用户指定的 2.1.0 SQLite，与发布资格分支 ce407e3 的配置库一致。检查范围：基本配置的 12 个图节点；原生配置按当前 SQLite 读取，兼容视图仅展示能证明来源的数据。不是运行拓扑。

| 页面入口 | 主表 | 相关字段或关系 |
|---|---|---|
| 项目设定（图外） | dev_farm、meta_db_version | Hash 由实际文件计算 |
| 数据类型与 IEC 104 | meta_datatype、meta_protocol_datatype、meta_iec104_type、meta_iec104_cot | 协议为代码绑定的固定枚举，不单设 meta_protocol 编辑/查看项。原始类型四个字段独立，IEC 分 Code/Name/说明 |
| 单位 | meta_unit | unit/symbol/quantity/scale_to_base/offset_to_base；引用物理量，只读字典 |
| 物理量 | meta_quantity | name/base_unit；只读字典，基准单位为随库读取的原始字段 |
| 业务点 | pt_business_point | name/dtype/unit/description；只要求实际用到的数据类型表和单位表 |
| 测点集 | pt_set | id/name/description；兼容旧 Mock 不冒充当前 DB 有独立测点集 |
| 测点 | pt_point | 复合身份 name + set_id；业务点、原始单位、原始协议类型及换算；三种 pt_point_ext_* 在测点内 |
| 点表 | pt_table | 先配置测点才可进入点表；pt_member 在点表内选同协议测点，不单设关系节点 |
| 测点分组 | pt_group | 先定义分组；在测点内维护所属分组，以 pt_point_group 保存关系 |
| 设备型号 | dev_model | 必选点表；原生模式建立/复用当前风场机型分组 |
| 设备分组 | dev_group | farm_id + group；独立可建，不要求先有型号 |
| 设备实例 | inst_device | 型号、风场及该场分组；三种 inst_dev_ext_* 在实例表单。实例协议须与型号点表相同 |
| 图外（无独立入口）：消息代理 | inst_broker | 独立资源；服务引用在系统监控，不从部署拓扑反推 |
| Sink 实例（独立，无依赖线） | inst_sink | 与任务配置的输出目标共用；隐藏编辑权不等于不存在共享记录。 四种 inst_sink_ext_* 在输出目标内；网关输出引用网关任务 ID（字段 gateway_id），不是网关服务 ID |
| 系统监控／任务配置（图外） | serv_*、task_* | 模块服务和任务在各自页面维护，不增加重复的图节点 |

兼容旧 Mock 若无真实字典表：内置字典仅查阅；现有点的 IEC 类型另列为「当前测点已用类型」。分发任务的引用不能当作独立输出目标；未读取的资源和实际空表区分显示。现存数据库不会按发布字典回填。
