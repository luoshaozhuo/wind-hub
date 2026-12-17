import { describe, expect, it } from 'vitest'
import { resolveLocation } from '../src/domain/workspaces'
import {
  deviceControlMode,
  deviceMonitorReading,
  deviceMonitorWindow,
  deviceTileSnapshot,
  heatmapDeviceStatus,
  theoreticalDevicePower,
  latestOutstandingEvents,
  recentDeviceEvents,
  deviceControlReachable,
  summarizeEquipment,
  withDemoGridRequests,
} from '../src/domain/deviceOverview'
import { energyWindow, sampleEnergyFrame } from '../src/domain/energyTelemetry'
import {
  applyEnergyOperation,
  makeEnergyState,
  settleEnergyRestarts,
} from '../src/mocks/energyConsole'

import { makeOverviewDemoFleet } from '../src/mocks/deviceOverviewFleet'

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
    expect(frames[60]).toMatchObject({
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
  it('全场按各自状态筛选，包含离线机组并保留全部未结事件', () => {
    const { devices } = start()
    const offline = devices[4]!
    for (let n = 0; n < 12; n++) {
      const unit = n % 2 ? devices[0]! : offline
      unit.monitor.alarms.push(
        { id: 'f-' + n, level: 'error', message: '故障', at: at + n, recoveredAt: null },
        { id: 'w-' + n, level: 'warning', message: '告警', at: at + n, acknowledgedAt: null },
      )
    }
    devices[0]!.monitor.alarms.push(
      { id: 'recovered', level: 'error', message: '已恢复', at: at + 12, recoveredAt: at + 20 },
      {
        id: 'acknowledged',
        level: 'warning',
        message: '已确认',
        at: at + 13,
        acknowledgedAt: at + 20,
      },
      { id: 'notice', level: 'info', message: '提示', at: at + 14 },
    )
    const before = [...offline.monitor.alarms]
    const { faults, alarms } = latestOutstandingEvents(devices)
    expect(faults.map(({ id }) => id)).toEqual([
      ...Array.from({ length: 12 }, (_, n) => 'f-' + (11 - n)),
      'comms',
    ])
    expect(alarms.map(({ id }) => id)).toEqual([
      ...Array.from({ length: 12 }, (_, n) => 'w-' + (11 - n)),
      'limit',
      'wind',
    ])
    expect(faults[1]?.device).toBe(offline.id)
    expect(alarms[1]?.device).toBe(offline.id)
    expect(offline.monitor.alarms).toEqual(before)
    expect(latestOutstandingEvents([])).toEqual({ faults: [], alarms: [] })
  })
  it('宫格区分停机与失联，并独立显示理论、实测与限功率', () => {
    const state = start()
    const sample = sampleEnergyFrame(state.telemetry, at)
    const online = state.devices[0]!
    const limited = state.devices[3]!
    const offline = state.devices[4]!
    expect(deviceTileSnapshot(online, sample)).toMatchObject({
      actual: 1610,
      limit: null,
      status: 'running',
    })
    expect(deviceTileSnapshot(online, sample).theoretical).toBeCloseTo(1717.5)
    expect(deviceTileSnapshot(limited, sample)).toMatchObject({
      limit: 800,
      event: { level: 'warning', id: 'limit' },
    })
    expect(deviceTileSnapshot(offline, sample)).toMatchObject({
      actual: null,
      limit: undefined,
      theoretical: null,
      status: 'offline',
      event: { level: 'error', id: 'comms' },
    })
    const stoptime = at + 1000
    applyEnergyOperation(state, { action: 'set-unit-running', device, running: false }, stoptime)
    expect(
      deviceTileSnapshot(online, sampleEnergyFrame(state.telemetry, stoptime + 21_000)),
    ).toMatchObject({ actual: 0, status: 'stopped' })
    expect(deviceTileSnapshot(online).theoretical).toBeNull()
    expect(theoreticalDevicePower(8, undefined)).toBeNull()
    expect(
      theoreticalDevicePower(8, [
        [0, 0],
        [7, 100],
      ]),
    ).toBeNull()
    expect(
      theoreticalDevicePower(8, [
        [9, 200],
        [7, 100],
      ]),
    ).toBeNull()
  })
  it('热图优先呈现失联和未恢复故障，不抹掉末次事件', () => {
    const state = start()
    const snapshot = sampleEnergyFrame(state.telemetry, at)
    const heat = (index: number) =>
      heatmapDeviceStatus(deviceTileSnapshot(state.devices[index]!, snapshot))
    expect([heat(0), heat(3), heat(4)]).toEqual(['running', 'warning', 'offline'])
    state.devices[0]!.monitor.running = false
    expect(heat(0)).toBe('stopped')
    state.devices[0]!.monitor.alarms.push({
      id: 'fault',
      at,
      level: 'error',
      message: '故障',
      recoveredAt: null,
    })
    expect(heat(0)).toBe('fault')
    state.devices[0]!.communicating = false
    expect(heat(0)).toBe('offline')
    expect(deviceTileSnapshot(state.devices[0]!, snapshot).event?.id).toBe('fault')
  })
  it('机组明细与趋势使用同一套示例感知读数，失联或无模型时留空', () => {
    const state = start()
    const running = state.devices[0]!
    const onlineFrames = deviceMonitorWindow(state.telemetry, device, at, running)
    const latest = onlineFrames.at(-1)!
    expect(latest.rotorRpm).toBeCloseTo(11.2)
    expect(latest.coolantC).toBeCloseTo(34)
    expect(latest.vibrationMs2).toBeGreaterThan(0)
    expect(latest.blade2Deg).toBeGreaterThan(latest.pitchDeg!)
    expect(latest.blade3Deg).toBeLessThan(latest.pitchDeg!)
    expect(onlineFrames[0]?.rotorRpm).not.toBe(latest.rotorRpm)
    expect(deviceMonitorWindow(state.telemetry, device, at).at(-1)?.rotorRpm).toBeNull()
    const offline = state.devices[4]!
    expect(deviceMonitorWindow(state.telemetry, offline.id, at, offline).at(-1)).toMatchObject({
      rotorRpm: null,
      coolantC: null,
      vibrationMs2: null,
      blade2Deg: null,
      blade3Deg: null,
      windSpeed: null,
    })
    applyEnergyOperation(state, { action: 'set-unit-running', device, running: false }, at + 1000)
    expect(deviceMonitorWindow(state.telemetry, device, at + 1000, running).at(-1)?.rotorRpm).toBe(
      0,
    )
  })
  it('热图直播读数与抽屉最后一个样本一致', () => {
    const state = start()
    const unit = state.devices[0]!
    const end = at + 91_000
    const frame = sampleEnergyFrame(state.telemetry, end)
    const head = deviceMonitorReading(frame, device, state.telemetry.initial.at, unit)
    const drawer = deviceMonitorWindow(state.telemetry, device, end, unit).at(-1)
    expect(drawer).toEqual({ at: end, ...head })
    expect(head.powerKw).toBe(deviceTileSnapshot(unit, frame).actual)
    expect(head.windSpeed).not.toBeNull()
    expect(head.rotorRpm).not.toBeNull()
    const offline = { ...unit, communicating: false }
    expect(deviceMonitorReading(frame, device, state.telemetry.initial.at, offline)).toMatchObject({
      powerKw: null,
      windSpeed: null,
      rotorRpm: null,
    })
  })
  it('不依赖页首使能，拒绝离线控制且桨距和偏航仅允许停机手动', () => {
    const state = start()
    const angle = { action: 'set-unit-angle', device, axis: 'pitch', degrees: 12 } as const
    expect(applyEnergyOperation(state, angle, at + 1000)?.status).toBe(409)
    expect(
      applyEnergyOperation(
        state,
        { action: 'set-unit-running', device: 'WTG-05', running: true },
        at + 2000,
      )?.status,
    ).toBe(409)
    expect(state.enabled).toBe(false)
    expect(
      applyEnergyOperation(state, { action: 'set-unit-mode', device, mode: 'manual' }, at + 2000),
    ).toBeUndefined()
    expect(applyEnergyOperation(state, angle, at + 3000)?.status).toBe(409)
    applyEnergyOperation(state, { action: 'set-unit-running', device, running: false }, at + 3000)
    expect(summarizeEquipment(state.devices).connected).toBe(3)
    expect(state.measuredKw).toBe(3250)
    expect(applyEnergyOperation(state, angle, at + 4000)).toBeUndefined()
    expect(
      applyEnergyOperation(state, { ...angle, axis: 'yaw', degrees: -14 }, at + 5000),
    ).toBeUndefined()
    expect(sampleEnergyFrame(state.telemetry, at + 5000).units[device]?.slice(3, 5)).toEqual([
      12, -14,
    ])
    expect(sampleEnergyFrame(state.telemetry, at).units[device]?.slice(3, 5)).toEqual([5.1, -5.3])
    expect(applyEnergyOperation(state, { ...angle, degrees: 91 }, at + 6000)?.status).toBe(400)
  })
  it('限功率约束启机恢复、单机目标与场站分配', () => {
    const state = start()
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
    applyEnergyOperation(state, { action: 'set-target', channel: 'P', target: 6000 }, at + 10_000)
    expect(state.feedback).toMatchObject({ status: 'limited', actual: 4150 })
  })
})

describe('设备总览三种控制模式与模拟重启', () => {
  it('模式切换不发指令，就地锁定远程操作，中央监控保留停机姿态联锁', () => {
    const state = start()
    const unit = state.devices[0]!
    expect(deviceControlMode(unit)).toBe('follow-farm')
    expect(
      applyEnergyOperation(state, { action: 'set-device-control-mode', device, mode: 'local' }, at),
    ).toBeUndefined()
    expect(deviceControlMode(unit)).toBe('local')
    expect(state.telemetry.changes).toHaveLength(0)
    expect(
      applyEnergyOperation(state, { action: 'set-unit-running', device, running: false }, at)
        ?.status,
    ).toBe(409)
    expect(applyEnergyOperation(state, { action: 'restart-unit', device }, at)?.status).toBe(409)
    expect(
      applyEnergyOperation(
        state,
        { action: 'set-device-control-mode', device, mode: 'central' },
        at,
      ),
    ).toBeUndefined()
    expect(deviceControlMode(unit)).toBe('central')
    expect(
      applyEnergyOperation(
        state,
        { action: 'set-unit-angle', device, axis: 'pitch', degrees: 12 },
        at,
      )?.status,
    ).toBe(409)
    expect(
      applyEnergyOperation(state, { action: 'set-unit-running', device, running: false }, at),
    ).toBeUndefined()
    expect(
      applyEnergyOperation(
        state,
        { action: 'set-unit-angle', device, axis: 'pitch', degrees: 12 },
        at,
      ),
    ).toBeUndefined()
    expect(unit.monitor.pitchDeg).toBe(12)
  })
  it('运行机组重启经过停机和恢复；期间不接受重复重启；失联不自动复起', () => {
    const state = start()
    const unit = state.devices[0]!
    expect(applyEnergyOperation(state, { action: 'restart-unit', device }, at)).toBeUndefined()
    expect(unit.monitor).toMatchObject({
      running: false,
      gridConnected: false,
      restartAt: at + 5000,
    })
    expect(applyEnergyOperation(state, { action: 'restart-unit', device }, at + 1000)?.status).toBe(
      409,
    )
    settleEnergyRestarts(state, at + 4999)
    expect(unit.monitor.running).toBe(false)
    settleEnergyRestarts(state, at + 5000)
    expect(unit.monitor).toMatchObject({ running: true, gridConnected: true })
    expect(unit.monitor.restartAt).toBeUndefined()
    expect(unit.measuredKw).toBe(1610)
    expect(
      applyEnergyOperation(state, { action: 'restart-unit', device }, at + 6000),
    ).toBeUndefined()
    unit.communicating = false
    settleEnergyRestarts(state, at + 11_000)
    expect(unit.monitor.running).toBe(false)
    expect(unit.monitor.restartAt).toBeUndefined()
  })
})

describe('设备总览可控与告警确认', () => {
  it('故障在线机组可执行监控操作，失联、就地和调度授权仍独立', () => {
    const state = makeOverviewDemoFleet(at)
    const unit = state.devices[0]!
    expect(unit.ready).toBe(false)
    expect(unit.monitor.alarms.some((e) => e.level === 'error' && e.recoveredAt == null)).toBe(true)
    expect(deviceControlReachable(unit)).toBe(true)
    expect(
      applyEnergyOperation(
        state,
        { action: 'set-device-control-mode', device: unit.id, mode: 'central' },
        at,
      ),
    ).toBeUndefined()
    expect(
      applyEnergyOperation(
        state,
        { action: 'set-unit-running', device: unit.id, running: true },
        at + 1000,
      ),
    ).toBeUndefined()
    expect(unit.monitor.running).toBe(true)
    expect(unit.measuredKw).toBeGreaterThan(0)
    expect(
      applyEnergyOperation(
        state,
        { action: 'set-unit-target', device: unit.id, channel: 'P', target: 250 },
        at + 2000,
      )?.status,
    ).toBe(409)
    expect(
      applyEnergyOperation(state, { action: 'restart-unit', device: unit.id }, at + 3000),
    ).toBeUndefined()
    settleEnergyRestarts(state, at + 8000)
    expect(unit.monitor.running).toBe(true)
    expect(
      applyEnergyOperation(
        state,
        { action: 'set-device-control-mode', device: unit.id, mode: 'local' },
        at + 9000,
      ),
    ).toBeUndefined()
    expect(
      applyEnergyOperation(
        state,
        { action: 'set-unit-running', device: unit.id, running: false },
        at + 10_000,
      )?.status,
    ).toBe(409)
    const offline = state.devices.find(({ communicating }) => !communicating)!
    expect(deviceControlReachable(offline)).toBe(false)
    expect(
      applyEnergyOperation(
        state,
        { action: 'set-device-control-mode', device: offline.id, mode: 'central' },
        at,
      )?.status,
    ).toBe(409)
  })

  it('单机故障与告警各取 10 条；只确认指定告警，历史与其他机组相同 ID 不受影响', () => {
    const state = makeOverviewDemoFleet(at)
    const unit = state.devices[0]!
    const recent = recentDeviceEvents(unit.monitor.alarms)
    expect(recent.faults.map(({ id }) => id)).toEqual([
      'demo-fault-0',
      'demo-fault-1',
      ...Array.from({ length: 8 }, (_, i) => 'history-fault-' + i),
    ])
    expect(recent.alarms.map(({ id }) => id)).toEqual(
      Array.from({ length: 10 }, (_, i) => 'history-warning-' + i),
    )
    const before = latestOutstandingEvents(state.devices)
    const event = before.alarms[0]!
    const action = {
      action: 'acknowledge-device-alarm',
      device: event.device,
      eventId: event.id,
      at: event.at,
    } as const
    expect(applyEnergyOperation(state, { ...action, at: event.at + 1 }, at)?.status).toBe(404)
    expect(applyEnergyOperation(state, action, at + 1000)).toBeUndefined()
    expect(applyEnergyOperation(state, action, at + 2000)).toBeUndefined()
    const after = latestOutstandingEvents(state.devices)
    expect(after.faults).toEqual(before.faults)
    expect(after.alarms).toEqual(before.alarms.slice(1))
    const alarmUnit = state.devices.find(({ id }) => id === event.device)!
    expect(recentDeviceEvents(alarmUnit.monitor.alarms).alarms[0]).toMatchObject({
      id: event.id,
      acknowledgedAt: at + 1000,
    })
    const fault = before.faults[0]!
    expect(
      applyEnergyOperation(
        state,
        { ...action, device: fault.device, eventId: fault.id, at: fault.at },
        at,
      )?.status,
    ).toBe(404)
  })
})
