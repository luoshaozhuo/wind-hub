import { it, expect, vi } from 'vitest'
import { getResponse } from 'msw'
import { createPinia, setActivePinia } from 'pinia'
import { energyIntent } from '../src/api/energyControl'
import { energyControlHandlers } from '../src/mocks/energyControl'
import { sessionHeaders } from '../src/mocks/authorization'
import { makeEnergyState } from '../src/mocks/energyConsole'
it('解除单机手动覆盖不传目标，不伪造设备零反馈，拦截篡改、重放冲突与过期确认', async () => {
  setActivePinia(createPinia())
  const state = makeEnergyState()
  const unit = state.devices[0]!
  unit.generationMode = 'manual'
  state.enabled = true
  unit.allocatedKw = 1234
  const before = unit.measuredKw
  const handlers = energyControlHandlers(
    async (farm) => (farm === 'wh' ? state : undefined),
    () => 'digest',
  )
  const post = async (path: string, body: unknown, key: string = crypto.randomUUID()) =>
    (await getResponse(
      handlers,
      new Request('http://mock/api/' + path, {
        method: 'POST',
        headers: {
          ...sessionHeaders(),
          'Idempotency-Key': key,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(body),
      }),
    ))!
  const release = () =>
    energyIntent('wh', { action: 'release-unit-target', channel: 'P', device: unit.id })
  const prepare = async () => {
    const intent = release()
    expect(intent.payload).not.toHaveProperty('target')
    const check = await post('confirmations', intent)
    expect(check.status).toBe(200)
    return { ...intent.payload, confirmation_id: (await check.json()).confirmation_id }
  }
  const a = await prepare()
  expect(unit.allocatedKw).toBe(1234)
  expect(
    (await post('energy/target', { ...a, target: { p_agc_kw: 0 } }, a.request_id)).status,
  ).toBe(400)
  const b = await prepare()
  expect(
    (await post('energy/target', { ...b, control_mode: 'CONTROL_MODE_AVC' }, b.request_id)).status,
  ).toBe(409)
  const c = await prepare()
  const clock = vi.spyOn(Date, 'now').mockReturnValue(Date.now() + 31000)
  try {
    expect((await post('energy/target', c, c.request_id)).status).toBe(409)
  } finally {
    clock.mockRestore()
  }
  const d = await prepare()
  for (let i = 0; i < 2; i++)
    expect(await (await post('energy/target', d, d.request_id)).json()).toMatchObject({
      accepted: true,
      target_valid: false,
      request_id: d.request_id,
    })
  expect(unit.allocatedKw).toBeNull()
  expect(unit.measuredKw).toBe(before)
  expect((await post('energy/target', { ...d, release: false }, d.request_id)).status).toBe(409)
})

it('工业模式投退使用实际 P / Q 通道', () => {
  for (const strategy of ['agc', 'avc', 'pfr', 'pvr', 'inr'] as const) {
    const command = energyIntent('farm', { action: 'set-strategy', strategy, enabled: true })
    expect(command.payload).toMatchObject({
      channel: ['avc', 'pvr'].includes(strategy) ? 'CONTROL_CHANNEL_Q' : 'CONTROL_CHANNEL_P',
      control_mode: 'CONTROL_MODE_' + strategy.toUpperCase(),
    })
  }
})
