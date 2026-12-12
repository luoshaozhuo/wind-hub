import { describe, expect, it } from 'vitest'
import { resolveLocation } from '../src/domain/workspaces'
import {
  deviceMonitorWindow,
  summarizeEquipment,
  withDemoGridRequests,
} from '../src/domain/deviceOverview'
import { energyWindow, sampleEnergyFrame } from '../src/domain/energyTelemetry'
import { applyEnergyOperation, makeEnergyState } from '../src/mocks/energyConsole'

const at = 1_790_000_000_000
const device = 'WTG-01'
const start = () => makeEnergyState(at)

describe('设备总览 Mock', () => {
  it('保留旧监控入口跳转，但不再提供第二个单机菜单', () => {
    for (const path of ['#/monitoring/DeviceControl', '#/tasks/DeviceControl']) {
      const found = resolveLocation(path)
      expect(found.page).toBe('DeviceMonitor')
      expect(found.workspace.id).toBe('monitoring')
      expect(found.workspace.sections[0].pages[0]).toEqual(['DeviceMonitor', '设备总览'])
    }
    expect(resolveLocation('#/energy/EnergyControl').page).toBe('EnergyControl')
  })
  it('按在线机组统计，统一取样时标，离线量不填零', () => {
    const state = start()
    expect(summarizeEquipment(state.devices)).toEqual({
      online: 4,
      connected: 4,
      total: 5,
      wind: [7.1, 7.55, 7.9, 8.3, 8.9],
    })
    const frames = deviceMonitorWindow(state.telemetry, device, at)
    expect(frames).toHaveLength(61)
    expect(frames[60]).toEqual({
      at,
      powerKw: 1610,
      reactiveKvar: 105,
      windSpeed: 8.9,
      pitchDeg: 5.1,
      yawDeg: -5.3,
    })
    expect(deviceMonitorWindow(state.telemetry, 'WTG-05', at)[60]?.pitchDeg).toBeNull()
    const plant = withDemoGridRequests(energyWindow(state.telemetry, at, 10))
    expect(plant.at(-1)?.at).toBe(at)
    expect(plant.at(-1)?.farm.slice(0, 3)).toEqual([4860, 315, 7.9])
    expect(plant.at(-1)?.farm[4]).toBeGreaterThan(0)
    expect(state.targetKw).toBeNull()
  })
  it('拒绝未启用与离线控制，桨距和偏航仅允许停机手动', () => {
    const state = start()
    const angle = { action: 'set-unit-angle', device, axis: 'pitch', degrees: 12 } as const
    expect(applyEnergyOperation(state, angle, at + 1000)?.status).toBe(409)
    applyEnergyOperation(state, { action: 'set-enabled', enabled: true }, at + 1000)
    expect(
      applyEnergyOperation(
        state,
        { action: 'set-unit-running', device: 'WTG-05', running: true },
        at + 2000,
      )?.status,
    ).toBe(409)
    applyEnergyOperation(state, { action: 'set-unit-mode', device, mode: 'manual' }, at + 2000)
    expect(applyEnergyOperation(state, angle, at + 3000)?.status).toBe(409)
    applyEnergyOperation(state, { action: 'set-unit-running', device, running: false }, at + 3000)
    expect(summarizeEquipment(state.devices).connected).toBe(3)
    expect(state.measuredKw).toBe(3250)
    expect(applyEnergyOperation(state, angle, at + 4000)).toBeUndefined()
    expect(
      applyEnergyOperation(state, { ...angle, axis: 'yaw', degrees: -14 }, at + 5000),
    ).toBeUndefined()
    expect(sampleEnergyFrame(state.telemetry, at + 5000).units[device]?.slice(3)).toEqual([12, -14])
    expect(sampleEnergyFrame(state.telemetry, at).units[device]?.slice(3)).toEqual([5.1, -5.3])
    expect(applyEnergyOperation(state, { ...angle, degrees: 91 }, at + 6000)?.status).toBe(400)
  })
  it('限功率约束启机恢复、单机目标与场站分配', () => {
    const state = start()
    applyEnergyOperation(state, { action: 'set-enabled', enabled: true }, at + 1000)
    applyEnergyOperation(state, { action: 'set-unit-running', device, running: false }, at + 1000)
    applyEnergyOperation(state, { action: 'set-unit-limit', device, limitKw: 900 }, at + 2000)
    applyEnergyOperation(state, { action: 'set-unit-mode', device, mode: 'manual' }, at + 3000)
    const power = { action: 'set-unit-target', device, channel: 'P', target: 1000 } as const
    expect(applyEnergyOperation(state, power, at + 4000)?.status).toBe(409)
    applyEnergyOperation(state, { action: 'set-unit-running', device, running: true }, at + 5000)
    expect(state.devices[0]?.measuredKw).toBe(900)
    expect(applyEnergyOperation(state, power, at + 6000)?.status).toBe(409)
    expect(applyEnergyOperation(state, { ...power, target: 800 }, at + 7000)).toBeUndefined()
    applyEnergyOperation(state, { action: 'set-unit-mode', device, mode: 'follow-farm' }, at + 8000)
    applyEnergyOperation(state, { action: 'set-mode', mode: 'manual' }, at + 9000)
    applyEnergyOperation(state, { action: 'set-target', channel: 'P', target: 6000 }, at + 10_000)
    expect(state.feedback).toMatchObject({ status: 'limited', actual: 4150 })
  })
})
