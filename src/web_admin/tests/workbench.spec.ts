// @vitest-environment node
import { afterAll, beforeAll, describe, expect, it, vi } from 'vitest'
import { setupServer } from 'msw/node'
import { createPinia, setActivePinia } from 'pinia'
import { sessionHeaders } from '../src/mocks/authorization'
import { energyIntent } from '../src/api/energyControl'
import { applyEnergyOperation } from '../src/mocks/energyConsole'
import type { EnergyOperation } from '../src/domain/workbench'
import { workbenchHandlers, configuredEnergy } from '../src/mocks/workbench'
import { settingsSeed } from '../src/mocks/data'
import { resolveLocation, workspaces } from '../src/domain/workspaces'
import { type SampleResult } from '../src/domain/workbench'
import { sampleCsv } from '../src/utils/sampleExport'

setActivePinia(createPinia())
const server = setupServer(...workbenchHandlers)
beforeAll(() => server.listen({ onUnhandledRequest: 'error' }))
afterAll(() => server.close())
function request(endpoint: string, body?: unknown) {
  return fetch(
    `http://wind-hub-mock.test/api/v1/${endpoint.startsWith('energy') ? endpoint : 'admin/runtime/' + endpoint}`,
    body === undefined
      ? undefined
      : {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(body),
        },
  )
}
describe('workbench navigation', () => {
  it('honors valid deep links and rejects cross-workspace pages', () => {
    expect(resolveLocation('#/energy/EnergyControl').page).toBe('EnergyControl')
    expect(resolveLocation('#/analysis/Devices').page).toBe('Explore')
    expect(resolveLocation('#/unknown').workspace.id).toBe('admin')
    for (const workspace of workspaces) {
      for (const section of workspace.sections) {
        for (const [id] of section.pages)
          expect(resolveLocation(`#/${workspace.id}/${id}`).page).toBe(
            id === 'AnalysisMethods' ? 'ToolSignal' : id,
          )
      }
    }
  })
})
describe('workbench Mock boundary', () => {
  it('requires preflight before deployment and keeps module config reload independent', async () => {
    expect((await request('admin', { action: 'deploy' })).status).toBe(409)
    expect((await (await request('admin', { action: 'validate' })).json()).deployment.phase).toBe(
      'validated',
    )
    expect((await (await request('admin', { action: 'deploy' })).json()).deployment.phase).toBe(
      'applied',
    )
    const before = await (await request('admin')).json()
    const after = await (await request('admin', { action: 'reload', id: 'collector' })).json()
    expect(after.modules.find((item: { id: string }) => item.id === 'collector').configHash).toBe(
      after.desiredConfigHash,
    )
    expect(after.modules.find((item: { id: string }) => item.id === 'sink')).toEqual(
      before.modules.find((item: { id: string }) => item.id === 'sink'),
    )
    expect((await request('admin', { action: 'stop', id: 'configuration' })).status).toBe(400)
    const stopped = await (await request('admin', { action: 'stop', id: 'collector' })).json()
    expect(stopped.modules.find((item: { id: string }) => item.id === 'collector').state).toBe(
      'stopped',
    )
    const running = await (await request('admin', { action: 'start', id: 'collector' })).json()
    expect(running.modules.find((item: { id: string }) => item.id === 'collector').state).toBe(
      'running',
    )
  })
  const energy = 'energy?farm_id=' + encodeURIComponent(settingsSeed.site_id)
  async function control(op: EnergyOperation, farm = settingsSeed.site_id) {
    const intent = energyIntent(farm, op)
    const post = (path: string, data: unknown, key: string = crypto.randomUUID()) =>
      fetch('http://wind-hub-mock.test/api/v1/' + path, {
        method: 'POST',
        headers: {
          ...sessionHeaders(),
          'Idempotency-Key': key,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(data),
      })
    const check = await post('confirmations', intent)
    if (!check.ok) return check
    const { confirmation_id } = await check.json()
    return post(
      intent.action.replace('.', '/'),
      { ...intent.payload, confirmation_id },
      intent.payload.request_id,
    )
  }
  it('rejects other farms and keeps their writes from changing the seeded farm', async () => {
    const clock = vi.spyOn(Date, 'now').mockReturnValue(Date.now())
    try {
      const before = await (await request(energy)).json()
      expect((await request('energy')).status).toBe(404)
      expect((await request('energy?farm_id=test-new')).status).toBe(404)
      expect((await control({ action: 'set-enabled', enabled: true }, 'test-new')).status).toBe(404)
      expect(await (await request(energy)).json()).toEqual(before)
    } finally {
      clock.mockRestore()
    }
  })
  it('interlocks automatic engagement with manual farm targets', async () => {
    const target = { action: 'set-target', channel: 'P', target: 6000 } as const
    expect(
      applyEnergyOperation(configuredEnergy, { action: 'set-automatic', enabled: true }),
    ).toBeUndefined()
    expect((await control(target)).status).toBe(409)
    expect(
      applyEnergyOperation(configuredEnergy, { action: 'set-control-devices', devices: ['WTG-01'] })
        ?.status,
    ).toBe(409)
    applyEnergyOperation(configuredEnergy, { action: 'set-automatic', enabled: false })
    expect((await control(target)).status).toBe(200)
    const updated = await (await request(energy)).json()
    expect(updated.feedback).toMatchObject({
      status: 'applied',
      channel: 'P',
      target: 6000,
      actual: 6000,
      units: 1,
    })
    expect(updated.history.every((item: { targetKw: number }) => item.targetKw === 6000)).toBe(true)
    expect(updated.measuredKw).toBe(6000)
  })
  it('keeps per-device P/Q authorization separate from editing a farm target', async () => {
    const auth = {
      action: 'set-device-enabled',
      device: 'WTG-02',
      channel: 'Q',
      enabled: true,
    } as const
    await control({ action: 'set-enabled', enabled: false })
    expect((await control(auth)).status).toBe(409)
    await control({ action: 'set-enabled', enabled: true })
    const before = await (await request(energy)).json()
    expect((await control(auth)).status).toBe(200)
    const result = await (await request(energy)).json()
    expect(result.targetKw).toBe(before.targetKw)
    expect(result.devices[0].authorized).toEqual(before.devices[0].authorized)
    expect(result.devices[1].authorized).toEqual({ P: false, Q: true })
    expect((await control({ ...auth, device: 'unknown' })).status).toBe(400)
    await control({ ...auth, enabled: false })
    await control({ action: 'set-enabled', enabled: false })
  })
  it('filters the time window, preserves raw strings, and exports the exact sample projection', async () => {
    const filter = {
      deviceId: 'WTG-02',
      pointId: 'active_power',
      level: 'raw',
      startTime: '2026-12-10T00:00:00Z',
      endTime: '2026-12-10T00:01:00Z',
    }
    const url =
      'http://wind-hub-mock.test/api/v1/samples?' +
      new URLSearchParams({
        farm_id: settingsSeed.site_id,
        device_ids: filter.deviceId,
        point_ids: filter.pointId,
        data_level: filter.level,
        from: filter.startTime,
        to: filter.endTime,
      })
    const page = await (await fetch(url)).json()
    expect(page.complete).toBe(true)
    expect(page.groups[0]).toMatchObject({
      deviceId: filter.deviceId,
      pointId: filter.pointId,
      unit: 'HEX',
    })
    const result: SampleResult = {
      filter: { ...filter, level: 'raw' },
      ...page.groups[0],
      intervalSeconds: 1,
    }
    expect(page.total).toBe(60)
    expect(result.rows).toHaveLength(60)
    expect(result.rows[0]?.value).toMatch(/^[0-9A-F]{8}$/)
    const csv = sampleCsv(result)
    expect(csv.split('\r\n')).toHaveLength(61)
    expect(csv).toContain('"WTG-02","active_power","raw"')
    const invalid = new URL(url)
    invalid.searchParams.set('to', filter.startTime)
    expect((await fetch(invalid)).status).toBe(400)
    expect((await request('storage')).status).toBe(200)
  })
})
