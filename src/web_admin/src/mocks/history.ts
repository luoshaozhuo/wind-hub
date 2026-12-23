import { eventSamples, windows } from './evaluationDemo'
import { http, HttpResponse } from 'msw'
import { accountRoles } from '../domain/admin'
import { mockHistoryExport, mockHistoryPreview, type HistoryFilter } from '../domain/historyData'
import { historyCsv } from '../utils/historyCsv'
import { authorize, once, failure, sessionHeaders } from './authorization'
import { nativeDraft } from '../native-config/store'
type Scope = {
  farm_id: string
  device_ids: string[]
  point_ids: string[]
  from: string
  to: string
}
const root = '*/api/v1/'
const owner = () => sessionHeaders()['X-CSRF-Token']
async function sha(bytes: Uint8Array<ArrayBuffer>) {
  return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', bytes)), (v) =>
    v.toString(16).padStart(2, '0'),
  ).join('')
}
function filterOf(scope: Scope): HistoryFilter {
  return {
    farm: scope.farm_id,
    deviceId: scope.device_ids[0],
    deviceIds: scope.device_ids,
    pointIds: scope.point_ids,
    startTime: scope.from,
    endTime: scope.to,
  }
}
const version = (filter: HistoryFilter, level = 'business') =>
  sha(new TextEncoder().encode(JSON.stringify([owner(), nativeDraft.value?.hash, level, filter])))
export function historyResources(available: (farm: string) => Promise<boolean>) {
  const files = new Map<
    string,
    {
      owner: string
      expires: number
      bytes: Uint8Array<ArrayBuffer>
      report: {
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
    }
  >()
  function purge() {
    for (const [id, item] of files)
      if (item.owner !== owner() || item.expires <= Date.now()) files.delete(id)
  }
  return [
    http.get(root + 'samples', async ({ request }) => {
      const denied = authorize(request, accountRoles)
      if (denied) return denied
      try {
        const q = new URL(request.url).searchParams
        const farm_id = q.get('farm_id') ?? ''
        const filter = filterOf({
          farm_id,
          device_ids: q.getAll('device_ids'),
          point_ids: q.getAll('point_ids'),
          from: q.get('from') ?? '',
          to: q.get('to') ?? '',
        })
        const allowed = await available(farm_id)
        const result =
          (allowed &&
            eventSamples(
              filter,
              windows.get([filter.deviceId, filter.startTime, filter.endTime].join('/')) ?? -1,
            )) ||
          mockHistoryPreview(filter, allowed)
        const level = q.get('data_level') ?? 'business'
        if (!['raw', 'protocol', 'business'].includes(level)) return failure('等级无效。')
        if (level === 'raw')
          for (const group of result.series) {
            group.unit = 'HEX'
            for (const row of group.rows)
              row.value = Math.round(Number(row.value) * 100)
                .toString(16)
                .toUpperCase()
                .padStart(8, '0')
          }
        const snapshot = await version(filter, level),
          size = Number(q.get('page_size') ?? 100)
        if (!Number.isInteger(size) || size < 1 || size > 500) return failure('分页大小无效。')
        const cursor = q.get('cursor')
        const offset = cursor ? Number(cursor.split('.')[2]) : 0
        const token = (i: number) => [snapshot, size, i].join('.')
        if (
          cursor !== null &&
          (!Number.isSafeInteger(offset) || offset <= 0 || cursor !== token(offset))
        )
          return failure('样本范围已变化。', 409, 'CONFLICT')
        const groups = []
        let current = 0,
          remaining = size
        for (const series of result.series) {
          const start = Math.max(0, offset - current)
          const rows = series.rows.slice(start, start + remaining)
          if (rows.length || !series.rows.length)
            groups.push({ ...series, rows, complete: start + rows.length === series.rows.length })
          current += series.rows.length
          remaining -= rows.length
        }
        const complete = offset + size >= current
        return HttpResponse.json({
          farm_id,
          snapshot,
          groups,
          complete,
          total: result.rowCount,
          next_cursor: complete ? null : token(offset + size),
        })
      } catch (e) {
        return failure(String(e))
      }
    }),
    http.post(root + 'exports', ({ request }) =>
      once(
        request,
        async () => {
          try {
            const input = (await request.json()) as Scope & {
              kind: string
              format: string
              snapshot: string
            }
            if (input.kind !== 'history' || input.format !== 'csv') return failure('导出类型无效。')
            const filter = filterOf(input)
            const snapshot = await version(filter)
            if (snapshot !== input.snapshot) return failure('样本已变化。', 409, 'CONFLICT')
            const result = mockHistoryExport(filter, undefined, await available(filter.farm))
            const bytes = new TextEncoder().encode(historyCsv(result))
            const id = crypto.randomUUID(),
              expires = Date.now() + 60000
            const report = {
              id,
              farm_id: filter.farm,
              snapshot,
              state: 'completed',
              file_id: id,
              expires_at: new Date(expires).toISOString(),
              sha256: await sha(bytes),
              size_bytes: bytes.length,
              count: result.rowCount,
            }
            purge()
            if (files.size >= 8) return failure('导出暂存已满，请稍后重试。', 429)
            if ((await version(filter)) !== snapshot) return failure('样本范围已变化。', 409)
            files.set(id, { report, owner: owner(), expires, bytes })
            return HttpResponse.json({ id }, { status: 201 })
          } catch (e) {
            return failure(String(e))
          }
        },
        accountRoles,
      ),
    ),
    ...['exports', 'files'].map((kind) =>
      http.get(root + kind + '/:id', ({ request, params }) => {
        purge()
        const file = files.get(String(params.id))
        if (!file && kind === 'files') return
        const denied = authorize(request, accountRoles)
        if (denied) return denied
        if (!file || file.report.farm_id !== new URL(request.url).searchParams.get('farm_id'))
          return failure('导出已失效。', 404)
        if (kind === 'exports') return HttpResponse.json(file.report)
        return new HttpResponse(file.bytes, {
          headers: {
            'Content-Type': 'text/csv;charset=utf-8',
            'Cache-Control': 'private, no-store',
          },
        })
      }),
    ),
  ]
}
