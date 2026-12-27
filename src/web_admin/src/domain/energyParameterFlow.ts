import { channel, fields, type Draft, type Mode } from './energyOptions'

export type Direction = 'up' | 'down'
export type Scalar = string | number | boolean
export type Field = {
  key: string
  label: string
  initial: Scalar
  options?: readonly (readonly [string, string])[]
  min?: number
  max?: number
  integer?: boolean
  unit?: string
  help?: string
  algorithm?: boolean
}
const select = (
  key: string,
  label: string,
  options: string[] | [string, string][],
  initial?: string,
  algorithm = false,
): Field => {
  const pairs = options.map((x): [string, string] => (typeof x === 'string' ? [x, x] : x))
  return { key, label, initial: initial ?? pairs[0]![0], options: pairs, algorithm }
}
const num = (
  key: string,
  label: string,
  initial: number,
  unit: string,
  min: number,
  max: number,
  help: string,
  integer = false,
): Field => ({ key, label, initial, unit, min, max, help, integer })
const n = (
  key: string,
  label: string,
  initial: number,
  unit: string,
  min = 0,
  max = 1000000,
  help = '',
  integer = false,
) => num(key, label, initial, unit, min, max, help, integer)
const sec = (key: string, label: string, initial: number, help: string) =>
  n(key, label, initial, 's', 0.001, 3600, help)
const sw = (key: string, label: string, initial = false): Field => ({ key, label, initial })
const str = (key: string, label: string, initial: string): Field => ({ key, label, initial })
const PA = ['AGC', 'PFR', 'INR'] as const
const QA = ['AVC', 'PVR'] as const
export const allModes = [...PA, ...QA] as const
export const modeNames: Record<Mode, string> = {
  AGC: '自动发电控制',
  PFR: '一次调频',
  INR: '惯量响应',
  AVC: '自动电压控制',
  PVR: '一次调压',
}
export const demoFleet = ['WTG-01', 'WTG-02', 'WTG-03', 'PV-01', 'ESS-01'] as const
export type Lane = 'shared' | 'p' | 'q' | 'outside' | 'fixed'
type GraphItem = readonly [
  id: string,
  title: string,
  lane: Lane,
  x: number,
  y: number,
  algorithm: string,
  detail: string,
]
export const graph = [
  ['redis', 'Redis', 'outside', 0, 65, '实时业务值', '全场与设备遥测'],
  ['binding', '测点绑定', 'shared', 1, 65, '业务点映射', '场站 / 设备 / 时效'],
  ['signal', '信号处理', 'shared', 2, 65, '低通与差分', '滤波 / 死区 / RoCoF'],
  ['state', '设备状态评估', 'shared', 3, 65, '参与策略', '状态 / 样机 / 固定出力'],
  ['available', '可用功率计算', 'shared', 4, 65, '设备上报 / 模型', '风机 / 光伏可用功率'],
  ['capability', '设备能力计算', 'shared', 5, 65, 'P/Q 能力边界', '容量 / 出力 / 爬坡'],
  ['scheduler', '外部调度', 'outside', 0, 235, '外部目标', '调度设定值入口'],
  ['input', '目标接入', 'shared', 1, 235, 'gRPC / Redis', '目标类型 / 最大时龄'],
  ['internal', '内部目标生成', 'shared', 2, 235, '事件响应', '惯量响应 / 一次调压'],
  ['p-arb', '有功模式仲裁', 'fixed', 3, 180, '固定优先级', 'INR ＞ PFR ＞ AGC'],
  ['p-target', '有功目标计算', 'p', 4, 180, '模式专属计算', 'AGC / PFR / INR'],
  ['p-controller', '有功控制器', 'p', 5, 180, '直接 / P / PI / PID', '限幅 / 抗积分饱和'],
  ['p-allocation', '有功分配', 'p', 6, 180, '上调 / 下调', '等分 / 比例 / 优先 / 优化'],
  ['q-arb', '无功模式仲裁', 'fixed', 3, 305, '固定优先级', 'PVR ＞ AVC'],
  ['q-target', '无功目标计算', 'q', 4, 305, '模式专属计算', 'AVC / PVR'],
  ['q-controller', '无功控制器', 'q', 5, 305, '直接 / P / PI / PID', '限幅 / 抗积分饱和'],
  ['q-allocation', '无功分配', 'q', 6, 305, '上调 / 下调', '等分 / 比例 / 优先 / 优化'],
  ['joint', 'P/Q 联合仲裁', 'fixed', 7, 235, '联合能力约束', '配置一致性 / 候选有效性'],
  ['safety', '安全校验', 'fixed', 8, 235, '指令出站校验', '权限 / 状态 / 约束 / 时效'],
  ['commands', '指令生成', 'shared', 9, 235, 'Commander 映射', '跟踪 / 限功率 / 指令边界'],
  ['commander', 'Commander', 'outside', 10, 235, '指令执行', '外部模块 · 只读'],
  ['tracking', '执行结果跟踪', 'shared', 10, 100, '轮询查询', '执行状态 / 通信超时'],
  ['devices', '现场设备', 'outside', 10, 465, '执行与响应', '设备测量反馈'],
  ['collector', 'Collector', 'outside', 7, 465, '测点采集', '现场数据上送'],
  ['sink', 'Sink', 'outside', 3, 465, '业务值分发', '写回 Redis'],
] as const satisfies readonly GraphItem[]
export type NodeId = (typeof graph)[number][0]
export type PanelId = NodeId | 'global'
export const graphById = Object.fromEntries(graph.map((item) => [item[0], item])) as Record<
  NodeId,
  (typeof graph)[number]
>
export const nodeTitle = (id: PanelId) => (id === 'global' ? '全局参数' : graphById[id][1])
export const isEditable = (id: PanelId) =>
  id === 'global' || !['outside', 'fixed'].includes(graphById[id][2])
export type NodeTone = 'p' | 'q' | 'shared' | 'neutral'
const feedbackNodes: readonly NodeId[] = ['redis', 'devices', 'collector', 'sink', 'tracking']
export function nodeTone(id: NodeId): NodeTone {
  if (id.startsWith('p-')) return 'p'
  if (id.startsWith('q-')) return 'q'
  return feedbackNodes.includes(id) || graphById[id][2] === 'outside' ? 'neutral' : 'shared'
}

export const stepDescriptions: Partial<Record<PanelId, string>> = {
  global:
    '设置 EM 服务的启动策略、各模式与设备通道的使能，以及时序和资源容量。修改只存为草稿，不影响运行控制。',
  binding: '将 Redis 中的全场和设备业务测点绑定到 EM 输入，统一点位、单位和有效期。',
  signal: '对采样做低通滤波和死区处理，并从频率样本估计频率变化率（RoCoF），供后续控制计算使用。',
  state:
    '按设备和 P/Q 通道评估是否参与分配。可设为只读、自由运行、固定出力或参与分配，并指定样机。',
  available: '计算设备当前可用功率。可直接采用设备上报值，也可按风机功率曲线或光伏模型估算。',
  capability:
    '根据铭牌容量、P/Q 上下限和爬坡速度计算设备调节边界。预览反映当前选择的能力模型和预留约束。',
  input: '接收调度目标或选择内部生成，按模式解释目标类型，并拒绝超出有效期或最大时龄的目标。',
  internal: '从现场频率变化率或电压偏差判断是否进入惯量响应或一次调压，并按退出阈值结束响应。',
  'p-arb': '从已使能且目标有效的有功模式中，按固定优先级选择当前模式。',
  'q-arb': '从已使能且目标有效的无功模式中，按固定优先级选择当前模式。',
  'p-target': '按 AGC、一次调频或惯量响应计算场站有功目标，结果送入有功控制器。',
  'q-target': '按 AVC 或一次调压计算场站无功目标，结果送入无功控制器。',
  'p-controller': '根据有功目标和反馈生成待分配的有功调节量，可直接跟随或使用 P、PI、PID 控制。',
  'q-controller': '根据无功目标和反馈生成待分配的无功调节量，可直接跟随或使用 P、PI、PID 控制。',
  'p-allocation': '将场站有功调节量分配到可参与的设备，各模式可分别设置上调和下调策略。',
  'q-allocation': '将场站无功调节量分配到可参与的设备，各模式可分别设置上调和下调策略。',
  joint: '用同一设备的 P/Q 能力边界联合检查有功和无功分配候选。',
  safety: '在指令生成前检查控制权限、设备状态、配置约束和候选指令的有效性。',
  commands: '把通过校验的分配结果转换成 Commander 业务测点指令，并区分功率跟踪和限功率语义。',
  tracking: '从 Commander 查询每条指令的执行结果。查询超时表示结果尚未确认，不等同于执行失败。',
}

export const modeOptions = (id: PanelId): readonly Mode[] =>
  id.startsWith('p-')
    ? PA
    : id.startsWith('q-')
      ? QA
      : id === 'internal'
        ? ['PFR', 'INR', 'PVR']
        : id === 'input' || id === 'global' || id === 'commands'
          ? allModes
          : []
export const isAllocation = (id: PanelId) => id.endsWith('-allocation')
export const isDeviceScoped = (id: PanelId) =>
  ['state', 'available', 'capability', 'commands'].includes(id)
export type Context = { id: PanelId; mode?: Mode; direction?: Direction; device?: string }
export const contextKey = (c: Context) =>
  [c.id, c.mode ?? '', c.direction ?? '', c.device ?? ''].join(':')
export const contextFrom = (key: string): Context => {
  const [id, mode, direction, device] = key.split(':')
  return {
    id: id as PanelId,
    mode: (mode || undefined) as Mode | undefined,
    direction: (direction || undefined) as Direction | undefined,
    device: device || undefined,
  }
}
export function contextLabel(c: Context) {
  return [
    nodeTitle(c.id),
    c.mode,
    c.direction ? (c.direction === 'up' ? '上调' : '下调') : undefined,
    c.device,
  ]
    .filter(Boolean)
    .join(' / ')
}
export type Binding = {
  id: string
  scope: '全场' | '设备'
  signal: string
  point: string
  redis: string
  unit: string
  ttl: number
}
export type Knot = { wind: number; power: number }
export type Group = {
  values: Record<string, Scalar>
  order?: string[]
  curve?: Knot[]
  bindings?: Binding[]
}
export type Groups = Record<string, Group>
const windCurve = (): Knot[] => [
  { wind: 0, power: 0 },
  { wind: 3, power: 0 },
  { wind: 6, power: 500 },
  { wind: 9, power: 1600 },
  { wind: 12, power: 3000 },
  { wind: 25, power: 3000 },
]
const defaultBindings = (): Binding[] => [
  {
    id: 'plant-p',
    scope: '全场',
    signal: '并网有功',
    point: 'pcc.active_power',
    redis: 'plant:pcc:p',
    unit: 'kW',
    ttl: 3,
  },
  {
    id: 'plant-q',
    scope: '全场',
    signal: '并网无功',
    point: 'pcc.reactive_power',
    redis: 'plant:pcc:q',
    unit: 'kvar',
    ttl: 3,
  },
  {
    id: 'plant-f',
    scope: '全场',
    signal: '频率',
    point: 'pcc.frequency',
    redis: 'plant:pcc:f',
    unit: 'Hz',
    ttl: 2,
  },
  {
    id: 'plant-u',
    scope: '全场',
    signal: '电压',
    point: 'pcc.voltage',
    redis: 'plant:pcc:u',
    unit: 'V',
    ttl: 2,
  },
  {
    id: 'device-p',
    scope: '设备',
    signal: '设备有功',
    point: 'device.active_power',
    redis: 'device:{id}:p',
    unit: 'kW',
    ttl: 3,
  },
  {
    id: 'device-q',
    scope: '设备',
    signal: '设备无功',
    point: 'device.reactive_power',
    redis: 'device:{id}:q',
    unit: 'kvar',
    ttl: 3,
  },
  {
    id: 'device-w',
    scope: '设备',
    signal: '机舱风速',
    point: 'device.nacelle_wind',
    redis: 'device:{id}:wind',
    unit: 'm/s',
    ttl: 3,
  },
  {
    id: 'device-s',
    scope: '设备',
    signal: '设备状态',
    point: 'device.status',
    redis: 'device:{id}:state',
    unit: '枚举',
    ttl: 3,
  },
]
const model = (d: string | undefined) =>
  d === 'PV-01' ? 'pv' : d === 'ESS-01' ? 'reported' : 'wind'
const deviceRating = (d: string | undefined) =>
  d === 'PV-01' ? 1800 : d === 'ESS-01' ? 1200 : d === 'WTG-02' ? 3200 : 3000
const kpHelp = '误差到输出的比例增益。具体量纲取决于当前模式选用的目标。'
export function parameterFields(c: Context, d: Record<string, Scalar> = {}): Field[] {
  const m = c.mode ?? 'AGC'
  const q = channel(m) === 'Q'
  const unit = q ? 'kvar' : 'kW'
  if (c.id === 'global') {
    if (c.device)
      return [sw('pEnabled', '有功通道使能', true), sw('qEnabled', '无功通道使能', true)]
    if (c.mode)
      return [
        sw('modeEnabled', '模式使能', m === 'AGC' || m === 'AVC'),
        sw('modeStartup', '允许该模式随服务启动'),
      ]
    return [
      select('startupPolicy', '启动控制策略', [
        ['observe', '观察，等待授权'],
        ['configured', '按草稿配置恢复许可'],
      ]),
      sw('serviceEnabled', '服务使能', true),
      sec('statePeriod', '状态更新周期', 1, '设备状态和能力复核间隔。'),
      sec('sendPeriod', '指令下发周期', 1, '相邻指令批次的最小间隔。'),
      sec('resultPeriod', '结果查询周期', 1, '执行结果轮询间隔。'),
      sec('timeout', '通信超时', 3, '超过期限后标记通信结果超时。'),
      n('batch', '指令批容量', 50, '条', 1, 10000, '单批允许的指令数量。', true),
      n('buffer', '结果缓冲容量', 128, '条', 1, 100000, '执行结果队列上限。', true),
      n('subscriptions', '订阅容量', 8, '个', 1, 1024, '并发反馈订阅上限。', true),
    ]
  }
  if (c.id === 'signal')
    return [
      sw('filter', '启用低通滤波', true),
      ...(d.filter !== false
        ? [sec('tau', '低通时间常数', 0.5, '数值越大，滤波越平滑，响应越慢。')]
        : []),
      n('pDeadband', '有功控制死区', 20, 'kW', 0, 10000, '误差绝对值在死区内不调整。'),
      n('qDeadband', '无功控制死区', 10, 'kvar', 0, 10000, '误差绝对值在死区内不调整。'),
      select(
        'rocof',
        '频率变化率算法',
        [
          ['difference', '窗口差分'],
          ['regression', '滑窗线性拟合'],
        ],
        undefined,
        true,
      ),
      sec('window', 'RoCoF 计算窗口', 0.2, '从最近窗口估计频率变化率（Hz/s）。'),
    ]
  if (c.id === 'state') {
    const policies: [string, string][] = [
      ['read_only', '只读'],
      ['free', '自由运行'],
      ['fixed', '固定出力'],
      ['participate', '参与分配'],
    ]
    return [
      select('pPolicy', 'P 参与策略', policies, 'participate', true),
      ...(d.pPolicy === 'fixed'
        ? [
            n(
              'fixedP',
              '固定有功',
              0,
              'kW',
              0,
              deviceRating(c.device),
              '有功策略为固定出力时使用。',
            ),
          ]
        : []),
      select('qPolicy', 'Q 参与策略', policies, 'participate'),
      ...(d.qPolicy === 'fixed'
        ? [n('fixedQ', '固定无功', 0, 'kvar', -10000, 10000, '无功策略为固定出力时使用。')]
        : []),
      sw('sample', '设为样机'),
      sec('stateTtl', '状态有效期', 3, '过期样本不视为当前设备状态。'),
    ]
  }
  if (c.id === 'available')
    return [
      select(
        'powerModel',
        '可用功率来源',
        [
          ['reported', '设备上报'],
          ['wind', '风机功率曲线'],
          ['pv', '光伏功率模型'],
        ],
        model(c.device),
        true,
      ),
      ...(d.powerModel === 'reported'
        ? [
            str('powerPoint', '可用功率业务点', 'device.available_power'),
            sec('powerTtl', '读数有效期', 3, '设备上报的可用功率最大时龄。'),
          ]
        : []),
      ...(d.powerModel === 'wind' ? [sw('derated', '曲线已包含内部降额')] : []),
      ...(d.powerModel === 'pv'
        ? [
            n('dcRated', '组件额定容量', 2000, 'kWp', 1, 1000000, '标准测试条件下的阵列容量。'),
            n('referenceIrradiance', '参考辐照度', 1000, 'W/m²', 1, 2000, '模型归一化辐照度。'),
            n('referenceTemp', '参考温度', 25, '°C', -40, 100, '模型归一化组件温度。'),
            n(
              'temperatureCoeff',
              '功率温度系数',
              -0.4,
              '%/°C',
              -2,
              1,
              '相对参考温度每变化 1 °C 的功率百分比变化。',
            ),
            n(
              'inverterEfficiency',
              '逆变效率',
              98,
              '%',
              1,
              100,
              '将直流可用功率折算为交流可用功率。',
            ),
          ]
        : []),
    ]
  if (c.id === 'capability') {
    const rating = deviceRating(c.device)
    return [
      select(
        'capability',
        '能力模型',
        [
          ['rectangle', '矩形能力模型'],
          ['circle', '视在功率圆模型'],
        ],
        'rectangle',
        true,
      ),
      select('policy', '能力约束策略', [
        ['p', '有功优先'],
        ['q', '无功优先'],
        ['reserve', '预留容量'],
      ]),
      ...(d.policy === 'reserve'
        ? [
            n('pReserve', '有功预留', 100, 'kW', 0, rating, '可行域从有功边界扣除预留。'),
            n('qReserve', '无功预留', 80, 'kvar', 0, rating, '可行域从无功两侧扣除预留。'),
          ]
        : []),
      n(
        'sRated',
        '额定视在容量',
        Math.round(rating * 1.1),
        'kVA',
        1,
        1000000,
        '视在功率圆所使用的额定容量。',
      ),
      n('pRated', '额定有功', rating, 'kW', 1, 1000000, '设备铭牌额定有功。'),
      n(
        'qRated',
        '额定无功',
        Math.round(rating * 0.3),
        'kvar',
        1,
        1000000,
        '设备铭牌额定无功幅值。',
      ),
      n(
        'pMin',
        '有功下限',
        c.device === 'ESS-01' ? -rating : 0,
        'kW',
        -1000000,
        1000000,
        '设备允许的最小有功。',
      ),
      n('pMax', '有功上限', rating, 'kW', -1000000, 1000000, '设备允许的最大有功。'),
      n(
        'qMin',
        '无功下限',
        -Math.round(rating * 0.3),
        'kvar',
        -1000000,
        1000000,
        '设备允许的最小无功。',
      ),
      n(
        'qMax',
        '无功上限',
        Math.round(rating * 0.3),
        'kvar',
        -1000000,
        1000000,
        '设备允许的最大无功。',
      ),
      n('pRamp', '有功爬坡速率', 350, 'kW/s', 0, 1000000, '有功变化速率上限。'),
      n('qRamp', '无功爬坡速率', 100, 'kvar/s', 0, 1000000, '无功变化速率上限。'),
    ]
  }
  if (c.id === 'input')
    return [
      select(
        'source',
        '目标来源',
        [
          ['grpc', 'gRPC'],
          ['redis', 'Redis'],
          ...(m === 'PFR' || m === 'INR' || m === 'PVR'
            ? [['internal', '内部生成'] as [string, string]]
            : []),
        ],
        m === 'INR' || m === 'PVR' ? 'internal' : 'grpc',
        true,
      ),
      select(
        'targetKind',
        '目标类型',
        m === 'AGC'
          ? ['绝对有功']
          : m === 'PFR'
            ? d.source === 'internal'
              ? ['增量']
              : ['绝对值', '增量']
            : m === 'INR'
              ? d.source === 'internal'
                ? ['频率变化率']
                : ['绝对值', '增量']
              : m === 'AVC'
                ? ['无功目标', '电压目标', '功率因数目标']
                : d.source === 'internal'
                  ? ['内部电压响应']
                  : ['外部无功目标'],
        m === 'PFR' ? '增量' : undefined,
      ),
      ...(d.source === 'redis'
        ? [
            str('redisPoint', '同源目标测点', ''),
            str('permitPoint', '外部许可测点', ''),
            ...(['PFR', 'PVR', 'INR'].includes(m)
              ? [str('actionPoint', '动作测点', ''), str('eventPoint', '事件序号测点', '')]
              : []),
          ]
        : []),
      sec('validity', '目标有效期', 2, '目标发出后允许有效的最长时间。'),
      sec('maxAge', '最大时龄', 5, '拒绝超过该时间的上游目标样本。'),
    ]
  if (c.id === 'internal') {
    const unit = m === 'PFR' ? 'Hz' : m === 'INR' ? 'Hz/s' : 'V'
    return [
      sw('enabled', '启用内部目标生成', false),
      ...(m === 'PFR'
        ? [
            n('frequency', '额定频率', 0, 'Hz', 0.001, 1000, '按场站配置填写'),
            n('droop', '调差增益', 0, 'kW/Hz', 0.001, 1e9, '按已核准参数填写'),
          ]
        : []),
      n(
        'on',
        '动作阈值',
        m !== 'PVR' ? 0.2 : 250,
        unit,
        0.001,
        100000,
        '扰动幅值达到动作阈值时生成目标。',
      ),
      n(
        'off',
        '退出阈值',
        m !== 'PVR' ? 0.08 : 100,
        unit,
        0,
        100000,
        '扰动幅值降到该阈值时退出；必须低于动作阈值。',
      ),
      ...(m === 'PVR'
        ? [n('voltage', '参考电压', 35000, 'V', 1, 1000000, '本地电压响应的参考。')]
        : [sec('hold', '基线最短保持', 0.5, '事件触发后的最短基线保持时间。')]),
    ]
  }
  if (c.id.endsWith('-target')) {
    const sample = [sec('targetCycle', '控制周期', 1, '模式目标重新计算的间隔。')]
    if (m === 'AGC')
      return [
        ...sample,
        n('pTarget', '绝对有功目标', 8500, 'kW', 0, 1000000, '保存为草稿，不下发启停或功率指令。'),
      ]
    if (m === 'PFR')
      return [
        ...sample,
        select(
          'targetKind',
          '调频目标口径',
          d.source === 'internal' ? ['增量'] : ['绝对值', '增量'],
          '增量',
        ),
        select(
          'combine',
          '目标计算模式',
          d.source === 'internal' || d.targetKind !== '绝对值'
            ? [['1', '1 · 增量叠加同向 AGC']]
            : [
                ['0', '0 · 直接采用绝对目标'],
                ['1', '1 · 增量叠加同向 AGC'],
                ['2', '2 · 同向 AGC 修正绝对目标'],
              ],
          '1',
          true,
        ),
        n('agcGain', 'AGC 叠加系数', 0, '×', -10, 10, '同向 AGC 参与合成的倍数。'),
        n('bias', '目标偏置', 0, 'kW', -1000000, 1000000, '合成完成后加到目标上的偏置。'),
        ...[1, 10].flatMap((t) =>
          ['升', '降'].map((label, i) =>
            n(
              'rate' + t + i,
              t + ' 分钟' + label + '限值',
              t === 1 ? 1000 : 5000,
              'kW',
              0,
              1000000,
              '对应时间窗口内的同方向最大变化量。',
            ),
          ),
        ),
      ]
    if (m === 'INR')
      return [
        ...sample,
        select('targetKind', '惯量目标口径', ['绝对值', '增量'], '频率变化率', true),
        select('baseline', '响应基准', ['事件锁定', '实时基准']),
        n(
          'inertia',
          '惯量响应系数',
          600,
          'kW/(Hz/s)',
          0,
          1000000,
          '按频率变化率折算惯量补偿的幅值。',
        ),
      ]
    if (m === 'AVC')
      return [
        ...sample,
        select(
          'targetKind',
          '电压控制目标',
          ['无功目标', '电压目标', '功率因数目标'],
          undefined,
          true,
        ),
        ...(d.targetKind !== '电压目标' && d.targetKind !== '功率因数目标'
          ? [n('reactiveTarget', '无功目标', 0, 'kvar', -1000000, 1000000, '场站无功设定。')]
          : []),
        ...(d.targetKind === '电压目标'
          ? [n('voltage', '电压目标', 35000, 'V', 1, 1000000, '场站并网点电压设定。')]
          : []),
        ...(d.targetKind === '功率因数目标'
          ? [n('pf', '功率因数目标', 0.98, '', 0.01, 1, '无功方向由下方单独配置。')]
          : []),
        n('voltageGain', '电压调节系数', 0.8, 'kvar/V', 0, 10000, '电压误差到无功目标的换算系数。'),
        select('qDirection', '无功方向', ['正向', '反向']),
      ]
    return [
      ...sample,
      select('targetKind', '调压目标来源', ['外部无功目标', '内部电压响应'], '内部电压响应', true),
      ...(d.targetKind === '外部无功目标'
        ? [n('reactiveTarget', '外部无功设定', 0, 'kvar', -1000000, 1000000, '外部参考目标。')]
        : [
            n('voltage', '电压参考值', 35000, 'V', 1, 1000000, '内部一次调压的电压参考。'),
            n(
              'voltageGain',
              '无功电压调节系数',
              0.8,
              'kvar/V',
              0,
              10000,
              '电压扰动到无功补偿的增益。',
            ),
          ]),
    ]
  }
  if (c.id.endsWith('-controller'))
    return [
      select(
        'law',
        '控制器算法',
        [
          ['direct', '直接控制'],
          ['P', 'P'],
          ['PI', 'PI'],
          ['PID', 'PID'],
        ],
        'direct',
        true,
      ),
      ...(d.law && d.law !== 'direct' ? [n('kp', '比例增益 Kp', 1, '', 0, 10000, kpHelp)] : []),
      ...(d.law === 'PI' || d.law === 'PID'
        ? [
            n('ki', '积分增益 Ki', 0.1, '1/s', 0, 10000, '持续误差的积分增益。'),
            select('antiWindup', '抗积分饱和', [
              ['conditional', '条件积分'],
              ['clamp', '积分钳位'],
            ]),
            ...(d.antiWindup === 'clamp'
              ? [n('iCap', '积分限幅', 2000, unit, 0, 1000000, '限制积分项绝对值。')]
              : []),
          ]
        : []),
      ...(d.law === 'PID'
        ? [
            n('kd', '微分增益 Kd', 0.02, 's', 0, 10000, '对误差变化速率的增益。'),
            sec('df', '微分滤波', 0.1, '微分支路的低通时间常数。'),
          ]
        : []),
      n(
        'outputMin',
        '输出下限',
        q ? -4500 : 0,
        unit,
        -1000000,
        1000000,
        '配置允许的最小控制器输出。',
      ),
      n(
        'outputMax',
        '输出上限',
        q ? 4500 : 12500,
        unit,
        -1000000,
        1000000,
        '配置允许的最大控制器输出。',
      ),
    ]
  if (isAllocation(c.id) && !c.direction)
    return [
      sec('allocationCycle', '分配周期', 1, '该模式上、下调策略共用此周期。'),
      n(
        'tolerance',
        '分配容差',
        0.01,
        unit,
        0.000001,
        10000,
        '目标与已分配之差小于该容差时可以停止。',
      ),
      sw('redistribute', '启用再分配', true),
      n('iterations', '再分配迭代上限', 100, '次', 1, 10000, '限制分配重试次数。', true),
      ...['目标更新', '设备能力变化', '授权变化', '模式切换', '配置生效'].map((x, i) =>
        sw('trigger' + i, x + '时触发', true),
      ),
    ]
  if (isAllocation(c.id)) {
    const raw = d as Draft
    const inherited = fields('allocation', m, raw, channel(m))
    const get = (key: string): Field => {
      const f = inherited.find((x) => x.key === key)!
      return { ...f, initial: f.initial as Scalar, algorithm: key === 'strategy' }
    }
    return [
      select(
        'strategy',
        '分配算法',
        [
          ['equal', '等分配'],
          ['proportional', '比例分配'],
          ['priority', '优先级分配'],
          ['optimization', '优化分配'],
        ],
        c.direction === 'down' ? 'equal' : 'proportional',
        true,
      ),
      ...(d.strategy === 'equal' ? [get('equalMode')] : []),
      ...(d.strategy === 'proportional'
        ? [
            get('proportionalMode'),
            get('weight'),
            ...(d.weight === 'mixed'
              ? [0, 1, 2, 3].map((i) => ({
                  ...get('weight' + i),
                  unit: '×',
                  help: '四项混合权重系数之和必须为 1。',
                }))
              : []),
          ]
        : []),
      ...(d.strategy === 'optimization'
        ? [
            select('objective', '优化目标', [
              ['absolute', '最小绝对调整量'],
              ['squared', '最小平方调整量'],
              ['balanced', '负载均衡'],
            ]),
            select(
              'solver',
              '求解器',
              d.objective === 'absolute' || d.objective == null ? ['LP'] : ['QP'],
            ),
            ...(d.objective === 'balanced'
              ? [
                  n(
                    'loading',
                    '目标负载率',
                    80,
                    '%',
                    0,
                    100,
                    '负载均衡时用于衡量偏差的目标负载率。',
                  ),
                ]
              : []),
            sec('solverTime', '求解时间上限', 0.2, '求解器配置，仅展示参数。'),
            n(
              'solverIterations',
              '求解迭代上限',
              100,
              '次',
              1,
              10000,
              '限制单次求解迭代次数。',
              true,
            ),
          ]
        : []),
    ]
  }
  if (c.id === 'commands')
    return [
      select(
        'semantic',
        '指令语义',
        q ? ['功率跟踪'] : ['功率跟踪', '限功率上限'],
        undefined,
        true,
      ),
      str(
        'point',
        'Commander 测点映射',
        (c.device ?? 'WTG-01') + (q ? '.q_setpoint' : '.p_setpoint'),
      ),
      select('location', '测量位置', ['设备端', '场站 PCC']),
      n(
        'commandMin',
        '指令下限',
        q ? -900 : 0,
        unit,
        -1000000,
        1000000,
        '业务单位下的指令最小值。',
      ),
      n(
        'commandMax',
        '指令上限',
        q ? 900 : deviceRating(c.device),
        unit,
        -1000000,
        1000000,
        '业务单位下的指令最大值。',
      ),
      ...(d.semantic === '限功率上限'
        ? [
            n(
              'release',
              '解除限功率设定值',
              deviceRating(c.device),
              'kW',
              0,
              1000000,
              '解除限功率时写入的业务值。',
            ),
          ]
        : []),
    ]
  if (c.id === 'tracking')
    return [
      sec('period', '查询周期', 1, '轮询 Commander 获取单次指令的执行结果。'),
      sec('timeout', '通信超时', 3, '超时不等同于成功或确认执行失败。'),
    ]
  return []
}
export function materialize(c: Context, stored?: Group): Group {
  const values = { ...stored?.values }
  for (let pass = 0; pass < 3; pass++) {
    for (const f of parameterFields(c, values)) {
      const v = values[f.key]
      if (v === undefined || (f.options && !f.options.some(([key]) => key === v)))
        values[f.key] = f.initial
    }
  }
  const active = Object.fromEntries(parameterFields(c, values).map((f) => [f.key, values[f.key]!]))
  return {
    values: { ...active },
    ...(c.id === 'binding' ? { bindings: stored?.bindings ?? defaultBindings() } : {}),
    ...(c.id === 'available' && active.powerModel === 'wind'
      ? { curve: stored?.curve ?? windCurve() }
      : {}),
    ...(isAllocation(c.id) && active.strategy === 'priority'
      ? { order: stored?.order ?? [...demoFleet] }
      : {}),
  }
}
export function groupError(c: Context, group: Group): string {
  const d = group.values
  if (c.id === 'input' && d.source === 'redis') {
    const keys = parameterFields(c, d)
      .filter((f) => f.key.endsWith('Point'))
      .map((f) => String(d[f.key] ?? '').trim())
    if (keys.some((k) => !k)) return '请绑定完整的工业调度点组。'
    if (new Set(keys).size !== keys.length) return '目标、许可、动作和事件序号不能共用测点。'
  }
  for (const f of parameterFields(c, d)) {
    const v = d[f.key]
    if (
      typeof f.initial === 'number' &&
      (typeof v !== 'number' ||
        !Number.isFinite(v) ||
        v < (f.min ?? -Infinity) ||
        v > (f.max ?? Infinity) ||
        (f.integer && !Number.isInteger(v)))
    )
      return '请检查「' + f.label + '」的数值和范围。'
    if (!f.options && typeof f.initial === 'string' && !String(v ?? '').trim())
      return '请填写「' + f.label + '」。'
  }
  for (const [low, high, msg] of [
    ['outputMin', 'outputMax', '输出'],
    ['pMin', 'pMax', '有功'],
    ['qMin', 'qMax', '无功'],
    ['commandMin', 'commandMax', '指令'],
  ] as const) {
    if (typeof d[low] === 'number' && typeof d[high] === 'number' && d[low] > d[high])
      return msg + '下限不能大于上限。'
  }
  if (c.id === 'internal' && Number(d.off) >= Number(d.on)) return '退出阈值必须低于动作阈值。'
  if (c.id === 'p-target' && c.mode === 'PFR' && d.combine !== '1' && d.targetKind === '增量')
    return '模式 0 和 2 仅接受绝对值目标。'
  if (
    d.strategy === 'proportional' &&
    d.weight === 'mixed' &&
    Math.abs([0, 1, 2, 3].reduce((a, i) => a + Number(d['weight' + i]), 0) - 1) > 1e-8
  )
    return '混合权重系数之和必须为 1。'
  if (
    group.curve &&
    (group.curve.length < 2 ||
      group.curve.some(
        (p, i, a) =>
          !Number.isFinite(p.wind) ||
          !Number.isFinite(p.power) ||
          p.wind < 0 ||
          p.wind > 80 ||
          p.power < 0 ||
          p.power > 1000000 ||
          (i > 0 && p.wind <= a[i - 1]!.wind),
      ))
  )
    return '功率曲线至少有两个点，风速须严格递增（0～80 m/s），功率不可为负。'
  if (
    group.bindings &&
    (!group.bindings.length ||
      group.bindings.some(
        (b) =>
          !b.signal.trim() ||
          !b.point.trim() ||
          !b.redis.trim() ||
          !b.unit.trim() ||
          !Number.isFinite(b.ttl) ||
          b.ttl < 0.001 ||
          b.ttl > 3600,
      ))
  )
    return '请完整填写测点映射；有效期范围为 0.001～3600 s。'
  if (c.id === 'capability' && !capabilityPoints(d).length)
    return '当前上下限、预留值和额定容量没有共同可行区间。'
  return ''
}
export function capabilityPoints(v: Record<string, Scalar>): number[][] {
  const s = Number(v.sRated)
  const circle = v.capability === 'circle'
  const pReserve = v.policy === 'reserve' ? Number(v.pReserve) : 0
  const qReserve = v.policy === 'reserve' ? Number(v.qReserve) : 0
  const pLo = Number(v.pMin) + pReserve
  const pHi = Number(v.pMax) - pReserve
  const qLo = Number(v.qMin) + qReserve
  const qHi = Number(v.qMax) - qReserve
  const qNearest = Math.max(qLo, Math.min(0, qHi))
  const pBound = circle ? Math.sqrt(s * s - qNearest * qNearest) : Infinity
  const min = Math.max(pLo, -pBound),
    max = Math.min(pHi, pBound)
  if (!Number.isFinite(min) || !Number.isFinite(max) || min > max || qLo > qHi) return []
  const upper: number[][] = [],
    lower: number[][] = []
  for (let i = 0; i <= 60; i++) {
    const p = min + ((max - min) * i) / 60
    const q = circle ? Math.sqrt(Math.max(0, s * s - p * p)) : Infinity
    const lo = Math.max(qLo, -q),
      hi = Math.min(qHi, q)
    if (lo <= hi + 1e-8) {
      upper.push([p, hi])
      lower.push([p, lo])
    }
  }
  return upper.length ? [...upper, ...lower.reverse(), upper[0]!] : []
}
export const copy = <T>(value: T): T => JSON.parse(JSON.stringify(value)) as T
const equals = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b)
export function groupChanges(groups: Groups) {
  return Object.entries(groups).flatMap(([key, draft]) => {
    const c = contextFrom(key)
    const base = materialize(c)
    const specs = [...parameterFields(c, base.values), ...parameterFields(c, draft.values)]
    const labels = Object.fromEntries(specs.map((f) => [f.key, f.label]))
    const format = (k: string, v: Scalar | undefined) =>
      v === undefined
        ? '—'
        : typeof v === 'boolean'
          ? v
            ? '开'
            : '关'
          : (specs.find((f) => f.key === k)?.options?.find(([x]) => x === v)?.[1] ?? String(v))
    const row = (field: string, before: string, after: string) => ({
      key,
      node: c.id,
      context: contextLabel(c),
      field,
      before,
      after,
    })
    const rows = [...new Set([...Object.keys(base.values), ...Object.keys(draft.values)])]
      .filter((k) => !equals(base.values[k], draft.values[k]))
      .map((k) => row(labels[k] ?? k, format(k, base.values[k]), format(k, draft.values[k])))
    if (!equals(base.order, draft.order))
      rows.push(
        row(
          '设备优先顺序',
          (base.order ?? []).join(' → ') || '—',
          (draft.order ?? []).join(' → ') || '—',
        ),
      )
    if (!equals(base.curve, draft.curve)) {
      const show = (items?: Knot[]) =>
        items?.map((p) => p.wind + ' m/s: ' + p.power + ' kW').join('；') || '—'
      rows.push(row('风机功率曲线', show(base.curve), show(draft.curve)))
    }
    if (!equals(base.bindings, draft.bindings)) {
      const old = new Map((base.bindings ?? []).map((x) => [x.id, x]))
      const next = new Map((draft.bindings ?? []).map((x) => [x.id, x]))
      const show = (x?: Binding) =>
        x ? [x.scope, x.signal, x.point, x.redis, x.unit, x.ttl + ' s'].join(' · ') : '—'
      for (const id of new Set([...old.keys(), ...next.keys()]))
        if (!equals(old.get(id), next.get(id)))
          rows.push(
            row(
              '测点 ' + (next.get(id)?.signal || old.get(id)?.signal),
              show(old.get(id)),
              show(next.get(id)),
            ),
          )
    }
    return rows
  })
}
export const changed = (a: Group | undefined, b: Group | undefined, ctx: Context) =>
  !equals(a ?? materialize(ctx), b ?? materialize(ctx))
