import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { vi } from 'vitest'

export function releaseFixtureBytes() {
  return Uint8Array.from(
    readFileSync(resolve(process.cwd(), 'release-baseline/original_db.sqlite3')),
  )
}
export function serveReleaseFixture() {
  const fetcher = vi.fn(async () => new Response(releaseFixtureBytes()))
  vi.stubGlobal('fetch', fetcher)
  return fetcher
}
