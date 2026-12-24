import { resource } from './resource'
import type { Page } from './pages'
import type { Evidence } from './controlHistory'

export const producers = {
  collector_timing: 'Collector',
  sink_timing: 'Sink',
  em_timing: 'EM',
  commander_timing: 'Commander',
  gateway_timing: 'Gateway',
  generator_timing: '物理模型',
}
export type Timing = Omit<Evidence, 'stage' | 'value'> & {
  stage: keyof typeof producers
  value: string
}
export type Entry = Timing & { info: Record<string, unknown> }
export type Scope = { farm: string; device: string; start: number; end: number }
export type Filter = Partial<
  Record<'cycle_id' | 'command_id' | 'request_id' | 'signal_id' | 'stage', string>
>
type Chunk = Page<Timing> & { gaps: { reason: string }[] }
export const labels: Record<string, string> = {
  callback_ns: '订阅或监听回调',
  T01: '设备源时刻',
  T02: '开始读取',
  T03: '完成读取',
  T04: '转换完成',
  T05: '提交发布',
  T06: '实时消息到达',
  T07: '校验完成',
  T08: 'Redis 写入',
  T09: '写入响应',
  T10: 'EM 发起读取',
  T11: 'EM 收到数据',
  T12: '更新设备状态',
  T13: '锁定计算输入',
  T14: '目标计算开始',
  T15: '目标计算结束',
  T16: '分配开始',
  T17: '分配完成',
  T18: '提交 Commander',
  T19: '收到指令',
  T20: '接纳指令',
  T21: '出队执行',
  T22: '向网关发出',
  T23: '收到网关响应',
  T24: '命令终态',
  T25: '独立反馈',
  G01: '网关收到',
  G02: '网关校验',
  G03: '模型收到',
  G04: '模型应用',
}
export function decodeTiming(row: Timing, scope: Scope, filter: Filter): Entry {
  if (
    row.farm_id !== scope.farm ||
    row.device_id !== scope.device ||
    !row.evidence_id ||
    !Object.prototype.hasOwnProperty.call(producers, row.stage) ||
    row.unit !== 'json' ||
    !row.source_ns ||
    !/^\d+$/.test(row.source_ns) ||
    BigInt(row.source_ns) < BigInt(scope.start) * 1000000n ||
    BigInt(row.source_ns) >= BigInt(scope.end) * 1000000n ||
    Object.entries(filter).some(([k, v]) => row[k as keyof Timing] !== v)
  )
    throw Error('追溯范围或证据身份不一致。')
  const info = JSON.parse(row.value)
  if (!info || typeof info !== 'object' || Array.isArray(info)) throw Error('时序记录格式无效。')
  return { ...row, info }
}
export async function readTiming(scope: Scope, filter: Filter, signal: AbortSignal) {
  if (!(scope.end > scope.start && scope.end - scope.start <= 600000))
    throw Error('请选取十分钟以内的窗口。')
  const q = new URLSearchParams({
    farm_id: scope.farm,
    device_ids: scope.device,
    from: new Date(scope.start).toISOString(),
    to: new Date(scope.end).toISOString(),
    timing_only: 'true',
    page_size: '500',
    ...filter,
  })
  const rows: Entry[] = []
  const seen = new Set<string>(),
    cursors = new Set<string>(),
    gaps = new Set<string>()
  let version = ''
  for (let i = 0; i < 40; i++) {
    const page = await resource<Chunk>(`control/history?${q}`, undefined, signal)
    if (!page.snapshot || (version && page.snapshot !== version))
      throw Error('追溯快照已变化，请重新查询。')
    version = page.snapshot
    for (const item of page.items) {
      if (seen.has(item.evidence_id)) throw Error('追溯证据重复。')
      rows.push(decodeTiming(item, scope, filter))
      seen.add(item.evidence_id)
    }
    for (const gap of page.gaps) gaps.add(gap.reason)
    if (!page.next_cursor) return { rows, gaps: [...gaps] }
    if (cursors.has(page.next_cursor) || !page.items.length) throw Error('追溯分页没有推进。')
    cursors.add(page.next_cursor)
    q.set('cursor', page.next_cursor)
  }
  throw Error('追溯记录过密，请缩短时段或指定身份。')
}
export function metrics(rows: Entry[]) {
  const groups = new Map<string, number[]>()
  for (const row of rows) {
    const ns = row.info.duration_ns
    if (typeof ns !== 'number' || !Number.isSafeInteger(ns) || ns < 0) continue
    const k = producers[row.stage] + ' · ' + row.signal_id
    if (!groups.has(k)) groups.set(k, [])
    groups.get(k)!.push(ns / 1e6)
  }
  return [...groups].map(([name, v]) => {
    v.sort((a, b) => a - b)
    const percentile = (p: number) => v[Math.ceil(p * v.length) - 1].toFixed(3)
    return {
      name,
      count: v.length,
      avg: (v.reduce((a, b) => a + b, 0) / v.length).toFixed(3),
      median: percentile(0.5),
      p95: percentile(0.95),
      p99: percentile(0.99),
      max: percentile(1),
    }
  })
}
export function nodes(rows: Entry[]) {
  return rows
    .flatMap((r) =>
      Object.entries(r.info).flatMap(([key, value]) =>
        Object.prototype.hasOwnProperty.call(labels, key) &&
        typeof value === 'string' &&
        /^\d+$/.test(value)
          ? [{ key, at: value, r }]
          : [],
      ),
    )
    .sort((a, b) => a.at.length - b.at.length || a.at.localeCompare(b.at))
}
export async function followCommand(scope: Scope, id: string, signal: AbortSignal) {
  const found = new Map<string, Entry>(),
    gaps = new Set<string>()
  let budget = 32
  async function read(device: string, filter: Filter, accept: (r: Entry) => boolean = () => true) {
    if (--budget < 0) throw Error('关联分支过多，请按周期缩小范围。')
    const result = await readTiming({ ...scope, device }, filter, signal)
    const selected = result.rows.filter(accept)
    selected.forEach((r) => found.set(r.evidence_id, r))
    result.gaps.forEach((g) => gaps.add(device + ' · ' + g))
    return selected
  }
  const command = await read(scope.device, { command_id: id })
  const requests = new Set(
    command
      .filter((r) => ['commander_timing', 'em_timing'].includes(r.stage) && r.request_id)
      .map((r) => r.request_id),
  )
  if (requests.size > 1) throw Error('命令请求身份冲突。')
  for (const request_id of requests) {
    if (command.some((r) => r.signal_id === 'external_submit' && r.stage === 'gateway_timing'))
      continue
    const binding = command.filter((r) => r.stage === 'em_timing' && r.signal_id === 'binding')
    if (binding.length !== 1) {
      gaps.add('缺少唯一子命令回执关联')
      continue
    }
    const submitted = (
      await read(scope.device, { request_id, signal_id: 'submit', cycle_id: binding[0].cycle_id })
    ).filter((r) => r.stage === 'em_timing')
    if (
      submitted.some(
        (r) =>
          r.instance_id !== binding[0].instance_id ||
          r.config_hash !== binding[0].config_hash ||
          r.info.channel !== binding[0].info.channel,
      )
    )
      throw Error('子命令关联不一致。')
    if (submitted.length > 1) {
      gaps.add('批次存在多个通道，需按子命令核对')
      continue
    }
    if (!submitted.length) gaps.add('缺少提交请求')
    for (const s of submitted) {
      if (!s.cycle_id) continue
      const allocations = await read(scope.device, {
        cycle_id: s.cycle_id,
        signal_id: 'allocation',
      })
      if (allocations.length !== 1) {
        gaps.add('缺少唯一分配周期')
        continue
      }
      for (const a of allocations) {
        if (
          a.instance_id !== s.instance_id ||
          a.config_hash !== s.config_hash ||
          a.info.channel !== s.info.channel
        )
          throw Error('分配周期代次变化。')
        const control = a.info.control_cycle_id
        if (typeof control !== 'string' || !control) continue
        const targets = await read(scope.farm, {
          cycle_id: control,
          signal_id: 'target',
          stage: 'em_timing',
        })
        if (
          targets.length > 1 ||
          targets.some(
            (t) =>
              t.instance_id !== a.instance_id ||
              t.config_hash !== a.config_hash ||
              t.info.channel !== a.info.channel ||
              !t.info.target_id ||
              t.info.target_id !== a.info.target_id,
          )
        )
          throw Error('目标周期代次不一致。')
        const target = targets[0]
        if (!target || !target.info.T13) {
          gaps.add('缺少目标快照')
          continue
        }
        const snapshots = new Map([[s.cycle_id, a.info.input_snapshot_ns ?? target.info.T13]])
        if (a.info.input_snapshot_ns && a.info.input_snapshot_ns !== target.info.T13)
          snapshots.set(control, target.info.T13)
        const batches = new Set<string>()
        for (const [cycle_id, stamp] of snapshots) {
          for (const device of new Set([scope.device, scope.farm])) {
            const inputs = await read(
              device,
              { cycle_id, signal_id: 'inputs', stage: 'em_timing' },
              (i) =>
                i.instance_id === a.instance_id &&
                i.config_hash === a.config_hash &&
                i.info.channel === a.info.channel &&
                i.info.control_cycle_id === control &&
                i.info.target_id === a.info.target_id &&
                i.info.T13 === stamp,
            )
            if (!inputs.length) gaps.add(device + ' · 缺少输入快照')
            const fragments = new Map<string, Set<number>>()
            for (const i of inputs) {
              const { origin, batch_id: batch, count, part, samples } = i.info
              if (typeof origin !== 'string' || !origin || typeof batch !== 'string' || !batch) {
                gaps.add(device + ' · 缺少来源身份')
                continue
              }
              const key = JSON.stringify([origin, batch])
              const group = JSON.stringify([origin, batch, i.info.T10, count])
              const parts = fragments.get(group) ?? new Set<number>()
              fragments.set(group, parts)
              if (
                typeof count !== 'number' ||
                !Number.isSafeInteger(count) ||
                count < 1 ||
                typeof part !== 'number' ||
                !Number.isSafeInteger(part) ||
                part < 0 ||
                part * 16 >= count ||
                parts.has(part) ||
                !Array.isArray(samples) ||
                samples.length !== Math.min(16, count - 16 * part)
              ) {
                gaps.add(origin + ' · 输入分片异常')
                continue
              }
              parts.add(part)
              if (samples.some((x) => !Array.isArray(x) || !x[1] || !x[2]))
                gaps.add(origin + ' · 样本身份或时标缺失')
              if (!batches.has(key)) {
                batches.add(key)
                const upstream = await read(
                  origin,
                  { cycle_id: batch },
                  (r) => r.stage === 'collector_timing' || r.stage === 'sink_timing',
                )
                const marks = new Set(nodes(upstream).map((n) => n.key))
                const expected = marks.has('callback_ns')
                  ? ['T04', 'T05']
                  : ['T02', 'T03', 'T04', 'T05']
                const missing = [...expected, 'T06', 'T07', 'T08', 'T09'].filter(
                  (k) => !marks.has(k),
                )
                if (missing.length) gaps.add(origin + ' · ' + batch + ' 缺 ' + missing.join('/'))
              }
            }
            for (const [key, parts] of fragments) {
              if (parts.size !== Math.ceil(Number(JSON.parse(key)[3]) / 16))
                gaps.add(device + ' · 输入分片不全')
            }
          }
        }
      }
    }
  }
  const rows = [...found.values()]
  const present = new Set(nodes(rows).map((n) => n.key))
  const multiSource = rows.some(
    (r) =>
      r.signal_id === 'inputs' &&
      !r.info.T01 &&
      Array.isArray(r.info.samples) &&
      new Set(r.info.samples.map((x) => x[2])).size > 1,
  )
  const missing = Object.keys(labels).filter(
    (k) =>
      k !== 'callback_ns' &&
      !(present.has('callback_ns') && ['T02', 'T03'].includes(k)) &&
      !(multiSource && k === 'T01') &&
      !present.has(k),
  )
  return { rows, gaps: [...gaps], missing }
}
