// @vitest-environment node
import { it, expect, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { setupServer } from 'msw/node'
import { historyResources } from '../src/mocks/history'
import { queryHistory, scopeOfHistory } from '../src/api/history'
import { sessionHeaders } from '../src/mocks/authorization'
import { http, HttpResponse } from 'msw'
vi.mock('../src/native-config/store', () => ({ nativeDraft: { value: { hash: 'working' } } }))
it('joins grouped preview pages and exports original rows only for the confirmed snapshot', async () => {
  setActivePinia(createPinia())
  const server = setupServer(...historyResources(async () => true))
  server.listen({ onUnhandledRequest: 'error' })
  try {
    const filter = {
      farm: 'farm',
      deviceId: 'WTG-01',
      deviceIds: ['WTG-01', 'WTG-02'],
      pointIds: ['active_power', 'grid_frequency'],
      startTime: '2026-01-01T00:00:00Z',
      endTime: '2026-01-01T00:10:00Z',
    }
    const result = await queryHistory(filter, new AbortController().signal)
    expect(result.series.map((g) => g.rows.length)).toEqual([240, 240, 240, 240])
    expect(result.rowCount).toBe(2400)
    expect(result.complete).toBe(true)
    const url = 'http://wind-hub-mock.test/api/v1/'
    const request = (snapshot: string) =>
      fetch(url + 'exports', {
        method: 'POST',
        headers: {
          ...sessionHeaders(),
          'Idempotency-Key': crypto.randomUUID(),
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          ...scopeOfHistory(filter),
          snapshot,
          format: 'csv',
          kind: 'history',
        }),
      })
    expect((await request('old')).status).toBe(409)
    const { id } = await (await request(result.snapshot)).json()
    const report = await (await fetch(url + 'exports/' + id + '?farm_id=farm')).json()
    const data = await (await fetch(url + 'files/' + report.file_id + '?farm_id=farm')).text()
    expect(data.split('\r\n')).toHaveLength(2401)
    expect((await fetch(url + 'files/' + report.file_id + '?farm_id=other')).status).toBe(404)
    server.use(
      http.get(url + 'samples', () =>
        HttpResponse.json({
          farm_id: 'farm',
          groups: [],
          snapshot: 'a',
          complete: false,
          next_cursor: 'loop',
          total: null,
        }),
      ),
    )
    await expect(queryHistory(filter, new AbortController().signal)).rejects.toThrow('分页')
  } finally {
    server.close()
  }
})
