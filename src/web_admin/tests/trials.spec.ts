import { expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { getResponse } from 'msw'
import { makeEnergyState } from '../src/mocks/energyConsole'
import { trialHandlers } from '../src/mocks/trials'
import { sessionHeaders } from '../src/mocks/authorization'
import { validatePlan } from '../src/api/trials'

it('试验启动核对生效范围，跨轮次查证，丢失依赖仍可中止', async () => {
  setActivePinia(createPinia())
  const state = makeEnergyState()
  const now = Date.now()
  const clock = vi.spyOn(Date, 'now').mockReturnValue(now)
  let available = true
  try {
    const handlers = trialHandlers(
      async (farm) => (available && farm === 'demo' ? state : undefined),
      () => 'published',
    )
    const send = async (path: string, body?: unknown, key: string = crypto.randomUUID()) =>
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
    const get = async (path: string) => (await send(path + '?farm_id=demo'))!.json()
    const plans = 'project/resources/serv_energy_trial'
    expect((await get(plans)).items[0].can_start).toBe(false)
    state.enabled = true
    const plan = (await get(plans)).items[1]
    expect(validatePlan(plan)).toBe('')
    expect(validatePlan({ ...plan, total_budget_ms: 1 })).toContain('预算')
    const payload = {
      plan_id: plan.plan_id,
      farm_id: 'demo',
      confirmed_device_ids: plan.device_ids,
      config_hash: plan.config_hash,
      expires_at: new Date(now + 30000).toISOString(),
    }
    const preview = await send('confirmations', {
      action: 'trials',
      farm_id: 'demo',
      base_digest: 'published',
      payload,
    })
    const { confirmation_id } = await preview!.json()
    const input = { ...payload, confirmation_id }
    expect((await send('trials', { ...input, confirmed_device_ids: [] }))?.status).toBe(409)
    expect((await send('trials', input, 'trial1'))?.status).toBe(202)
    expect((await send('trials', input, 'trial1'))?.status).toBe(202)
    expect((await send('trials', input))?.status).toBe(412)
    const { items } = await get('trials')
    expect(items).toHaveLength(1)
    const path = 'trials/' + items[0].trial_id
    expect((await get(path + '/rounds')).items).toHaveLength(0)
    clock.mockReturnValue(now + 38000)
    const rounds = await get(path + '/rounds')
    expect(rounds.items).toHaveLength(2)
    expect(rounds.items[1].repeat_no).toBe(2)
    expect(rounds.items[0].status.phase).toBe('COMPLETED')
    available = false
    expect((await send(path + '/abort', { farm_id: 'demo', reason: '设备离线' }))?.status).toBe(202)
    expect((await get(path)).phase).toBe('STOPPING')
    clock.mockReturnValue(now + 41000)
    expect((await get(path)).phase).toBe('UNRESOLVED')
    available = true
    expect((await get(path)).phase).toBe('ABORTED')
  } finally {
    clock.mockRestore()
  }
})
