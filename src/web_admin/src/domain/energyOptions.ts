export const modes = ['AGC', 'AVC', 'PFR', 'INR', 'PVR'] as const
export type Mode = (typeof modes)[number]
type Value = string | number | boolean | undefined
export type Draft = Record<string, Value>
type Choice = readonly [string, string]
type Field = {
  key: string
  label: string
  initial?: Value
  options?: readonly Choice[]
  min?: number
  max?: number
  integer?: boolean
}
const choices = (...keys: string[]): Choice[] => keys.map((key) => [key, key])
const choice = (
  key: string,
  label: string,
  options: readonly Choice[],
  initial = options[0]?.[0],
): Field => ({ key, label, options, initial })
const number = (
  key: string,
  label: string,
  initial?: number,
  min?: number,
  integer = false,
  max?: number,
): Field => ({ key, label, initial, min, integer, max })
const flag = (key: string, label: string, initial = false): Field => ({ key, label, initial })
const str = (key: string, label: string): Field => ({ key, label, initial: '' })
const secs = (key: string, label: string, initial = 1): Field =>
  number(key, label + '（s）', initial, 0.001)
export const controlStages = [
  ['input', '目标接入', '选择指令来源、目标类型、有效期与采样条件。'],
  ['calculation', '目标计算', '选择控制律并配置滤波、增益、限幅及模式专用参数。'],
  ['allocation', '功率分配', '按模式和方向配置策略、参与权重与优化约束。'],
  ['capability', '设备能力', '按设备配置有功/无功边界、分配策略及理论功率模型。'],
  ['dispatch', '指令与反馈', '按设备和通道设置指令语义、测点绑定及反馈时效。'],
  ['startup', '启动与时序', '配置启动许可与运行超时。启动许可不能替代实时授权。'],
] as const
export type Stage = (typeof controlStages)[number][0]
export const channel = (m: Mode) => (m === 'AVC' || m === 'PVR' ? 'Q' : 'P')
const sources: Choice[] = [
  ['grpc', 'gRPC'],
  ['redis', 'Redis'],
  ['internal', '内部触发'],
]
const targetKinds: Record<Mode, Choice[]> = {
  AGC: [['absolute', '绝对有功（kW）']],
  AVC: [
    ['reactive', '无功（kvar）'],
    ['voltage', '电压（V）'],
    ['power_factor', '功率因数'],
  ],
  PFR: [
    ['absolute', '绝对有功（kW）'],
    ['increment', '有功增量（kW）'],
  ],
  INR: [
    ['absolute', '绝对有功（kW）'],
    ['increment', '有功增量（kW）'],
  ],
  PVR: [['reactive', '无功（kvar）']],
}
export { analysisDevices as demoDevices } from './workbench'
export function fields(stage: Stage, mode: Mode, d: Draft, ch: 'P' | 'Q'): Field[] {
  switch (stage) {
    case 'input': {
      const src = mode === 'AGC' || mode === 'AVC' ? sources.slice(0, 2) : sources
      const internal = d.source === 'internal'
      return [
        flag('modeEnabled', '配置允许该模式'),
        choice('source', '目标来源', src),
        choice(
          'targetKind',
          '目标类型',
          internal
            ? mode === 'INR'
              ? [['rocof', '频率变化率']]
              : mode === 'PFR'
                ? [['increment', '有功增量（kW）']]
                : [['voltage', '电压（V）']]
            : targetKinds[mode],
        ),
        secs('inputValidity', '输入最大有效期', 2),
        secs('targetAge', '目标最大时龄', 5),
        ...(d.source === 'redis' ? [str('redisPoint', 'Redis 场站目标测点')] : []),
        ...(internal
          ? [
              number('activation', '触发阈值', 0.1, 0.001),
              number('release', '退出阈值', 0.05, 0),
              ...(mode === 'PVR' ? [number('voltage', '参考电压（V）', undefined, 0.001)] : []),
              ...(mode === 'PFR'
                ? [
                    number('frequency', '额定频率（Hz）', undefined, 0.001),
                    number('droop', '调差增益（kW/Hz）', undefined, 0.001),
                  ]
                : []),
            ]
          : []),
      ]
    }
    case 'calculation':
      return [
        choice('law', '控制律', [['direct', '直接跟随'], ...choices('P', 'PI', 'PID')]),
        secs('targetCycle', '目标计算周期'),
        number('timeConstant', '滤波时间常数（s，0 为不滤波）', 0, 0),
        number('deadband', '死区', 0, 0),
        ...(d.law && d.law !== 'direct' ? [number('kp', '比例增益 Kp', 1, 0)] : []),
        ...(d.law === 'PI' || d.law === 'PID'
          ? [
              number('ki', '积分增益 Ki', 0, 0),
              choice('antiWindup', '抗积分饱和', [
                ['conditional', '条件积分'],
                ['clamp', '积分钳位'],
              ]),
            ]
          : []),
        ...(d.law === 'PID'
          ? [number('kd', '微分增益 Kd', 0, 0), number('derivativeFilter', '微分滤波（s）', 0, 0)]
          : []),
        number('outputMin', '输出下限'),
        number('outputMax', '输出上限'),
        ...(mode === 'PFR'
          ? [
              choice(
                'pfrTargetMode',
                '一次调频合成模式',
                d.source === 'internal' || d.targetKind === 'increment'
                  ? [['1', '按调频增量叠加同向 AGC']]
                  : [
                      ['0', '直接采用绝对目标'],
                      ['1', '按调频增量叠加同向 AGC'],
                      ['2', '按同向 AGC 修正绝对目标'],
                    ],
                '1',
              ),
              number('kAgc', 'AGC 设定增益', 0),
              choice('bias', '目标偏置', [
                ['none', '无'],
                ['add', '加法'],
                ['multiply', '乘法'],
              ]),
              ...(d.bias && d.bias !== 'none' ? [number('biasValue', '偏置值', 0)] : []),
              flag('rateLimit', '启用目标变化量约束'),
              ...(d.rateLimit
                ? [
                    number('up1', '1 分钟上升（kW）', 1000, 0),
                    number('down1', '1 分钟下降（kW）', 1000, 0),
                    number('up10', '10 分钟上升（kW）', 5000, 0),
                    number('down10', '10 分钟下降（kW）', 5000, 0),
                    secs('minSample', '最小采样间隔'),
                  ]
                : []),
            ]
          : []),
        ...(mode === 'INR'
          ? [
              choice('baseline', '惯量基线', [
                ['event_locked', '事件锁定'],
                ['realtime', '实时'],
              ]),
              number('kj', '惯量增益 KJ', 1),
            ]
          : []),
        ...(mode === 'PVR'
          ? [
              number('ku', '电压增益 KU', 1),
              number('kqu', '无功电压增益 KQU', 1),
              choice('qDirection', '无功方向', choices('1', '-1')),
            ]
          : []),
      ]
    case 'allocation':
      return [
        choice('strategy', '分配策略', [
          ['equal', '等量'],
          ['proportional', '比例'],
          ['priority', '优先级'],
          ['optimization', '优化'],
        ]),
        ...(d.strategy === 'proportional'
          ? [
              choice('proportionalMode', '比例口径', [
                ['proportional_power', '按功率'],
                ['proportional_increment', '按增量'],
              ]),
            ]
          : !d.strategy || d.strategy === 'equal'
            ? [
                choice('equalMode', '等量口径', [
                  ['equal_power', '等功率'],
                  ['equal_increment', '等增量'],
                ]),
              ]
            : []),
        choice('baselineSource', '分配基线', [['measured', '实测']]),
        choice('weight', '权重基准', [
          ['equal', '等权'],
          ['rated', '额定值'],
          ['available', '可用量'],
          ['headroom', '调节裕度'],
          ['mixed', '混合'],
        ]),
        ...(d.weight === 'mixed'
          ? ['等权', '额定', '可用', '裕度'].map((name, i) =>
              number('weight' + i, name + '系数', i === 0 ? 1 : 0, 0, false, 1),
            )
          : []),
        secs('allocationCycle', '分配周期'),
        flag('redistribute', '允许再分配', true),
        number('tolerance', '数值容差', 0.01, 0.000001),
        number('iterations', '分配迭代上限', 100, 1, true),
        ...['目标更新', '设备能力变化', '授权变化', '模式切换', '配置生效'].map((label, i) =>
          flag('trigger' + i, label + '时重新分配', true),
        ),
        ...(d.strategy === 'optimization'
          ? [
              choice('objective', '优化目标', [
                ['absolute', '最小绝对调节量（LP）'],
                ['squared', '最小平方调节量（QP）'],
                ['balanced', '负荷均衡（QP）'],
              ]),
              secs('solverTime', '求解时限', 0.2),
              number('solverIterations', '求解迭代上限', 100, 1, true),
              ...(d.objective === 'balanced'
                ? [number('loading', '目标负荷率', 0.8, 0, false, 1)]
                : []),
            ]
          : []),
      ]
    case 'capability':
      return [
        choice('capability', '能力模型', [
          ['rectangle', '保证矩形'],
          ['circle', '视在功率圆'],
        ]),
        ...(d.capability === 'circle'
          ? [
              choice('capabilityPolicy', 'P/Q 能力策略', [
                ['active_priority', '有功优先'],
                ['reactive_priority', '无功优先'],
                ['reserved_capacity', '预留容量'],
              ]),
              number('sMax', '视在功率上限（kVA）', 3300, 0.001),
              ...(d.capabilityPolicy === 'reserved_capacity'
                ? [
                    number('pReserve', '有功预留（kW）', 0, 0),
                    number('qReserve', '无功预留（kvar）', 0, 0),
                  ]
                : []),
            ]
          : []),
        number('pMin', '有功下限（kW）', 0),
        number('pMax', '有功上限（kW）', 3000),
        number('qMin', '无功下限（kvar）', -900),
        number('qMax', '无功上限（kvar）', 900),
        number('pRated', '额定有功（kW）', 3000, 0),
        number('qRated', '额定无功（kvar）', 900, 0),
        number('pRamp', '有功爬坡（kW/s）', undefined, 0),
        number('qRamp', '无功爬坡（kvar/s）', undefined, 0),
        number('pFilter', '有功反馈滤波（s）', 0, 0),
        number('qFilter', '无功反馈滤波（s）', 0, 0),
        choice('dispatchP', 'P 分配策略', choices('read_only', 'participate', 'fixed', 'free')),
        choice('dispatchQ', 'Q 分配策略', choices('read_only', 'participate', 'fixed', 'free')),
        ...['P', 'Q'].flatMap((which) => [
          number(which + 'Up', '上调优先级 · ' + which, 0, 0, true),
          number(which + 'Down', '下调优先级 · ' + which, 0, 0, true),
        ]),
        ...(d.dispatchP === 'fixed' ? [number('pFixed', '固定有功（kW）', 0)] : []),
        ...(d.dispatchQ === 'fixed' ? [number('qFixed', '固定无功（kvar）', 0)] : []),
        flag('sampleP', '采样机标记'),
        choice('powerModel', '理论功率模型', [
          ['none', '不配置'],
          ['wind', '风机功率曲线'],
        ]),
        ...(d.powerModel === 'wind'
          ? [
              str('windKnots', '曲线节点（风速:功率，逗号分隔）'),
              flag('derating', '曲线已包含内部降额'),
            ]
          : []),
      ]
    case 'dispatch':
      return [
        choice(
          'semantic',
          '命令语义',
          ch === 'P'
            ? [
                ['power_tracking', '功率跟踪'],
                ['curtailment_upper_limit', '限功率上限'],
              ]
            : [['power_tracking', '功率跟踪']],
        ),
        choice('location', '反馈位置', [
          ['device_terminal', '设备端'],
          ['plant_pcc', '场站 PCC'],
        ]),
        str('businessPoint', '反馈业务点'),
        str('redisPoint', '反馈 Redis Key'),
        secs('validFor', '反馈有效期', 3),
        str('commanderPoint', 'Commander 命令测点'),
        str('revision', '预期 Commander 修订号'),
        ...(d.semantic === 'curtailment_upper_limit'
          ? [number('releaseSetpoint', '退出限功率设定（kW）')]
          : []),
        number('commandMin', '命令下限'),
        number('commandMax', '命令上限'),
      ]
    case 'startup':
      return [
        flag('serviceAuthorized', '配置允许服务控制'),
        flag('serviceStartup', '服务启动许可'),
        flag('modeStartup', '当前模式启动许可'),
        flag('deviceStartup', '当前设备及通道启动许可'),
        secs('configRpc', 'Config RPC 超时'),
        secs('send', '发送超时'),
        secs('rpc', 'Commander RPC 超时'),
        secs('query', '执行查询超时'),
        secs('state', '设备状态更新周期'),
        number('batch', '批大小', 50, 1, true),
        number('streamBuffer', '流缓冲大小', 128, 1, true),
        number('maxSubscriptions', '最大订阅数', 8, 1, true),
      ]
  }
}
export function normalizedDraft(stage: Stage, mode: Mode, raw: Draft, ch: 'P' | 'Q'): Draft {
  const result: Draft = {}
  for (const field of fields(stage, mode, { ...raw }, ch)) {
    const v = raw[field.key]
    const valid = field.options
      ? field.options.some(([key]) => key === v)
      : typeof field.initial === 'boolean'
        ? typeof v === 'boolean'
        : typeof field.initial === 'string'
          ? typeof v === 'string'
          : typeof v === 'number' && Number.isFinite(v)
    result[field.key] = valid ? v : field.initial
  }
  // A mode/source change can remove or introduce conditional fields.
  const adjusted: Draft = {}
  for (const field of fields(stage, mode, result, ch))
    adjusted[field.key] = result[field.key] ?? field.initial
  return adjusted
}
export function draftError(stage: Stage, mode: Mode, d: Draft, ch: 'P' | 'Q'): string {
  for (const f of fields(stage, mode, d, ch)) {
    const v = d[f.key]
    if (v === undefined && typeof f.initial === 'number') return '请填写' + f.label + '。'
    if (
      typeof v === 'number' &&
      (!Number.isFinite(v) ||
        v < (f.min ?? -Infinity) ||
        v > (f.max ?? Infinity) ||
        (f.integer && !Number.isInteger(v)))
    )
      return f.label + '超出允许范围。'
  }
  for (const [a, b, label] of [
    ['release', 'activation', '退出阈值须小于触发阈值'],
    ['outputMin', 'outputMax', '输出下限不能大于上限'],
    ['pMin', 'pMax', '有功下限不能大于上限'],
    ['qMin', 'qMax', '无功下限不能大于上限'],
    ['commandMin', 'commandMax', '命令下限不能大于上限'],
  ] as const) {
    const low = d[a],
      high = d[b]
    if (
      typeof low === 'number' &&
      typeof high === 'number' &&
      (a === 'release' ? low >= high : low > high)
    )
      return label + '。'
  }
  if (
    d.weight === 'mixed' &&
    Math.abs([0, 1, 2, 3].reduce((sum, i) => sum + Number(d['weight' + i] ?? 0), 0) - 1) > 1e-9
  )
    return '混合权重系数之和必须为 1。'
  if (stage === 'input' && d.source === 'redis' && !String(d.redisPoint ?? '').trim())
    return '请填写 Redis 场站目标测点。'
  if (stage === 'startup' && d.serviceStartup && !d.serviceAuthorized)
    return '服务启动许可不能越过配置许可。'
  return ''
}
