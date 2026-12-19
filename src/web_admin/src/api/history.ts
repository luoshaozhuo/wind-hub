import { resource } from './resource'
import { API_BASE } from './client'
import type { HistoryFilter, HistorySeries, HistoryPreview } from '../domain/historyData'

export function scopeOfHistory(filter: HistoryFilter) {
  return {
    farm_id: filter.farm,
    device_ids: filter.deviceIds ?? [filter.deviceId],
    point_ids: filter.pointIds,
    from: filter.startTime,
    to: filter.endTime,
  }
}
type Group = HistorySeries & { complete: boolean }
type SamplePage = {
  snapshot: string
  farm_id: string
  groups: Group[]
  next_cursor: string | null
  complete: boolean
  total: number | null
}
export type HistoryResult = HistoryPreview & { snapshot: string; complete: boolean; exact: boolean }
export async function queryHistory(
  filter: HistoryFilter,
  signal: AbortSignal,
): Promise<HistoryResult> {
  const scope = scopeOfHistory(filter)
  const query = new URLSearchParams({
    farm_id: scope.farm_id,
    from: scope.from,
    to: scope.to,
    page_size: '500',
  })
  for (const id of scope.device_ids) query.append('device_ids', id)
  for (const id of scope.point_ids) query.append('point_ids', id)
  const groups = new Map<string, Group>()
  const cursors = new Set<string>()
  let version = '',
    total: number | null = null,
    complete: boolean,
    shown = 0,
    first = Infinity,
    last = -Infinity
  for (;;) {
    const page = await resource<SamplePage>(`samples?${query}`, undefined, signal)
    if (
      !page.snapshot ||
      page.farm_id !== filter.farm ||
      !Array.isArray(page.groups) ||
      typeof page.complete !== 'boolean' ||
      (version && (version !== page.snapshot || total !== page.total)) ||
      (page.total !== null && (!Number.isSafeInteger(page.total) || page.total < 0))
    )
      throw Error('历史样本快照已变化，请重新查询。')
    version = page.snapshot
    total = page.total
    let n = 0
    for (const group of page.groups) {
      const { deviceId, pointId, unit } = group
      const key = JSON.stringify([deviceId, pointId])
      const previous = groups.get(key)
      if (
        !scope.device_ids.includes(deviceId) ||
        !scope.point_ids.includes(pointId) ||
        !Array.isArray(group.rows) ||
        typeof group.complete !== 'boolean' ||
        previous?.complete ||
        (previous && previous.unit !== unit)
      )
        throw Error('历史分组与查询范围不符。')
      const rows = previous?.rows ?? []
      for (const row of group.rows) {
        const t = Date.parse(row.time)
        if (
          !(t >= Date.parse(scope.from) && t < Date.parse(scope.to)) ||
          (rows.length && t <= Date.parse(rows[rows.length - 1].time)) ||
          !['GOOD', 'BAD', 'UNCERTAIN', 'NOT_COLLECTED'].includes(row.quality)
        )
          throw Error('样本时间或质量无效。')
        first = Math.min(first, t)
        last = Math.max(last, t)
        rows.push(row)
        n++
      }
      groups.set(key, { deviceId, pointId, unit, rows, complete: group.complete })
    }
    shown += n
    if (n > 500 || shown > 50000 || (total !== null && shown > total))
      throw Error('样本数量超出范围，请缩短时间窗口。')
    const next = page.next_cursor
    if (next === null) {
      complete = page.complete
      break
    }
    if (!next || typeof next !== 'string' || cursors.has(next) || !n || page.complete)
      throw Error('历史分页不完整，请重新查询。')
    cursors.add(next)
    query.set('cursor', next)
  }
  const series = [...groups.values()]
  complete =
    complete &&
    series.every((g) => g.complete) &&
    groups.size === scope.device_ids.length * scope.point_ids.length
  return {
    filter,
    series,
    extent: shown ? { from: first, to: last } : null,
    rowCount: total ?? shown,
    exact: total !== null,
    complete,
    snapshot: version,
  }
}
type Report = {
  id: string
  farm_id: string
  snapshot: string
  state: string
  file_id: string
  expires_at: string
  sha256: string
  size_bytes: number
  count: number
}
export async function exportHistory(result: HistoryResult, signal: AbortSignal) {
  if (!result.complete || !result.exact) throw Error('请先取得完整的历史查询范围。')
  const scope = scopeOfHistory(result.filter)
  const created = await resource<{ id: string }>(
    'exports',
    { ...scope, kind: 'history', format: 'csv', snapshot: result.snapshot },
    signal,
  )
  return downloadExport(created.id, scope.farm_id, result.snapshot, signal, result.rowCount)
}

export async function exportAnalysis(
  farm: string,
  job: string,
  snapshot: string,
  signal: AbortSignal,
) {
  const created = await resource<{ id: string }>(
    'exports',
    { farm_id: farm, job_id: job, kind: 'analysis', format: 'xlsx', snapshot },
    signal,
  )
  return downloadExport(created.id, farm, snapshot, signal)
}

async function downloadExport(
  id: string,
  farm: string,
  snapshot: string,
  signal: AbortSignal,
  rowCount?: number,
) {
  const analysis = rowCount === undefined
  if (!id) throw Error('缺少导出任务编号。')
  let report: Report
  const timeout = AbortSignal.any([signal, AbortSignal.timeout(120000)])
  for (;;) {
    report = await resource<Report>(
      `exports/${encodeURIComponent(id)}?farm_id=${encodeURIComponent(farm)}`,
      undefined,
      timeout,
    )
    if (report.id !== id || report.farm_id !== farm || report.snapshot !== snapshot)
      throw Error('导出范围不一致。')
    if (report.state === 'completed') break
    if (!['pending', 'running', 'accepted'].includes(report.state))
      throw Error('导出未完成，请重新查询。')
    await new Promise((resolve) => setTimeout(resolve, 500))
  }
  if (
    (!analysis && report.count !== rowCount) ||
    !report.file_id ||
    !(Date.parse(report.expires_at) > Date.now())
  )
    throw Error('文件已过期或样本数量不匹配。')
  const response = await fetch(
    API_BASE +
      '/api/v1/files/' +
      encodeURIComponent(report.file_id) +
      '?farm_id=' +
      encodeURIComponent(farm),
    { credentials: 'include', redirect: 'error', cache: 'no-store', signal: timeout },
  )
  const mime = analysis
    ? 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    : 'text/csv'
  if (!response.ok || !response.headers.get('content-type')?.startsWith(mime))
    throw Error('下载不可用。')
  const blob = await response.blob()
  const digest = Array.from(
    new Uint8Array(await crypto.subtle.digest('SHA-256', await blob.arrayBuffer())),
    (v) => v.toString(16).padStart(2, '0'),
  ).join('')
  if (blob.size !== report.size_bytes || !blob.size || digest !== report.sha256)
    throw Error('文件长度或摘要不一致。')
  timeout.throwIfAborted()
  const link = document.createElement('a')
  link.href = URL.createObjectURL(blob)
  link.download = analysis
    ? 'wind-hub-analysis-' + id + '.xlsx'
    : 'wind-hub-history-' + farm + '.csv'
  link.click()
  setTimeout(() => URL.revokeObjectURL(link.href), 1000)
}
