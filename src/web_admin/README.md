# wind-hub-admin

Wind Hub 采集系统管理控制台（Vue 3 + Element Plus + Vue Query + Pinia）。

## 开发

```bash
npm install
npm run dev        # 连接真实后端（默认 real 模式）
npm run dev:mock   # 使用 MSW mock 后端，无需启动 Server
```

- `npm run dev`：real 模式。默认经 Vite proxy 把 `/api` 转发到 `127.0.0.1:8080`。
- `npm run dev:mock`：mock 模式（`VITE_API_MODE=mock`，见 `.env.mock`）。MSW 在
  HTTP 边界拦截 `/api/v1/...`，与 real 模式共用同一套 api / composable / store / page。
- `VITE_API_BASE`：自定义真实后端地址（覆盖默认 proxy 目标，例如
  `VITE_API_BASE=http://192.168.1.10:8080 npm run dev`）。

后端不可达时页面业务结构仍然渲染（空数据 / 默认值），Header 显示
`API OFFLINE` 并提供 Retry；错误只是状态，不会卸载业务页面。

## 测试

```bash
npm test             # Vitest 单元/组件测试（含离线渲染与 mock 后端契约）
npm run test:e2e     # Playwright：real 模式、后端不可达容错
npm run test:e2e:mock # Playwright：dev:mock 全量浏览
npm run build        # vue-tsc 类型检查 + 产物构建
npm run lint
npm run format:check
```

## 集成化 UI 工作台

桌面通过顶栏切换设备监控、运营效益、能量管理、数据探索、数字孪生和 Admin；侧栏只展示当前工作区的页面。较窄桌面保留所有图标，只展开当前工作区的名称；手机宽度通过工作区选择器和菜单抽屉访问相同页面。各页面可通过 hash 链接直达。

- 工作区与页面注册在 `src/domain/workspaces.ts`；页头、面板、状态、主题菜单和图表容器复用 `src/components/workbench/`。
- 本版业务基线是 `origin/feat/frozen-design-implementation-20261207` 的 `0ca60ed`：Deployment v1.0，Configuration v2.20，Collector v2.27，Sink v2.29，Storage v2.18，EnergyManager v2.23，以及相应代码与 RPC。
- 部署按共享 Deployment 的计划、校验、应用流程呈现；Configuration 独立管理。配置更新展示目标与生效 `config_hash`，按模块重载，不同步替其他模块重载。
- 数据链路遵循 Collector → NATS → Sink → Kafka → Storage → TDengine。Storage 查询保留设备、点、数据等级、时间和质量的语义；Mock 下载的是可见样本 CSV，不是服务端完整导出任务。
- 能量界面以风场级使能、AGC 目标由用户确认提交、设备级观测和目标/实测对比为第一阶段。曲线为合成预览，不执行模块控制算法，不发送命令。
- 新能力由 `src/api/workbench.ts` 统一封装，暂以 MSW 接通。正式构建不会向预览端点发请求；未接入真实 Web API 的页面明确提示，而不是回退到 Mock。历史页面继续使用既有 HTTP 契约。

### 前端样式规范

当前[前端编码规则](../../ai_shared/rules/frontend.md)。在 `src/styles/theme.css` 统一定义视觉参数，`components.css` 管理通用组件和 Element Plus 映射，`layout.css` 管理页面布局。页面通过变量引用主题。

### 在 Admin 从零创建原生 SQLite

在「基本配置 → 项目设定 → 风场与配置库」导入 DB，或用「新增风场」向当前工作库追加风场。导入后默认使用首个启用风场；未选风场时仅项目设定、系统诊断、用户管理、操作审计可用。Schema 2.1.0 对应仓库发布版 Config Service（参考提交 `314163eb`），Schema 1.0.0 对应此 Web Admin 分支的配套 Config Service；不能只改版本号。空模板来自仓库原生 DDL 和版本对应的发布迁移，保留系统字典与 `configuration` 自身记录，不保留示例风场、业务点、设备、服务实例或任务。Compose 的部署配置独立维护。

在项目设定添加风场；数据字典维护物理量、单位、业务点；测点配置维护点表、测点集、定义、归属与分组；设备相关页维护型号、分组和实例。系统监控的服务配置维护原生服务绑定，任务管理编辑同库五类任务。成功保存到浏览器草稿后回项目设定校验并导出。这个静态 Mock 不下发、不能替代模块专用配置验证，也不会访问生产服务。原有 Mock 草稿不因切换而覆盖。


### 部署与任务管理

服务器和基础设施实例统一在「系统监控 → 应用部署」登记。服务器与实例写入工作库，模块分配和启动选项保存为 Compose 计划。添加或导入不执行部署。单项或全部部署后在应用详情中手动启动。外部服务不参与部署或启停。相同中间件允许多个实例。

「任务管理」按当前风场列出采集、分发、网关、指令和数据生成任务。启用标志与实际运行状态分开。Mock 通过 `/api/v1/admin/runtime/tasks` 模拟查询与启停，服务未就绪时禁止控制。正式服务端仍待接入。

缺少前置配置时，页面说明所缺对象并提供对应入口。可用空白风场验证设备总览、能量控制台、分析工具和任务抽屉，再切回已配置风场核对恢复情况。测试仅操作独立工作库副本。详见[页面设计规范](../../docs/design/Web_App_页面设计规范_v1_0.md)。
