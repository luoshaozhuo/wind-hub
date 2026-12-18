import { normalizeFarmId } from '../src/domain/projectConfig'
// @vitest-environment node
import { afterAll, beforeAll, expect, it } from 'vitest'
import { setupServer } from 'msw/node'
import { handlers } from '../src/mocks/handlers'
import { mockState } from '../src/mocks/state'
import {
  addPreviewDevice,
  addPreviewFarm,
  previewDevices,
  selectedPreviewFarm,
  selectPreviewFarm,
} from '../src/mocks/farmCatalog'

const server = setupServer(...handlers)
beforeAll(() => server.listen({ onUnhandledRequest: 'error' }))
afterAll(() => server.close())

const root = 'http://wind-hub-mock.test/api/v1/admin/runtime'
function diagnostics(farm: string, path: string, value?: unknown) {
  return fetch(
    root + '/diagnostics/' + farm + '/' + path,
    value
      ? {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(value),
        }
      : undefined,
  )
}
function deviceData(farm: string, device: string) {
  return fetch(root + '/farms/' + farm + '/devices/' + device + '/data')
}
it('keeps each farm empty until populated and resolves shared IDs only within their farm', async () => {
  const baseId = mockState.settings.site_id!
  const seed = mockState.devices.find(({ device_id }) => device_id === 'wtg-001')!
  const id = normalizeFarmId('  EAST-WIND ')
  const active = selectedPreviewFarm()
  addPreviewFarm({ id, name: '东部风场' }, baseId)
  expect(selectedPreviewFarm()).toBe(active)
  expect(() => addPreviewFarm({ id, name: '重复' }, baseId)).toThrow(/已存在/)
  expect(previewDevices(id, baseId, [])).toEqual([])
  const emptyCatalog = await diagnostics(id, 'catalog').then((r) => r.json())
  expect(emptyCatalog).toEqual({ devices: [], networks: [], instances: [], writable: {} })
  expect((await deviceData(id, seed.device_id)).status).toBe(404)
  const device = {
    device_id: seed.device_id,
    model: seed.model,
    host: '192.0.2.17',
    port: 1502,
    device_group: '',
    extensions: {},
    enabled: true,
  }
  addPreviewDevice(id, device, [])
  expect(() => addPreviewDevice(id, device, [])).toThrow(/相同设备编号/)
  expect(previewDevices(id, baseId, [])).toEqual([{ ...device, online: false }])
  const catalog = await diagnostics(id, 'catalog').then((r) => r.json())
  expect(catalog.devices).toMatchObject([{ device_id: seed.device_id, host: device.host }])
  expect(catalog.instances).toEqual([{ id: seed.device_id, address: device.host }])
  expect(catalog.networks).toEqual(['192.0.2.0/24'])
  const probe = await diagnostics(id, 'port-probe', {
    kind: 'instance',
    instanceId: seed.device_id,
  }).then((r) => r.json())
  expect(probe.ip).toBe(device.host)
  expect(probe.instanceId).toBe(seed.device_id)
  expect(probe.ports).toContainEqual({ port: 1502, state: 'open', description: '自定义端口' })
  const data = await deviceData(id, seed.device_id).then((r) => r.json())
  expect(data.items.length).toBeGreaterThan(0)
  const read = await diagnostics(id, 'read', { deviceId: seed.device_id, tableId: 'modbus_wtg_v1' })
  expect(read.status).toBe(200)
  const base = await diagnostics(baseId, 'catalog').then((r) => r.json())
  expect(base.instances).toContainEqual({ id: seed.device_id, address: seed.host })
  expect(base.instances).not.toContainEqual({ id: seed.device_id, address: device.host })
  selectPreviewFarm(baseId)
  expect(selectedPreviewFarm()).toBe(baseId)
})
