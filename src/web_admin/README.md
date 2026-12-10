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

桌面通过居中的顶栏 Dock 切换 Admin、任务管理、能量管理、数据分析、仿真与建模；侧栏只展示当前工作区的页面。较窄桌面保留所有图标，只展开当前工作区的名称；手机宽度通过工作区选择器和菜单抽屉访问相同页面。各页面可通过 hash 链接直达。

- 工作区与页面注册在 `src/domain/workspaces.ts`；页头、面板、状态、主题菜单和图表容器复用 `src/components/workbench/`。
- 本版业务基线是 `origin/feat/frozen-design-implementation-20261207` 的 `0ca60ed`：Deployment v1.0，Configuration v2.20，Collector v2.27，Sink v2.29，Storage v2.18，EnergyManager v2.23，以及相应代码与 RPC。
- 部署按共享 Deployment 的计划、校验、应用流程呈现；Configuration 独立管理。配置更新展示目标与生效 `config_hash`，按模块重载，不同步替其他模块重载。
- 数据链路遵循 Collector → NATS → Sink → Kafka → Storage → TDengine。Storage 查询保留设备、点、数据等级、时间和质量的语义；Mock 下载的是可见样本 CSV，不是服务端完整导出任务。
- 能量界面以风场级使能、AGC 目标由用户确认提交、设备级观测和目标/实测对比为第一阶段。曲线为合成预览，不执行模块控制算法，不发送命令。
- 新能力由 `src/api/workbench.ts` 统一封装，暂以 MSW 接通。正式构建不会向预览端点发请求；未接入真实 Web API 的页面明确提示，而不是回退到 Mock。历史页面继续使用既有 HTTP 契约。

### 前端样式规范

原有[前端编码规则](https://github.com/luoshaozhuo/wind-hub/blob/a3bf09c09f9e4e1f7e820aae190110e1e6a333bc/ai_shared/rules/frontend.md)见 Git 历史。当前实现从 `src/styles/typography.css`、`src/styles/tokens/` 和 `src/styles/element/` 复用语义类、主题变量和 Element Plus 组件，不再为单页定义字号或组件变体。
