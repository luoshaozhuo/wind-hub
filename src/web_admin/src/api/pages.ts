import { resource } from './resource'

export type Page<T> = {
  items: T[]
  total: number | null
  snapshot: string
  next_cursor: string | null
}
/** 用于需要全量本地筛选的管理列表。跨快照拒绝拼接。 */
export async function readAll<T>(
  path: import('./resource').ResourcePath | `${import('./resource').ResourcePath}?${string}`,
  signal: AbortSignal,
  size = 500,
) {
  const rows: T[] = []
  const seen = new Set<string>()
  let snapshot: string | undefined
  let cursor = ''
  do {
    const query = new URLSearchParams({ page_size: String(size) })
    if (cursor) query.set('cursor', cursor)
    const page: Page<T> = await resource(
      path.includes('?')
        ? (`${path}&${query}` as `${import('./resource').ResourcePath}?${string}`)
        : `${path}?${query}`,
      undefined,
      signal,
    )
    if (!page.snapshot || (snapshot && snapshot !== page.snapshot) || !Array.isArray(page.items))
      throw Error('列表版本已变化，请刷新。')
    snapshot = page.snapshot
    rows.push(...page.items)
    cursor = page.next_cursor ?? ''
    if (seen.has(cursor) || (!cursor && page.total !== null && page.total !== rows.length))
      throw Error('分页结果不完整。')
    seen.add(cursor)
  } while (cursor)
  return rows
}
