import { expect, it } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { getResponse } from 'msw'
import { commandHandlers } from '../src/mocks/commands'
import { sessionHeaders } from '../src/mocks/authorization'
import { makeEnergyState } from '../src/mocks/energyConsole'

it('核对绑定设备、动作和版本，协议成功不推断独立反馈', async () => {
  setActivePinia(createPinia())
  const state = makeEnergyState()
  const unit = state.devices[0]!
  const handlers = commandHandlers(
    async (farm) => (farm === 'sample' ? state : undefined),
    () => 'published',
  )
  const root = 'http://mock/api/v1/'
  const send = (path: string, body?: unknown, key: string = crypto.randomUUID()) =>
    getResponse(
      handlers,
      new Request(
        root + path,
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
  const payload = {
    farm_id: 'sample',
    device_id: unit.id,
    operation_id: 'demo.stop',
    value: null,
    config_hash: 'published',
    expires_at: new Date(Date.now() + 30000).toISOString(),
  }
  const check = await send('confirmations', {
    action: 'commands',
    farm_id: 'sample',
    base_digest: 'published',
    payload,
  })
  expect(check?.status).toBe(200)
  const { confirmation_id } = await check!.json()
  const command = { ...payload, confirmation_id }
  expect((await send('commands', { ...command, config_hash: 'old' }))?.status).toBe(409)
  expect((await send('commands', { ...command, operation_id: 'demo.restart' }))?.status).toBe(409)
  expect(unit.monitor.running).toBe(true)
  const accepted = await send('commands', command, 'test-stop')
  expect(accepted?.status).toBe(202)
  expect(unit.monitor.running).toBe(false)
  expect((await send('commands', command, 'test-stop'))?.status).toBe(202)
  const operation = await (await send('operations/test-stop'))!.json()
  const id = operation.items[0].command_id
  expect((await send('commands/' + id + '?farm_id=other'))?.status).toBe(404)
  expect(await (await send('commands/' + id + '?farm_id=sample'))!.json()).toMatchObject({
    protocol_state: 'SUCCEEDED',
    feedback_state: 'UNKNOWN',
  })
})
