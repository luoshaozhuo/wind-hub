import { resource } from './resource'
import type { Page } from './pages'
export const stages = {
  sample: '采集',
  compute: '中间量',
  output: 'EM 提交',
  dispatch: '实际发送',
  feedback: '设备反馈',
}
export type Stage = keyof typeof stages
export type Evidence = {
  farm_id: string
  device_id: string
  instance_id: string
  stage: Stage
  source_ns: string | null
  received_ns: string
  seq: string
  clock_source: string
  sync_quality: string
  resolution_ns: string
  config_hash: string
  cycle_id: string
  request_id: string
  command_id: string
  trial_id: string
  round_no: number
  signal_id: string
  unit: string
  quality: string
  value: number | null
  evidence_id: string
}
type Gap = { from_ns: string; to_ns: string; reason: string }
type TracePage = Page<Evidence> & { gaps: Gap[]; complete: boolean }
export async function trace(
  farm_id: string,
  device: string,
  start: number,
  end: number,
  signal: AbortSignal,
  trial?: string,
) {
  const query = new URLSearchParams({
    farm_id,
    device_ids: device,
    from: new Date(start).toISOString(),
    to: new Date(end).toISOString(),
    page_size: '500',
  })
  if (trial) query.set('trial_id', trial)
  const records = new Map<string, Evidence>()
  const gaps = new Map<string, Gap>()
  let snapshot = ''
  const cursors = new Set<string>()
  for (;;) {
    const page = await resource<TracePage>(`control/history?${query}`, undefined, signal)
    if (!page.snapshot || (snapshot && snapshot !== page.snapshot))
      throw Error('时序快照变化，请重新查询。')
    snapshot = page.snapshot
    for (const row of page.items) {
      if (
        row.farm_id !== farm_id ||
        (trial && row.trial_id !== trial) ||
        row.device_id !== device ||
        !row.evidence_id ||
        records.has(row.evidence_id) ||
        !Object.prototype.hasOwnProperty.call(stages, row.stage)
      )
        throw Error('证据重复或范围不匹配。')
      records.set(row.evidence_id, row)
    }
    for (const gap of page.gaps) gaps.set(JSON.stringify(gap), gap)
    if (!page.next_cursor)
      return {
        records: [...records.values()],
        gaps: [...gaps.values()],
        complete: page.complete && (!Number.isInteger(page.total) || records.size === page.total),
        start,
        end,
      }
    if (cursors.has(page.next_cursor) || records.size >= 50000)
      throw Error('分页重复或数据过密，请缩短查询时段。')
    cursors.add(page.next_cursor)
    query.set('cursor', page.next_cursor)
  }
}
// 纳秒原值只用整数相减，转换成横坐标时才取相对毫秒。
export function lanesFor(records: Evidence[], start: number) {
  const base = BigInt(start) * 1000000n
  return (Object.keys(stages) as Stage[]).flatMap((stage) => {
    const groups = new Map<string, Evidence[]>()
    for (const row of records.filter((r) => r.stage === stage)) {
      const key = JSON.stringify([row.signal_id, row.unit])
      if (!groups.has(key)) groups.set(key, [])
      groups.get(key)!.push(row)
    }
    const lanes = [...groups.values()].map((rows) => {
      const points = rows.flatMap((row) =>
        row.source_ns != null &&
        /^\d+$/.test(row.source_ns) &&
        row.value !== null &&
        Number.isFinite(row.value)
          ? [{ at: Number(BigInt(row.source_ns) - base) / 1e6, value: row.value, row }]
          : [],
      )
      return {
        name: stages[stage] + ' · ' + rows[0].signal_id,
        unit: rows[0].unit,
        points,
        missing: rows.length - points.length,
      }
    })
    return lanes.length ? lanes : [{ name: stages[stage], unit: '', points: [], missing: 0 }]
  })
}
