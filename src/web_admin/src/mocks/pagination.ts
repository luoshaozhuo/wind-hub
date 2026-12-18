import { HttpResponse } from 'msw'
import { failure } from './authorization'
import { useAccountPreview } from '../stores/accountPreview'

export async function paginate<T>(request: Request, rows: T[]) {
  const url = new URL(request.url)
  const q = url.searchParams
  const size = Number(q.get('page_size') ?? 100)
  if (!Number.isInteger(size) || size < 1 || size > 500) return failure('分页大小无效。')
  const cursor = q.get('cursor')
  q.delete('cursor')
  q.sort()
  const bytes = new TextEncoder().encode(
    JSON.stringify([useAccountPreview().current?.id, url.href, rows]),
  )
  const digest = await crypto.subtle.digest('SHA-256', bytes)
  const snapshot = Array.from(new Uint8Array(digest), (v) => v.toString(16).padStart(2, '0')).join(
    '',
  )
  const start = cursor ? Number(cursor.split('.')[1]) : 0
  if (
    cursor !== null &&
    (cursor !== snapshot + '.' + start ||
      !Number.isInteger(start) ||
      start <= 0 ||
      start >= rows.length ||
      start % size !== 0)
  )
    return failure('分页已失效，请从首页刷新。', 409, 'SNAPSHOT_CONFLICT')
  const end = start + size
  return HttpResponse.json({
    items: rows.slice(start, end),
    total: rows.length,
    snapshot,
    next_cursor: end < rows.length ? snapshot + '.' + end : null,
  })
}
