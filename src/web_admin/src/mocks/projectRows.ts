import { http, HttpResponse } from 'msw'
import { authorize, failure, sessionHeaders } from './authorization'
import { allowed, dictionaries } from '../native-config/catalog'
import { getTable, valueText, type Snapshot } from '../native-config/database'
import type { TableFilters, TableSort } from '../domain/tableControls'

export function rowHandlers(current: () => Promise<Snapshot | { bytes: string }>) {
  return ['dictionary', 'resources'].map((group) =>
    http.get('*/api/v1/project/' + group + '/:kind', async ({ request, params }) => {
      const kind = String(params.kind)
      if (!allowed(kind)) return
      const denied = authorize(request, ['管理员'])
      if (denied) return denied
      if (dictionaries.some((k) => k === kind) !== (group === 'dictionary'))
        return failure('配置类别不匹配。')
      const file = await current()
      if (typeof file.bytes === 'string') return failure('需要正式配置库。')
      const db = file as Snapshot
      const url = new URL(request.url),
        q = url.searchParams
      const farm = q.get('farm_id') ?? ''
      if (farm && !db.farms.some((f) => f.id === farm)) return failure('风场不可用。', 404)
      if (q.get('base_digest') !== db.hash)
        return failure('工作库已变化，请刷新。', 409, 'SNAPSHOT_CONFLICT')
      const size = Number(q.get('page_size') ?? 40)
      if (!Number.isInteger(size) || size < 1 || size > 100) return failure('分页大小无效。')
      const cursor = q.get('cursor')
      q.delete('cursor')
      q.sort()
      const bytes = new TextEncoder().encode(
        JSON.stringify([sessionHeaders()['X-CSRF-Token'], url.href]),
      )
      const signature = Array.from(
        new Uint8Array(await crypto.subtle.digest('SHA-256', bytes)),
        (b) => b.toString(16).padStart(2, '0'),
      ).join('')
      const page = cursor === null ? 1 : Number(cursor.split('.')[1])
      if (
        cursor !== null &&
        (!Number.isSafeInteger(page) || page < 2 || cursor !== signature + '.' + page)
      )
        return failure('分页范围已变化。', 409, 'SNAPSHOT_CONFLICT')
      try {
        const filters = JSON.parse(q.get('filters') ?? '{}') as TableFilters
        if (
          !filters ||
          Array.isArray(filters) ||
          typeof filters !== 'object' ||
          Object.values(filters).some(
            (v) => !Array.isArray(v) || v.some((s) => typeof s !== 'string'),
          )
        )
          return failure('筛选项无效。')
        const order = q.get('order')
        if (order !== null && order !== 'ascending' && order !== 'descending')
          return failure('排序方向无效。')
        const sort: TableSort | undefined = order ? { prop: q.get('sort') ?? '', order } : undefined
        const { data, columns, total, scoped } = await getTable(
          db,
          kind,
          farm,
          q.get('search') ?? '',
          page,
          size,
          { filters, sort },
        )
        if (
          [...Object.keys(filters), ...(sort ? [sort.prop] : [])].some(
            (k) => !columns.some((c) => c.name === k),
          )
        )
          return failure('未登记的列。')
        const items = data.map((row) =>
          Object.fromEntries(
            Object.entries(row).map(([k, v]) => [k, v instanceof Uint8Array ? valueText(v) : v]),
          ),
        )
        return HttpResponse.json({
          base_digest: db.hash,
          columns,
          items,
          total,
          scoped,
          next_cursor: page * size < total ? signature + '.' + (page + 1) : null,
        })
      } catch (e) {
        return failure(e instanceof Error ? e.message : '读取配置失败。')
      }
    }),
  )
}
