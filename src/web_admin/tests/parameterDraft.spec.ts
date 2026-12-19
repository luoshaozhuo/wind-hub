// @vitest-environment node
import { expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { getResponse } from 'msw'
import { parameterDraftHandlers } from '../src/mocks/parameterDraft'
import { materialize } from '../src/domain/energyParameterFlow'
import { sessionHeaders } from '../src/mocks/authorization'

it('binds draft updates to a farm, configuration digest and revision, replaying only identical writes', async () => {
  setActivePinia(createPinia())
  const storage = new Map<string, string>()
  vi.stubGlobal('localStorage', {
    getItem: (k: string) => storage.get(k),
    setItem: (k: string, v: string) => storage.set(k, v),
  })
  try {
    const handlers = parameterDraftHandlers(
      (id) => id === 'f',
      () => 'v1',
    )
    const scope = { farm_id: 'f', base_digest: 'v1' }
    const url = 'http://mock/api/v1/energy/draft'
    const read = async () =>
      (await getResponse(handlers, new Request(url + '?' + new URLSearchParams(scope))))!.json()
    const write = async (body: unknown, key: string = crypto.randomUUID()) =>
      (await getResponse(
        handlers,
        new Request(url, {
          method: 'POST',
          headers: {
            ...sessionHeaders(),
            'Content-Type': 'application/json',
            'Idempotency-Key': key,
          },
          body: JSON.stringify(body),
        }),
      ))!
    const groups = { 'global:::': materialize({ id: 'global' }) }
    groups['global:::'].values.statePeriod = 2
    const body = { ...scope, revision: 0, groups }
    expect(await read()).toMatchObject({ ...scope, revision: 0, groups: {} })
    expect((await write({ ...body, farm_id: 'other' })).status).toBe(409)
    expect((await write({ ...body, base_digest: 'v0' })).status).toBe(409)
    expect((await write({ ...body, groups: { 'unknown:::': groups['global:::'] } })).status).toBe(
      400,
    )
    const key = crypto.randomUUID()
    const results = await Promise.all([write(body, key), write(body, key)])
    for (const r of results) expect(await r.json()).toEqual({ ...body, revision: 1 })
    expect((await write(body)).status).toBe(409)
    expect((await write({ ...body, groups: {} }, key)).status).toBe(409)
    expect(await read()).toEqual({ ...body, revision: 1 })
  } finally {
    vi.unstubAllGlobals()
  }
})
