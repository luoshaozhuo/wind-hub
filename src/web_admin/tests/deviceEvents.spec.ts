import { expect, it } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { getResponse } from 'msw'
import { makeEnergyState } from '../src/mocks/energyConsole'
import { eventHandlers } from '../src/mocks/events'
import { sessionHeaders } from '../src/mocks/authorization'

it('同码事件按设备隔离，确认校验版本，录波摘要与下载一致', async () => {
  setActivePinia(createPinia())
  const state = makeEnergyState()
  const handlers = eventHandlers(async (farm) => (farm === 'farm' ? state : undefined))
  const send = async (path: string, body?: unknown, key = 'ack') =>
    getResponse(
      handlers,
      new Request(
        'http://mock/api/v1/' + path,
        body
          ? {
              method: 'POST',
              headers: {
                ...sessionHeaders(),
                'Idempotency-Key': key,
                'Content-Type': 'application/json',
              },
              body: JSON.stringify(body),
            }
          : {},
      ),
    )
  const get = async (path: string) => (await send(path + '?farm_id=farm'))!.json()
  const alarms = (await get('alarms')).items.filter(
    (r: { acknowledged_at: string | null }) => !r.acknowledged_at,
  )
  expect(alarms.length).toBeGreaterThan(1)
  const [a, b] = alarms
  expect(a.id).not.toEqual(b.id)
  const path = 'alarms/' + encodeURIComponent(a.id)
  const input = { farm_id: 'farm', version: a.version, comment: '值班核对' }
  expect((await send(path + '/ack', input))?.status).toBe(200)
  expect((await send(path + '/ack', input, 'second'))?.status).toBe(409)
  expect((await get(path)).comment).toEqual(input.comment)
  expect((await get('alarms/' + encodeURIComponent(b.id))).acknowledged_at).toBeNull()
  const fault = (await get('faults')).items[0]
  const clip = await get('recordings/' + encodeURIComponent(fault.recording_id))
  expect(clip.device_id).toBe(fault.device_id)
  const url = 'files/' + encodeURIComponent(clip.file_id)
  expect((await send(url + '?farm_id=other'))?.status).toBe(404)
  const file = await send(url + '?farm_id=farm')
  const bytes = await file!.arrayBuffer()
  const digest = await crypto.subtle.digest('SHA-256', bytes)
  expect(Buffer.from(digest).toString('hex')).toBe(clip.sha256)
})
