# Web 前端编码规则

当前版本：**v1.14**。网络诊断恢复独立页签，端口表显示本轮全部结果。历史未标版本的原规范作为 v1.0 基线。
适用于 wind-hub-admin。默认基础组件库为 Element Plus，图表库为 ECharts。

## 1. 开始修改前

1. 先读取现有 Theme、Semantic Token、共享组件、布局和相似页面。
2. 优先复用现有 Element Plus Theme System、公开 Token、Props、Variants 和 Size Variants。
3. 不为当前页面建立平行设计体系；全局问题在 Theme/共享层修复。
4. 已定型页面的视觉和行为不因无关任务改变。

## 2. 设计系统边界

推荐层次：

```text
Element Plus Design System
→ Project Theme Configuration
→ Application Semantic Tokens
→ Shared Business Components
→ Layout / Interaction / Responsive
→ Page
```

规则：

1. 单一 Element Plus 项目不预建 Theme Adapter/Mapping；只有多组件库、白标或明确迁移需求时才引入。
2. Button/Input/Select/Dialog/Drawer/Table/Switch 等标准组件优先直接使用 Element Plus。
3. `primary/success/warning/danger`、`small/default/large`、标准 Radius、Typography、State、组件内部 Spacing 不在项目层复制。
4. Application Semantic Token 只补组件库不知道的业务语义，例如 running/fault/fresh/stale。
5. 页面不得硬编码品牌色、状态色、任意字号、控件高度、圆角和零散 spacing；优先使用 Theme/Token/统一语义类。
6. 不依赖 Element Plus 私有变量、内部 DOM 或深层选择器。

## 3. Typography、Spacing 与布局

1. Page / Section / Panel / Body / Label / Caption / Metric 使用统一 Typography 语义。
2. 默认控件使用 Element Plus `default`；高密度 Toolbar/行操作可用 `small`；`large` 慎用。
3. 同一 Toolbar / Form Group 控件 Size 保持一致。
4. Layout spacing 使用项目统一尺度和语义，不用局部 margin/height 修补全局尺度问题。
5. 使用统一 Page Container、Section Gap、Grid Gap 和 Pagination 位置。
6. 普通 Section 不强制套 Card；避免 Card 套 Card；普通后台 Card 优先 Border，Shadow 主要用于真正浮层。

## 4. 组件语义

选择组件先判断：业务意图、信息范围、是否保留上下文、复杂度、数据规模、风险和持续时间。

| 语义 | 推荐组件 |
|---|---|
| 跨一级功能导航 | Menu / Router |
| 同一对象平级视图 | Tabs |
| 当前任务模式 | Segmented |
| 参数选择 | Radio / Select / Checkbox |
| 立即生效二元状态 | Switch |
| 普通动作 | Button / Dropdown Action |
| 高风险确认 | Popconfirm / MessageBox |
| 短流程/少量字段 | Dialog |
| 保留页面上下文的复杂详情或编辑 | Drawer |
| 长期复杂工作区 | Page |
| 辅助定义 | Tooltip / Popover |

禁止：

1. Button 模拟 Tabs/Segmented。
2. Segmented 执行 Save/Delete/Run。
3. 需要 Save 后才生效的表单字段使用 Switch 表示即时状态。
4. 关键状态只藏在 Tooltip。
5. 复杂 `Drawer → Drawer`、`Dialog → Dialog`、`Dialog → Drawer` 嵌套。

同一操作上下文原则上只有一个 Primary Action；行内高频操作原则上不超过 2 个，其余进入 More。

## 5. Table / Form / Chart

### Table

1. 多对象横向比较优先 Table；大量设备、任务、点表和日志不改成 Card Grid。
2. 默认启发式：
   - `≤20` 且简单：可不分页；
   - `20~100`：默认分页；
   - `>100`：分页、虚拟化或服务端查询；
   - 持续增长数据：服务端分页；
   - Drawer 内 Table：默认分页。
3. Search / Filter / Sort 作用于完整数据集，不只当前页；改变筛选后回第 1 页。
4. Summary / Chart 默认基于完整 filtered dataset，而不是当前页。
5. 窄屏优先保留主标识、状态和关键业务列，再隐藏次要列或横向滚动。

### Form

1. Save 在无 Dirty Changes 时 disabled。
2. 提交前统一校验；提交期间 loading + disabled，阻止重复提交。
3. 长表单按业务 Section 分组，不因字段多就机械使用 Steps。
4. Page/Drawer/Dialog 的 Action 放在对应 Footer。
5. Save / Discard / Apply / Reset / Cancel 语义保持一致。

### Chart

1. 统一使用 ECharts。
2. 时间趋势 Line、类别比较 Bar、分布 Histogram、相关性 Scatter；精确值仍用 Table。
3. 多序列显隐优先使用 ECharts Legend。
4. 图表明确数据窗口和聚合范围，不使用 3D Chart 或装饰性 Gauge 替代普通百分比。

## 6. 异步与工业控制状态

通用状态按需要显式表达：

```text
Idle / Disabled / Dirty / Validating / Confirming / Submitting
Loading / Progress / Success / Partial Success / Error / Cancelled / Stale
```

1. Loading 范围与操作范围一致；局部请求不锁死整页。
2. Button Loading 保持尺寸稳定，Auto Refresh 不造成布局跳动。
3. 不知道真实比例时只显示 Processing，不伪造百分比。
4. 批量操作必须能表达 Total / Succeeded / Failed / Skipped 和失败对象原因。
5. Device Start/Stop、PLC Write、Task Start/Stop、Config Apply、Delete、Sink Write Test 等采用 Server-confirmed UI：

```text
Click
→ Pending/Starting/Applying
→ Backend confirms
→ Success / Error
```

不得点击后立即乐观显示最终生产状态。

## 7. Refresh / Streaming

1. Manual Refresh：普通管理数据。
2. Auto Refresh：Health/Quality/Status；显示 interval 和 Last Updated。
3. Streaming：Logs、实时值、高频趋势；必须考虑 Pause、Reconnect、最大缓存和滚动行为。
4. 用户编辑 Form 时，实时刷新不得覆盖未保存 Draft。
5. 高风险动作依赖的数据已 Stale 时，先 Refresh/Revalidate。

## 8. Responsive / Scroll / Accessibility

统一断点：

```text
Mobile  < 768
Tablet  768~1199
Desktop >= 1200
```

响应式是组件变体而非只改单列：

- Drawer → Mobile full-width；
- Dialog → Tablet/Mobile near-fullscreen；
- Toolbar → wrap / More；
- Master-Detail → Mobile List → Detail；
- 多列 Form → Mobile single-column；
- Table → column priority + horizontal scroll。

一个视觉区域原则上只有一个主要纵向滚动容器；避免 Page + Card + Table + Drawer 多层纵向滚动。

最低可访问性：

1. 关键状态不只靠颜色。
2. Icon-only Button 提供 Tooltip 或 `aria-label`。
3. 主要交互可见 Focus。
4. Form Error 与字段关联。
5. Mobile 不依赖 hover 才能获取关键说明。

## 9. 修改完成检查

确认：

- 未建立平行 Theme/Token/Size/Radius/Typography；
- 未重复实现 Element Plus 已有组件；
- 组件语义与业务意图一致；
- Loading/Disabled/Error/Empty/Stale 和重复提交已处理；
- Table 分页/查询策略明确；
- Desktop/Tablet/Mobile 行为明确；
- 高风险工业操作采用 Server-confirmed UI；
- 没有不必要的局部硬编码和深层 DOM 覆写。

## 10. 运维界面的一致性（v1.1）

1. **布局**：沿用统一侧栏、顶栏、内容容器和抽屉。状态概览保持固定顺序：标题与页级操作、视图切换、视图内容。并列对象统一标题、状态、次要信息和间距；概要可扫读，详情、日志和对象操作放在同一个抽屉。桌面侧栏不随正文滚动，窄屏仅让拓扑在自身容器横滚。
2. **按钮**：刷新、查看、取消使用中性默认按钮。一个对象同一时刻只保留一个蓝色主操作（如启动或部署）；停止、删除在正常页面使用危险描边，且与主操作有清楚区隔，确认弹窗再强调风险。禁用按钮用中性外观，有业务限制时说明原因。运行中只允许停止；已停止允许启动或由能力声明支持的删除；未部署只允许部署。提交期间禁止重复或冲突操作。
3. **用色**：蓝色表示导航选中和执行意图，不表示健康。成功、不可达、未知在状态标签、图例、连线文字中复用同一语义映射，必须有文字；正文、次要信息与状态字不能靠低对比色制造层级。普通文本（包括小字号状态字）目标对比度至少 4.5:1。
4. **状态可信度**：同一实例在总览、详情、通信和配置动作中采用同一份状态。不可达不等于已停止；过期、未检测、待确认不能冒充实时结果。显示最后成功采样，保留可读的旧数据并标明其性质；恢复后重新读取实际状态与健康项，不自动重放命令。
5. **确认与恢复**：确认框显示宿主机和实例，并明确会启动、停止或删除什么。提交超时先显示结果待确认，复核状态后才解锁；不得自动重试变更请求。接口未声明支持的高风险能力不能展示成可用动作。Mock 只演示操作，不能暗示生产接口已接通。

验收至少检查桌面与手机/半屏下的同一任务：扫描状态、打开详情、辨认主操作、读取不可操作原因、关闭或恢复。记录 UI 规范变动必须先升版本、再修改实现。未授权的页面不得随同重构。

## 11. 实时总览与通信图例（v1.2）

1. 系统总览的 Mock 读取每 1 秒自动刷新。总览页头不显示刷新频率或全局更新时间，也不在总览页头、模块详情里放常驻刷新按钮。变更提交期间允许短暂暂停后台读轮询，操作前的状态复核仍保留；错误自动重试读请求，不重发变更操作。不得把 Mock 的节奏当成生产采集频率承诺。
2. Mock 验收必须看到有意义的数据变化：可达主机的资源读数和正在运行的子系统指标在界面中变化，而不是只更新时间戳。变化可复现且有范围，不能随机更改部署、启停或可达状态。不可达主机与其子系统保留上次实际采样；未部署对象不伪造样本。已停止或待复检的模块不得显示为实时运行数据。
3. 通信图例在桌面按「线型」和「链路状态」两组紧凑横排；窄屏只在组间或条目之间按需换行，不竖排单项。线型示例和图中一致，颜色不代替文字。实时数字使用等宽数字，轮询不重建卡片、抽屉或滚动位置。

## 12. 通信状态用语与计数（v1.3）

1. 主机的管理通信标为「通信正常／通信异常／未检测」。受宿主机通信故障影响的应用标为「通信异常」，不推断进程已停止；可以独立确认的进程状态仍用「运行中／已停止／未部署／未知」。链路和端点表已有通信语境时，可简写为「正常／异常／未检测」。
2. 正常用共享绿色语义，异常用共享红色语义，未检测用中性灰；均显示文字。端点抽屉逐个标记状态，图例使用相同色义。不可把蓝色选中态或普通文字当作通信状态。
3. 聚合端点显示 `Nnormal/Ntotal`（例如 `2/3`），不附加状态词；在标题提示或无障碍名称中解释为「正常数 / 总数」。分子只统计当前确认正常的端点，未检测和异常均计入总数，不计入分子。

## 13. 模块抽屉日志（v1.4）

1. 打开模块抽屉即读最近 10 条，随后只针对当前模块每秒读取一次。关闭抽屉或切换对象后，停止原对象的轮询。滚动位置和现有内容不能因后台刷新重新初始化。
2. 新日志按时间倒序显示并以稳定事件标识去重。首次加载可显示骨架；后台更新和读取失败时保留已有日志，不回闪或清空列表。主机通信异常时停止追加，显示上次可用日志。
3. Mock 的运行中模块有可辨识的新日志，不能只更新时间戳。停止、未部署或主机失联时，不生成运行日志；操作日志保留真实状态变化。不改生产日志接口的速率或检索契约。

## 14. 页面滚动边界（v1.5）

1. 应用外壳占满视口，不以浏览器文档作为工作台的纵向滚动容器。顶栏和侧栏不参与正文滚动，内容视图是正文的唯一主纵向滚动区域。
2. 内容视图默认隐藏滚动条的视觉轨道，但保留滚轮、触屏、键盘滚动和可见焦点。内容长短切换及打开抽屉时，顶栏宽度不得变化。拓扑等宽内容保留组件内的横向滚动。
3. 抽屉和超长侧栏可独立滚动；不得通过隐藏滚动条而禁用访问超出视口的内容。桌面、半屏和手机都要验证。

## 15. 总览定版与诊断视觉继承（v1.6）

1. 系统总览以 Web Admin 专用分支的 `04f19dcd43a0a18dcb57ba31bbd2d3c5a4e67879` 为验收基线，既有部署、通信、抽屉、日志与滚动交互保持不变。本轮诊断修改不触碰总览实现，也不改公共主题或外壳。
2. 诊断沿用总览的内容区、紧凑页标题（`app-section-title`）、正文和次要文字的语义类、标准 Element Plus Tabs 与无阴影卡片。页标题位于页签之上；各视图内部用区块、小标题和间距区分层级，不再重复大号页标题。卡片标题用 `app-panel-title`，结果数量和补充说明使用 `app-caption`。
3. 正常执行使用既有蓝色主操作样式，重置保持中性，写入使用危险描边并保留既有确认。桌面可并排放置参数与结果，半屏及手机顺序堆叠；操作、表格与筛选不能撑宽顶栏或页面。
4. 此阶段只统一视觉：不新增、删减或重排已有诊断入口及能力，不改变诊断请求、历史数据、写入确认及 Mock 行为。

## 16. 风场配置与三级诊断（v1.8）

1. 在「系统配置 → 系统设置」集中选择当前风场。可用列表非空时，未选择或原选择失效均默认第一项；无风场时提示去配置。系统信息和系统诊断直接使用同一有效风场，不显示风场选择框或「取消选择」。
2. 不伪造多风场能力。现有设置只提供单实例风场身份，当前实现按实际可用列表显示；Mock 预置一个示例供直接预览。作用域变化时重建诊断视图，清空前一风场结果和写入草稿，停止轮询。
3. Admin 侧栏为「系统信息／系统诊断／系统配置」。诊断内容区只设「主机探测／端口探测／协议测试／运行日志」四个平级页签，不增加第四级。保留已验收总览的部署、通信、抽屉和共同视觉规格。
4. 主机与端口结果区分未解析与未检测，端口开放并不等于协议健康。协议和点表来自设备配置；按测点展示 Raw、协议解码与 Business，单点写入仅在能力允许且确认后执行，并分开显示编码与回读。日志按宿主机和模块实例定位。仅通过既有 Mock 边界演示，不直接探测真实网络、写现场设备或连接 Docker。

## 17. 网段主机探测与单机端口探测（v1.14）

1. 「主机探测」和「端口探测」是系统诊断内两个独立的平级页签，不使用嵌套页签、开关或额外按钮切换。目标字段用支持筛选和自定义输入的 Element Plus 下拉框，不另设输入模式按钮。
2. 主机探测按一个已配置或手输的 IPv4 网段（CIDR）执行，列出网段内所有确认有响应的主机，显示 IP 和已解析主机名。手输地址按掩码归入实际网段，不把未发现解释成全部离线。
3. 端口探测按一台当前风场的设备实例或手填单个 IP 执行，不选择端口类型；列出本轮探测集合的全部端口、各自状态和用途说明，不隐藏关闭端口。无响应或缺少观测时，不把未检测写成关闭；在没有指定真实扫描范围时，Mock 以既有常用应用、工业协议及已配置的自定义端口为探测集合。
4. 两项各有执行与结果，修改一项不清空另一项。作用域变更时清除旧请求和结果。Mock 只从站点隔离的模拟清单返回观测，不连接实际网络。

## 18. 协议结果表列语义（v1.11）

结果表最后一列固定为「协议数据类型」，显示点表定义提供的类型，不混入状态或错误。读取失败原因跟随对应测点展示；没有观测值的 Raw、解码和 Business 单元维持空值显示。

## 19. 部署卡片的时间字段（v1.12）

1. 主机卡片的通信摘要依次显示 IP、通信状态和对应时间。通信正常显示「更新时间」，取自最后一次成功采样。通信异常显示「重试时间」及「最后一次更新时间」，前者取最近一次重试，后者保留上次成功值。
2. 页面全局轮询成功不代表每台主机通信成功，重试也不得刷新异常主机的最后成功时间。未检测或没有重试记录时不编造时间。Mock 的重试时间只来自模拟状态读取，不视作生产重试节奏或真实探测。
3. 后台自动刷新、主机及模块抽屉、通信图不改变；移除的只是总览页头提示。

## 20. 部署卡片日期时间格式（v1.13）

「更新时间」「重试时间」「最后一次更新时间」统一显示浏览器本地时区的完整日期与 24 小时时间（到秒），使用等宽数字。日期时间值在窄屏作为一组换行，不截断。保留原始时间戳与刷新、重试语义，不用当前日期填补缺失值。
