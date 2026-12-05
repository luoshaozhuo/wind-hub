# wind-hub 设计与现行 RPC 契约差异（2026-12-05）

## 核查基线

- 文档分支：`docs/design-consistency-v2-20261205`
- 目标规范：`docs/design/Common_接口设计_v1_0.md` 第九章。
- 源码现状：`src/contracts/common.proto`、`src/contracts/service_config_control.proto`。
- 本报告只记录文档与现行源码的差异，不认定生产代码已实现目标契约。

## 关键差异

| 项目 | Common v1_0 目标 | 当前 Proto | 处理 |
|---|---|---|---|
| `GetServiceInfo` | CommonService | CommonService | 核对服务端注册 |
| `GetServiceStatus` | CommonService | CommonService | 核对服务端注册 |
| `GetCapabilities` | CommonService | CommonService | 核对服务端注册 |
| `GetMetrics` | CommonService | CommonService | 核对服务端注册 |
| `GetEvents` | CommonService | CommonService | 核对服务端注册 |
| `Diagnose` | CommonService | CommonService | 核对服务端注册 |
| `GetConfig` | CommonService | 当前 `common.proto` 未声明 | 生产代码缺口；不能宣称 PASS |
| `ReloadConfig` | CommonService | 独立 `ServiceConfigControl` | 生产代码迁移缺口；不得混淆服务定义 |
| `GetConfigResponse` | `Any` 载荷及生效版本摘要 | 当前 `common.proto` 未声明 | 生成绑定/调用方同步检查 |

## 文档修订约束

1. 每个需要运行 CommonService 的业务服务在第三章统一写一项“gRPC 接口实现”需求，覆盖公共及专属 RPC，不为每个 RPC 机械拆分 UR。
2. 第九章明确**目标契约**与**现行源码实现**的差异，不得把未来契约写作当前已注册的接口。
3. `GetConfig` 查询最后成功生效的类型化配置，且摘要与 `GetServiceStatus` 一致；`ReloadConfig` 失败不污染旧快照。
4. Configuration Service 本身的引导配置与所维护的业务配置是两种不同对象；CLI 是客户端，Core 是进程内库，不直接注册业务 CommonService。
5. 这轮任务是**文档一致性整改**，不自动更改 Protobuf 与生产代码；未实施项在测试与验收中标注 `NOT_IMPLEMENTED`。
6. 独立 Contracts 设计删除前，核查其各模块字段矩阵的有效条目已在相应模块第九章或正式 Proto 中可检索，并清除历史权威引用。

## 后续复核

验收必须核对：`Common_接口设计`、各业务模块第三章和第九章、CLI 调用、`src/contracts/*.proto`、生成物、调用方、测试及失效引用。设计覆盖 `PASS` 不等同于运行实现 `PASS`。
