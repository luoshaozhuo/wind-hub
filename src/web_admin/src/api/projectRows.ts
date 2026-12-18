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
  const cursors = new Map<number, string>()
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
    const path =
      (dictionaries.some((k) => k === kind) ? 'project/dictionary/' : 'project/resources/') + kind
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
      cursors.clear()
      previous = signature
    }
    let current = page
    while (current > 1 && !cursors.has(current)) current--
    for (;;) {
      if (current > 1) q.set('cursor', cursors.get(current)!)
      const result = await resource<Result>(path + '?' + q, undefined, signal)
      signal.throwIfAborted()
      if (
        previous !== signature ||
        result.base_digest !== digest ||
        !Array.isArray(result.columns) ||
        !Array.isArray(result.items) ||
        !Number.isSafeInteger(result.total) ||
        result.total < 0 ||
        result.items.length > size
      )
        throw Error('配置分页与当前工作库不匹配，请重新读取。')
      if (result.next_cursor) {
        if (
          result.next_cursor === q.get('cursor') ||
          !result.items.length ||
          current * size >= result.total
        )
          throw Error('配置游标无效。')
        cursors.set(current + 1, result.next_cursor)
      }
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
