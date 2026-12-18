// @vitest-environment node
import { afterAll, beforeAll, describe, expect, it } from 'vitest'
import { setupServer } from 'msw/node'
import { workbenchHandlers } from '../src/mocks/workbench'
import { findMockUnit } from '../src/mocks/overview'
import { mockState } from '../src/mocks/state'
import type { ConfigurationSnapshot, ConfigUpdateResult } from '../src/domain/projectConfig'

const server = setupServer(...workbenchHandlers)
beforeAll(() => server.listen({ onUnhandledRequest: 'error' }))
afterAll(() => server.close())
function request(operation: string, init?: RequestInit, site = mockState.settings.site_id) {
  return fetch(
    'http://wind-hub-mock.test/api/v1/' +
      (operation === 'data-path' ? '' : 'ui-preview/') +
      'project-config/' +
      site +
      '/' +
      operation,
    init,
  )
}
function status(): Promise<ConfigurationSnapshot> {
  return request('status').then((response) => response.json())
}
const match = (hash: string) => ({ 'If-Match': '"' + hash + '"' })

describe('configuration service management preview', () => {
  it('guards wind farm and configuration identity, exports a SQLite sample, and restores without reloading', async () => {
    const before = await status()
    expect(before.connected).toBe(true)
    expect(before.softwareVersion).toBe('0.1.0')
    expect(before.configHash).toMatch(/^[a-f0-9]{64}$/)
    expect((await request('status', undefined, 'another-site')).status).toBe(409)
    expect((await request('backup', { headers: match('wrong') })).status).toBe(409)
    const response = await request('backup', { headers: match(before.configHash!) })
    expect(response.headers.get('content-type')).toBe('application/x-sqlite3')
    const body = await response.arrayBuffer()
    expect(new TextDecoder().decode(body.slice(0, 16))).toBe('SQLite format 3\0')
    expect(
      (
        await request('restore', {
          method: 'POST',
          headers: match(before.configHash!),
          body: 'wrong',
        })
      ).status,
    ).toBe(400)
    expect(
      (await request('restore', { method: 'POST', headers: match(before.configHash!), body }))
        .status,
    ).toBe(204)
    expect(await status()).toEqual(before)
  })
  it('rejects operations when disconnected and reports each module rather than falsely declaring all updated', async () => {
    const before = await status()
    const service = findMockUnit('configuration')!
    const previous = service.runtime
    try {
      service.runtime = 'stopped'
      expect((await status()).connected).toBe(false)
      const headers = match(before.configHash!)
      expect((await request('backup', { headers })).status).toBe(503)
      expect((await request('restore', { method: 'POST', headers })).status).toBe(503)
      expect((await request('notify', { method: 'POST', headers })).status).toBe(503)
    } finally {
      service.runtime = previous
    }
    const response = await request('notify', { method: 'POST', headers: match(before.configHash!) })
    const rows: ConfigUpdateResult[] = await response.json()
    expect(rows.map((row) => row.id)).toEqual(before.modules.map((module) => module.id))
    expect(rows.some((row) => row.result === 'updated')).toBe(true)
    expect(rows.some((row) => row.result === 'skipped')).toBe(true)
    const after = await status()
    for (const row of rows) {
      const module = after.modules.find((entry) => entry.id === row.id)
      if (row.result === 'updated') expect(module?.configHash).toBe(after.configHash)
      if (row.result === 'skipped') expect(module?.configHash).toBeNull()
    }
  })
})

it('applies data path drafts atomically and publishes the shared hash without reloading modules', async () => {
  const before = await status()
  const hash = before.configHash!
  const getSnapshot = async () => (await request('data-path')).json()
  const initial = await getSnapshot()
  const apply = (changes: unknown, expected = hash) =>
    request('data-path', {
      method: 'POST',
      headers: { ...match(expected), 'Content-Type': 'application/json' },
      body: JSON.stringify({ changes }),
    })
  expect(initial.hash).toBe(hash)
  const edit = { id: 'device1', fields: { port: 1502 } }
  expect((await apply([edit, { id: 'delivery', fields: { sink_id: 'unknown' } }])).status).toBe(400)
  expect(await getSnapshot()).toEqual(initial)
  const updated = await apply([edit])
  expect(updated.status).toBe(200)
  const next = await updated.json()
  expect(next.hash).toMatch(/^[a-f0-9]{64}$/)
  expect(next.hash).not.toBe(hash)
  expect((await status()).configHash).toBe(next.hash)
  expect((await status()).modules).toEqual(before.modules)
  expect((await apply([edit])).status).toBe(409)
  expect((await request('backup', { headers: match(next.hash) })).status).toBe(409)
  expect(await getSnapshot()).toEqual(next)
})
