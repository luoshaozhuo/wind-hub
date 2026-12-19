import { resource } from './resource'
import { dictionaries, type Table } from '../native-config/catalog'
import type { TableView } from '../domain/tableControls'
import type { Column, Row } from '../native-config/database'
type Result = {
  base_digest: string
  items: Row[]
  columns: Column[]
  scoped: boolean
  total: number
  next_cursor: string | null
}
export function projectRowReader() {
  let previous = ''
  const cursors: string[] = []
  let total: number | undefined
  return async (
    digest: string,
    kind: Table,
    farm: string,
    term: string,
    page: number,
    size: number,
    view: TableView,
    signal: AbortSignal,
  ) => {
    if (
      !Number.isSafeInteger(page) ||
      page < 1 ||
      !Number.isInteger(size) ||
      size < 1 ||
      size > 100
    )
      throw Error('配置分页参数无效。')
    const path =
      `${dictionaries.some((k) => k === kind) ? 'project/dictionary/' : 'project/resources/'}${kind}` as const
    const q = new URLSearchParams({ base_digest: digest, page_size: String(size) })
    if (farm) q.set('farm_id', farm)
    if (term.trim()) q.set('search', term.trim())
    if (view.sort?.order) {
      q.set('sort', view.sort.prop)
      q.set('order', view.sort.order)
    }
    if (view.filters && Object.keys(view.filters).length)
      q.set('filters', JSON.stringify(view.filters))
    const signature = path + '?' + q
    if (signature !== previous) {
      cursors.length = 0
      total = undefined
      previous = signature
    }
    let current = Math.min(page, cursors.length + 1)
    for (;;) {
      if (current > 1) q.set('cursor', cursors[current - 2]!)
      const result = await resource<Result>(`${path}?${q}`, undefined, signal)
      signal.throwIfAborted()
      if (
        previous !== signature ||
        result.base_digest !== digest ||
        !Array.isArray(result.columns) ||
        !Array.isArray(result.items) ||
        !Number.isSafeInteger(result.total) ||
        result.total < 0 ||
        typeof result.scoped !== 'boolean' ||
        (total !== undefined && result.total !== total) ||
        result.items.length !== Math.min(size, result.total - (current - 1) * size)
      )
        throw Error('配置分页与当前工作库不匹配，请重新读取。')
      const next = result.next_cursor
      if (current * size < result.total) {
        if (
          typeof next !== 'string' ||
          !next.trim() ||
          cursors.some((value, index) => index < current - 1 && value === next)
        )
          throw Error('配置游标无效。')
        if (next !== cursors[current - 1]) cursors.splice(current - 1, Infinity, next)
      } else if (next !== null) throw Error('配置末页游标无效。')
      total = result.total
      if (current === page || !result.next_cursor) {
        const binary = result.columns.filter((c) => c.type === 'BLOB')
        for (const row of result.items)
          for (const { name } of binary) {
            const value = row[name]
            if (value == null) continue
            if (typeof value !== 'string' || !/^(?:[a-f0-9]{2})*$/i.test(value))
              throw Error('二进制字段格式无效。')
            row[name] = Uint8Array.from(value.match(/../g) ?? [], (v) => parseInt(v, 16))
          }
        return { ...result, data: current === page ? result.items : [] }
      }
      current++
    }
  }
}
