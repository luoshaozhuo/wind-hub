import { expect, it, vi } from 'vitest'
import { setActivePinia, createPinia } from 'pinia'
import { getResponse } from 'msw'
import { sessionHeaders } from '../src/mocks/authorization'
import { publicationHandlers } from '../src/mocks/publication'
vi.mock('../src/mocks/adminResources', () => ({
  currentFile: async () => ({ hash: 'work', bytes: 'AA==', farms: [{ id: 'a' }, { id: 'b' }] }),
  write: vi.fn(),
}))
vi.mock('../src/mocks/overview', () => ({
  deploymentSnapshot: () => ({
    compose: {
      doc: { services: { configuration: { image: 'configuration' }, sink: { image: 'sink' } } },
    },
    units: ['configuration', 'sink'].map((id) => ({
      id,
      hostname: id,
      hostId: 'local',
      runtime: 'running',
      title: id,
    })),
    hosts: [{ id: 'local', address: 'localhost', observationReachability: 'reachable' }],
  }),
}))
it('binds publication to both revisions and reload to the target list', async () => {
  setActivePinia(createPinia())
  const send = async (path: string, body?: unknown) =>
    (await getResponse(
      publicationHandlers,
      new Request('http://mock/api/v1/' + path, {
        method: body ? 'POST' : 'GET',
        headers: {
          ...sessionHeaders(),
          'Content-Type': 'application/json',
          'Idempotency-Key': crypto.randomUUID(),
        },
        body: JSON.stringify(body),
      }),
    ))!
  const get = async () => (await send('publications/current?farm_id=a&base_digest=work')).json()
  const state = await get()
  expect(state.service.ready).toBe(true)
  const payload = {
    farm_id: 'a',
    base_digest: 'work',
    expected_digest: null,
    target_ids: ['configuration'],
  }
  const check = await (
    await send('confirmations', { action: 'publications.create', payload })
  ).json()
  expect(check.farm_ids).toEqual(['a', 'b'])
  const input = { ...payload, confirmation_id: check.confirmation_id }
  expect((await send('publications', { ...input, expected_digest: 'old' })).status).toBe(409)
  expect((await send('publications', input)).status).toBe(201)
  const next = await get()
  expect(next.targets[0].matches).toBe(false)
  const reload = { ...payload, expected_digest: 'work', target_ids: [next.targets[0].id] }
  const approval = await (
    await send('confirmations', { action: 'publications.reload', payload: reload })
  ).json()
  const call = { ...reload, confirmation_id: approval.confirmation_id }
  expect((await send('publications/work/reload', { ...call, target_ids: ['bad'] })).status).toBe(
    409,
  )
  expect((await send('publications/work/reload', call)).status).toBe(200)
  expect((await get()).targets[0].matches).toBe(true)
  expect((await send('publications/work/reload', call)).status).toBe(409)
})
