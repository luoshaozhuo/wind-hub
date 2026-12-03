# R1 §8 十一项问题逐项复测（R2，2026-12-03，基线 06e78ab22）

| # | R1 问题 | R2 状态 | 实证 |
|---|---|---|---|
| 1 | P1 testing.md 与设计双权威冲突 | **FIXED** | 17a26b0bc 重写 ai_shared/rules/testing.md：声明 v1_39 第 9 章为唯一规范源、采纳模块目录清单与二维 marker、旧 marker 迁移前保留。残留小项：§3 仍用旧词"Integration"、web/ 未复述"仅在第一方 Web 存在后启用"条件 |
| 2 | P1 残留无依据容量目标与"阈值冻结后才可判 PASS" | **FIXED（1 处残留）** | 69beafffb/db96f49cc/1977240a8 三提交逐 diff 核实：Sink:587"探索工况…由实测裁决"、Storage:410"能力测量工况之一…联合测量确定"、DG:341"不强制预设阈值"；"阈值冻结才 PASS"改为 MEASURED/TARGET 二分。**残留**：industrial_gateway:344"性能与可靠性须先冻结负载、时长、时限、资源阈值"未改（与总体 9.7 及本文 :363 自相矛盾，实证见 sed）；Sink:587 句尾"。。"笔误 |
| 3 | P1 UC 九要素与范围/目标标注 | **FIXED（结构）/ PARTIAL（内容）** | 三组独立审查：全部 100+ UC 表扩为 9/10 列，执行事件/拒绝分支/环境前置/范围与目标四列补齐，marker 全标注且取值合法。内容残留：性能六要素"测量时长/采样窗口/统计方法"在 COL-UC-011、SNK-UC-006、STO-UC-007/011、DG-UC-010 缺；可靠性"故障持续时间"在全部可靠性 UC 系统性缺失；"可观察行为+验收谓词"合并单列 |
| 4 | P1 职责 UC 缺口 | **大部分 FIXED** | R1 点名约 30 项：Contracts 五块（CTR-UC-006..010）、Core 五块（CORE-UC-006..010）、Collector 五块（COL-UC-007..010）、DG 电网/PPC/状态分离/性能（DG-UC-007/008/010）、Sink Reload/SIGTERM/策略（SNK-UC-007/008/009）、Storage 多 Farm/Reload/fence/查询（STO-UC-008..011）、Commander 三块（CMD-UC-007/008/009）、Gateway 五块（GW-UC-007..012）、部署 DCEMS 边界/构建上下文（DEP-UC-006/007）、Configuration 负向契约（CFG-UC-007）均实证关闭。**未关**：CFG-UC-004 管理读/导出鉴权、Configuration G1/G2 角色建模（仅 GW:405 披露）、CLI 降级正向能力、CLI 业务 RPC 命令族、GW 测量控制隔离负向断言直名、ClaimTargets 无 UC |
| 5 | P1 TC/nodeid 追溯与 8 个未映射文件 | **FIXED（设计侧）+ 本轮实证映射** | v0_58 §9.3 新增 8 文件 TC（E2E-TC-001-09..13、002-11、003-03、005-03..06）并点名函数；本轮 nodeid 实证：13_e2e_xmod_tc_nodeid_map.md（E2E 23/23 IMPLEMENTED）+ 15_module_tc_nodeid_map.md（模块域，含 MISSING 标注） |
| 6 | P1 9 个收集错误 | **FIXED** | 裁定：9/9 为测试过时（SharedConfigPaths/RuntimeSettings/load_storage_config 与 configs/ YAML 树按统一配置设计在 6b04ce24c/c8419d17d 退役；生产现行契约完整，无生产缺陷）。测试侧修复：storage 六文件改现行 StorageConfig.model_validate 工厂（tests/storage_service/config_factory.py，参数逐值继承退役 YAML）、watchdog 改 WatchdogUseCase 时序契约、collector 夹具改 core.domain 直构、history_reader 内嵌退役 demo.csv 逐值内容。收集 2059/0 错误；80 passed+6 xfail（NaN/Inf 生产加固候选）+test_kafka_real 真实栈 1 passed。**剩余**：test_backend_multitable_real/test_missing_wide_table_real 收集正常但有更深 SemanticBinding 契约迁移债（register_semantic_pins→pb 绑定流），超小修范围 |
| 7 | P2 Mermaid init 16 处缺失 | **FIXED** | 机械核查：13 文档全部 mermaid 块首行 %%{init}%% 合规，零缺失 |
| 8 | P2 图/表编号、YAML 围栏、目录 | **FIXED（1 处残留）** | 表 1-2 重号（总体/部署）已分 1-2/1-3；DG 图 14-1..14-6 与式 (14-x) 连续；Storage 表 14-x；部署 YAML 围栏 40 对全配平、目录补第 12 章；CLI/Core/Contracts 目录补 UC 章。**残留**：Sink_Service_软件设计_v1_90.md 第 14 章图序 14-1/2/3/4/6，缺 14-5（实证 grep 无 图 14-5） |
| 9 | P2 交叉引用 | **PARTIAL** | 总体 9.1 已改"业务用例章节（具体章号以各文档目录为准）"。**未修**：industrial_gateway:441"见本文件工业协议相关章节"仍悬空（该章不存在）；Configuration:617"见本章的 View 小节"指代含糊 |
| 10 | P2 G1/G2 措辞与角色建模 | **PARTIAL** | 已修：GW:405 身份/配置角色分离表述、GW:411 补限定、部署图 4-2 补全 DCEMS→G1→Commander→G2→DG 五环节、Collector:369 指名"G2 工业源 Task"。**未修**：Configuration serv_gateway/task_gateway（:1081/:1301）无角色字段/约束，schema 权威文档零建模（仅 GW:405 一处披露） |
| 11 | P2 表题/标点/清单闭合 | **PARTIAL** | 各模块正式 UC/TC 表均已补表题；Configuration:401 标点已修（实证无"，。"）。**残留**：非正式表普遍无表题（CMD:331/:442、CFG:315/:337/:473/15 章多数表、GW:334 等）；Contracts:873 清单五项（跨 Farm/等级质量/Sink ACK/Storage 持久化/恢复不 Reload）与 UC 表跨文档归属未落注（经核由 CFG-UC-002/008、XMOD-UC-003 承接，非真空） |

另记录（R2 新发现，非 R1 复发）：
- CFG-UC-008 标 `cross_module` 却用 CFG- 前缀，与 9.4"跨模块用 XMOD-UC/TC"字面张力（全库唯一一例，待裁定）；
- CFG-UC-005 标 `reliability` 与 9.3 configuration_service 二级域封闭清单（无 reliability）张力；
- UC 表 nodeid 列占位措辞"待真实收集核实"与 9.12 字面 `MISSING` 要求不一致（三组文档共有）；
- CMD/GW/CFG 无性能 UC，但 9.3 为 commander/industrial_gateway 声明 performance 二级域（未来性能测试将无设计映射）；
- tests/storage_service 除 4 个已修文件外，约 17 个既有收集文件存在 WideSchema.build(point_table_version=…) API 漂移（运行期 TypeError），属 main 基线既有陈旧测试债，21 文件/约 30 调用点（grep 实证），列入移交。
