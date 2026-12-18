import { expect, it, vi } from 'vitest'
import { readMonitor } from '../src/api/deviceOverview'
it('全场不授予单机操作，详情按设备和库版本核对', async () => {
  const farm = {
    farm: 'a',
    minutes: 30,
    frame: { at: 1 },
    devices: [{ id: 'a/b' }],
    sources: {},
    readings: {},
    trend: [],
    config_hash: 'v1',
    writable: true,
  }
  const device = {
    farm_id: 'a',
    device_id: 'a/b',
    detail: [],
    config_hash: 'v1',
    operations: { start: 'start-id' },
    role_values: {},
    writable: true,
  }
  const signal = new AbortController().signal
  const send = vi.fn(async (path: string) =>
    Response.json(path.includes('/monitor?') ? farm : device),
  )
  vi.stubGlobal('fetch', send)
  try {
    expect((await readMonitor('a', 30, '', signal)).operations).toEqual({})
    expect(send).toHaveBeenCalledTimes(1)
    expect((await readMonitor('a', 30, 'a/b', signal)).operations['a/b']?.start).toBe('start-id')
    expect(send.mock.calls[2]?.[0]).toContain('devices/a%2Fb?farm_id=a')
    device.config_hash = 'v2'
    await expect(readMonitor('a', 30, 'a/b', signal)).rejects.toThrow('版本不匹配')
    device.config_hash = 'v1'
    device.device_id = 'b'
    await expect(readMonitor('a', 30, 'a/b', signal)).rejects.toThrow('设备详情')
  } finally {
    vi.unstubAllGlobals()
  }
})
