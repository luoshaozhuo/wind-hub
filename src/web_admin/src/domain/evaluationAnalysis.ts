import type { Summary } from '../api/evaluations'

export type Interval = { start: number; end: number }
export function breakdown(items: Summary[]) {
  let pass = 0,
    fail = 0,
    incomplete = 0
  for (const item of items) {
    switch (item.effective_verdict) {
      case 'PASS':
        pass++
        break
      case 'FAIL':
        fail++
        break
      case 'INCOMPLETE':
        incomplete++
        break
    }
  }
  return {
    total: items.length,
    pass,
    fail,
    incomplete,
    rate: pass + fail ? ((pass * 100) / (pass + fail)).toFixed(1) + '%' : '—',
  }
}
export function timeBuckets(items: Summary[], range: Interval, ids: string[], count = 12) {
  const span = range.end - range.start
  const boundary = (i: number) => range.start + Math.ceil((i * span) / count)
  const buckets = Array.from({ length: count }, (_, i) => ({
    start: boundary(i),
    end: boundary(i + 1),
    items: [] as Summary[],
    byId: new Map<string, Summary[]>(),
  }))
  for (const row of items) {
    const t = Date.parse(row.window.start)
    if (!(t >= range.start && t < range.end)) continue
    const b = buckets[Math.floor(((t - range.start) * count) / span)]
    b.items.push(row)
    const rows = b.byId.get(row.target_id) ?? []
    rows.push(row)
    b.byId.set(row.target_id, rows)
  }
  return buckets.map((b) => ({
    start: b.start,
    end: b.end,
    ...breakdown(b.items),
    cells: ids.map((id) => breakdown(b.byId.get(id) ?? [])),
  }))
}

const labels: Record<string, string> = {
  direction: '阶跃方向',
  amplitude: '阶跃幅度',
  delay_s: '响应延迟',
  rise_time_s: '上升时间',
  settling_time_s: '稳定时间',
  rate: '调节速率',
  overshoot: '超调率',
  steady_error: '稳态误差',
  oscillations: '振荡次数',
  resolution_limited: '分辨率受限',
  wind_mean: '平均风速',
  turbulence: '湍流强度',
  wind_trend: '风速趋势',
  coverage: '覆盖率',
  valid_ms: '有效时长',
  eligible_ms: '应评时长',
  missing_ms: '缺失时长',
  compliant_ms: '合规时长',
  violation_energy_kwh: '违规电量',
  exempt_ms: '豁免时长',
  excluded_ms: '排除时长',
  duration_s: '违规时长',
  actual_energy_kwh: '实际电量',
  positive_deviation_kwh: '正偏差电量',
  negative_deviation_kwh: '负偏差电量',
  above_band_kwh: '超上限电量',
  below_band_kwh: '低于下限电量',
  assessed_energy_kwh: '考核电量',
}
export const metricName = (key: string) => labels[key] ?? key
export function duration(row: Summary) {
  const ms = Date.parse(row.window.end) - Date.parse(row.window.start)
  if (row.ongoing) return '进行中'
  if (!Number.isFinite(ms) || ms < 0) return '—'
  return ms < 60000
    ? ms / 1000 + ' s'
    : Math.floor(ms / 60000) + ' 分 ' + (ms % 60000) / 1000 + ' 秒'
}
export function keyMetric(r: Summary) {
  const m =
    ['delay_s', '响应延迟', 'duration_s', 'assessed_energy_kwh', 'coverage']
      .map((k) => r.metrics.find((x) => x.name === k))
      .find(Boolean) ??
    r.metrics.find((x) => x.verdict === 'FAIL') ??
    r.metrics[0]
  return m
    ? metricName(m.name) +
        ' ' +
        (m.value == null ? '—' : Number(m.value.toPrecision(6)) + ' ' + m.unit)
    : '—'
}
export function deviceCards(items: Summary[], ids: string[]) {
  const groups = new Map<string, Summary[]>()
  for (const r of items) {
    const list = groups.get(r.target_id) ?? []
    list.push(r)
    groups.set(r.target_id, list)
  }
  return ids
    .map((device) => {
      const rows = groups.get(device) ?? []
      const delays = rows.flatMap((r) =>
        r.metrics
          .filter(
            (m) =>
              ['delay_s', '响应延迟'].includes(m.name) &&
              m.unit === 's' &&
              m.quality.toLowerCase() === 'good' &&
              m.value != null,
          )
          .map((m) => m.value!),
      )
      const peak = delays.reduce((a, b) => Math.max(a, b), -Infinity)
      return {
        device,
        ...breakdown(rows),
        highlight: delays.length
          ? '最大延迟 ' + Number(peak.toPrecision(5)) + ' s'
          : '有效样本 ' + rows.reduce((n, r) => n + Number(r.sample_count), 0).toLocaleString(),
      }
    })
    .sort(
      (a, b) => b.fail - a.fail || b.incomplete - a.incomplete || a.device.localeCompare(b.device),
    )
}

interface Condition {
  predicate?: {
    variable: string
    comparison: string
    threshold: { number?: number; text?: string; flag?: boolean; unit?: string }
  }
  group?: { mode: string; terms: Condition[] }
}
export function conditionText(condition: Condition): string {
  const p = condition?.predicate
  if (p?.threshold) {
    const op =
      ({ LE: '≤', LT: '<', GE: '≥', GT: '>', EQ: '=', NE: '≠' } as Record<string, string>)[
        p.comparison.toUpperCase()
      ] ?? p.comparison
    const t = p.threshold
    return [metricName(p.variable), op, t.number ?? t.text ?? t.flag ?? '—', t.unit]
      .join(' ')
      .trim()
  }
  const g = condition?.group
  if (!g?.terms?.length) return ''
  const mode =
    ({ all: '全部满足', any: '任一满足' } as Record<string, string>)[g.mode.toLowerCase()] ?? g.mode
  return mode + '（' + g.terms.map(conditionText).join('，') + '）'
}

export interface Asset {
  id: string
  name: string
  type: string
  group: string
}
export function fleetGroups(inventory: Asset[], targets: string[], events: Summary[]) {
  const known = new Set(inventory.map((d) => d.id))
  const enabled = new Set(targets)
  const groups = new Map<string, Asset[]>()
  const records = new Map<string, Summary[]>()
  for (const d of [
    ...inventory,
    ...targets
      .filter((id) => !known.has(id))
      .map((id) => ({ id, name: id, type: 'unknown', group: '' })),
  ]) {
    const key = d.group ? 'group:' + d.group : 'type:' + d.type
    const list = groups.get(key) ?? []
    list.push(d)
    groups.set(key, list)
  }
  for (const e of events) {
    const list = records.get(e.target_id) ?? []
    list.push(e)
    records.set(e.target_id, list)
  }
  return Array.from(groups, ([key, assets]) => {
    const registered = assets.filter((d) => enabled.has(d.id))
    const items = registered.flatMap((d) => records.get(d.id) ?? [])
    return {
      key,
      assets,
      registered,
      ...breakdown(items),
      reporting: registered.filter((d) => records.has(d.id)).length,
    }
  }).sort((a, b) => b.registered.length - a.registered.length || b.assets.length - a.assets.length)
}

export function recentRange(months: number, end = new Date()): [Date, Date] {
  const start = new Date(end)
  if (!months) start.setDate(end.getDate() - 7)
  else {
    start.setDate(1)
    start.setMonth(end.getMonth() - months)
    const last = new Date(start.getFullYear(), start.getMonth() + 1, 0).getDate()
    start.setDate(Math.min(last, end.getDate()))
  }
  return [start, end]
}

/** 事件范围及工具提示始终携带年份，跨年同月同日不能显示成同一时刻。 */
export function evaluationStamp(t: number | string) {
  return new Date(t).toLocaleString('sv-SE')
}
