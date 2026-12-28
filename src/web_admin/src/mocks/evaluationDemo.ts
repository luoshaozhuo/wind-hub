import type { Snapshot } from '../native-config/database'
import { resourceKind, type Policy } from '../api/policies'
import type { HistoryFilter, HistorySeries } from '../domain/historyData'
import { changePolicies } from './policies'

export const farm = 'demo_hybrid'
export const targets = Array.from({ length: 12 }, (_, i) => 'WTG-' + String(i + 1).padStart(2, '0'))
export const tracking = 'demo-wind-tracking'
export const signals = [
  ['target', 'active_power_setpoint', 'watt'],
  ['actual', 'active_power', 'watt'],
  ['wind', 'wind_speed', 'meter_per_second'],
] as const
export const demoTasks = [
  { id: tracking, targets, delivery: 'wind', signals, rule: 'demo-response' },
  ...(['solar', 'storage'] as const).map((kind, i) => ({
    id: 'demo-' + kind + '-response',
    delivery: kind,
    rule: 'demo-power-response',
    targets: Array.from(
      { length: i ? 2 : 4 },
      (_, j) => (i ? 'BESS-' : 'PV-') + String(j + 1).padStart(2, '0'),
    ),
    signals: [
      ['target', i ? 'pcs_active_power_setpoint' : 'pv_inverter_active_power_setpoint', 'watt'],
      signals[1],
    ] as const,
  })),
]
export const demoDevices = demoTasks.flatMap((task) =>
  task.targets.map((device) => ({ task, device })),
)
export const isDemo = (id: string) => id === farm && import.meta.env.VITE_DEMO_WORKSPACE === '1'

// Only populate the isolated sample workspace on first creation.
export async function withEvaluation(file: Snapshot) {
  const entries: Policy[] = []
  function add(kind: Policy['kind'], id: string, spec: Policy['spec']) {
    entries.push({
      kind,
      id,
      name: id,
      farm_id: farm,
      scope: 'farm',
      object_id: farm,
      revision: 1,
      enabled: true,
      inputs: [],
      from_ms: 1,
      spec,
    })
  }
  add('evaluator', 'demo-ee', {
    configuration_id: 'configuration',
    hostname: 'ee.example.invalid',
    bind_host: '127.0.0.1',
    port: 50062,
    queue_limit: 32,
    result_path: '/tmp/windhub-demo/ee.db',
    storage_id: 'demo_storage',
  })
  add('basis', 'demo-internal', {
    document_key: 'wind-tracking',
    version: '1',
    title: '风机有功响应示例',
    issuer: 'wind-hub',
    category: 'internal',
    region: 'simulation',
    source_ref: 'demo/v1',
  })
  const parameters = (unit: string, fields: Record<string, number>) =>
    Object.entries(fields).map(([name, number]) => ({ name, unit, number }))
  add('rule', 'demo-response', {
    basis_id: 'demo-internal',
    clause_id: '有功阶跃响应',
    algorithm_id: 'tracking',
    algorithm_version: '1',
    parameters: [
      ...parameters('ms', {
        pre_ms: 1000,
        observe_ms: 21000,
        hold_ms: 20000,
        stable_ms: 20000,
        settling_ms: 500,
        tail_ms: 500,
      }),
      ...parameters('watt', {
        step_min: 100000,
        hold_band: 1000,
        noise_band: 1000,
        settling_band: 2000,
      }),
      ...parameters('meter_per_second', { wind_min: 5, wind_max: 15 }),
      ...parameters('1', { ti_max: 0.1 }),
      ...parameters('m/s²', { trend_max: 0.1 }),
    ],
    thresholds: {
      predicate: { variable: 'delay_s', comparison: 'LE', threshold: { number: 5, unit: 's' } },
    },
  })
  add('basis', 'demo-power', {
    document_key: 'power-response',
    version: '1',
    title: '光储有功响应示例',
    issuer: 'wind-hub',
    category: 'internal',
    region: 'simulation',
    source_ref: 'demo/power/v1',
  })
  add('rule', 'demo-power-response', {
    basis_id: 'demo-power',
    clause_id: '有功阶跃响应',
    algorithm_id: 'response',
    algorithm_version: '1',
    parameters: [],
    thresholds: {
      predicate: { variable: 'delay_s', comparison: 'LE', threshold: { number: 5, unit: 's' } },
    },
  })
  for (const task of demoTasks)
    add('evaluation', task.id, {
      service_id: 'demo-ee',
      rule_id: task.rule,
      kafka_delivery_id: 'demo_delivery_' + task.delivery + '_hist',
      start_on_boot: true,
      target_scope: 'device',
      target_ids: task.targets,
      late_ms: 1000,
      period_zone: 'Asia/Shanghai',
      signal_bindings: task.targets.flatMap((device_id) =>
        task.signals.map(([role, business_point_id, unit]) => ({
          role,
          business_point_id,
          unit,
          device_id,
          period_ms: 100,
          max_gap_ms: 300,
        })),
      ),
    })
  return changePolicies(
    file,
    farm,
    entries.map((values) => ({
      kind: resourceKind(values.kind),
      key: { id: values.id },
      action: 'create' as const,
      values,
    })),
  )
}

export const windows = new Map<string, number>()
export function delay(i: number) {
  const unit = i % demoDevices.length
  const round = Math.floor(i / demoDevices.length)
  const phase = round / 9 + unit
  if (i % 23 === 0) return null
  const risk = 0.12 + 0.09 * Math.sin(phase) + (unit === 8 ? 0.23 : (unit % 4) * 0.03)
  const draw = (Math.sin(i * 78.233) * 43758.5453) % 1
  if (Math.abs(draw) < risk) return unit === 8 ? 6.8 : 5.1 + ((unit * 11 + round * 3) % 24) / 10
  return (5 + ((i * 7 + round) % 33)) / 10
}
export function eventSamples(
  filter: HistoryFilter,
  index: number,
): { series: HistorySeries[]; rowCount: number } | undefined {
  const task = demoDevices.find((d) => d.device === filter.deviceId)?.task
  if (!isDemo(filter.farm) || !task || index < 0) return
  const start = Date.parse(filter.startTime)
  const down = index % 2 === 1,
    base = down ? 850 : 500,
    step = down ? -350 : 350
  const available = [
    ...task.signals,
    ['rotor', 'rotor_speed', 'revolution_per_minute'],
    ['generator', 'generator_speed', 'revolution_per_minute'],
    ['angle', 'blade_1_pitch_angle', 'degree'],
    ['reactive', 'reactive_power', 'kilovar'],
    ['frequency', 'grid_frequency', 'hertz'],
  ].filter(
    ([role, id]) =>
      filter.pointIds.includes(id) &&
      (task.id === tracking || !['rotor', 'generator', 'angle'].includes(role)),
  )
  return {
    rowCount: available.length * 820,
    series: available.map(([role, pointId, unit]) => ({
      deviceId: filter.deviceId,
      pointId,
      unit,
      rows: Array.from({ length: 820 }, (_, sample) => {
        const i = sample - 300
        const t = i / 10 - 1,
          dt = t - (delay(index) ?? 1.5)
        const invalid = delay(index) === null && i >= 63 && i < 80
        const target = base + (t >= 0 ? step : 0)
        const actual =
          base +
          (dt < 0 ? 0 : step * (1 - Math.exp(-dt * 1.6) * Math.cos(dt * 1.35))) +
          0.6 * Math.sin(i * 1.2)
        const extra: Record<string, number> = {
          rotor: 9 + actual / 310,
          generator: 920 + actual / 3,
          angle: 7 - actual / 200,
          reactive: 32 + 3 * Math.cos(i / 14),
          frequency: 50 + 0.01 * Math.sin(i / 13),
        }
        return {
          time: new Date(start + sample * 100).toISOString(),
          value: invalid
            ? null
            : role === 'wind'
              ? 9.3 + 0.1 * Math.sin(i / 10)
              : (extra[role] ?? Math.round(1000 * (role === 'target' ? target : actual))),
          quality: invalid ? ('NOT_COLLECTED' as const) : ('GOOD' as const),
        }
      }),
    })),
  }
}
