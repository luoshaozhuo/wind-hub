import {
  deviceAngleLimits,
  deviceControlModes,
  deviceControlReachable,
} from '../domain/deviceOverview'
import { energySnapshot, captureEnergyChange } from '../domain/energyTelemetry'
import {
  energyStrategies,
  energyTargetLimits,
  energyUnitModes,
  energyUnitTargetLimits,
} from '../domain/workbench'
import type { EnergyChannel, EnergyDevice, EnergyOperation, EnergyState } from '../domain/workbench'

function trajectory(at: number, start: number, end: number, targetKw: number | null) {
  return Array.from({ length: 20 }, (_, i) => ({
    time: new Date(at - (19 - i) * 1000).toISOString(),
    targetKw,
    measuredKw: Math.round(
      start + ((end - start) * (1 - Math.exp(-i / 5))) / (1 - Math.exp(-19 / 5)),
    ),
  }))
}

// Illustrative 3 MW turbine curve for the seeded wind farm; not an OEM or dispatch curve.
const demoPowerCurve = [
  [0, 0],
  [3, 0],
  [5, 240],
  [7, 720],
  [9, 1770],
  [11, 2760],
  [12, 3000],
  [25, 3000],
] as const

export function makeEnergyState(at = Date.now()): EnergyState {
  const devices = [
    { measuredKw: 1610, measuredKvar: 105, nacelleWindSpeed: 8.9, group: 'A01' },
    { measuredKw: 1430, measuredKvar: 95, nacelleWindSpeed: 8.1, group: 'A01' },
    { measuredKw: 1215, measuredKvar: 77, nacelleWindSpeed: 7.7, group: 'B01' },
    { measuredKw: 605, measuredKvar: 38, nacelleWindSpeed: 7.1, group: 'B01' },
    { measuredKw: 0, measuredKvar: 0, nacelleWindSpeed: 0, group: 'B01' },
  ].map<EnergyDevice>((sample, index) => ({
    ...sample,
    id: 'WTG-0' + (index + 1),
    model: 'Mock WTG-3.0',
    ratedKw: 3000,
    communicating: index < 4,
    ready: index < 3,
    generationMode: 'follow-farm',
    monitor: {
      localControl: index === 3,
      gridConnected: index < 4,
      running: index < 4,
      limitKw: index === 3 ? 800 : null,
      yawDeg: [-5.3, 8.7, 3.2, -11.6, 0][index]!,
      pitchDeg: [5.1, 6.3, 7.5, 13.8, 0][index]!,
      powerCurve: demoPowerCurve,
      sensorSeed:
        index < 4
          ? {
              rotorRpm: 11.2 - 0.8 * index,
              coolantC: 34 + 1.5 * index,
              vibrationMs2: 0.55 + 0.16 * index,
              phase: index * 0.7,
            }
          : undefined,
      resumeKw: sample.measuredKw,
      resumeKvar: sample.measuredKvar,
      alarms:
        index === 4
          ? [
              {
                id: 'comms',
                level: 'error',
                message: '机组遥测中断',
                at: at - 58_000,
                recoveredAt: null,
              },
            ]
          : index === 3
            ? [
                {
                  id: 'limit',
                  level: 'warning',
                  message: '本地功率限制生效',
                  at: at - 95_000,
                  acknowledgedAt: null,
                },
                { id: 'local', level: 'info', message: '切换至就地控制', at: at - 7 * 60_000 },
                {
                  id: 'wind',
                  level: 'warning',
                  message: '风速信号短时波动',
                  at: at - 24 * 60_000,
                  acknowledgedAt: null,
                },
                { id: 'test', level: 'info', message: '班次例行检查完成', at: at - 63 * 60_000 },
              ]
            : index === 1
              ? [{ id: 'gust', level: 'info', message: '阵风预警已恢复', at: at - 34 * 60_000 }]
              : [],
    },
    reason: index === 4 ? '遥测超时' : index === 3 ? '本地接管' : '远程就绪',
    quality: index === 4 ? 'NOT_COLLECTED' : 'GOOD',
    authorized: { P: index === 0, Q: index === 0 },
    allocatedKw: null,
    allocatedKvar: null,
  }))
  const state = {
    enabled: false,
    automatic: false,
    strategies: { agc: false, avc: false, pfr: false, inr: false, pvr: false },
    controlDevices: devices.filter(({ ready }) => ready).map(({ id }) => id),
    targetKw: null,
    targetKvar: null,
    measuredKw: sum(devices, 'measuredKw'),
    measuredKvar: sum(devices, 'measuredKvar'),
    frequencyHz: 49.98,
    metMast: { windSpeed: 8.3, direction: 238, temperature: 12.6 },
    feedback: null,
    history: trajectory(at, 4820, 4860, null),
    devices,
  }
  return { ...state, telemetry: { initial: energySnapshot(state, at), changes: [] } }
}

function sum(devices: readonly EnergyDevice[], key: 'measuredKw' | 'measuredKvar') {
  return devices
    .filter(({ communicating }) => communicating)
    .reduce((total, unit) => total + unit[key], 0)
}
const bad = (message: string, status = 400) => ({ message, status })
const unitLimit = (unit: EnergyDevice) => unit.monitor.limitKw ?? energyUnitTargetLimits.P.max
function isChannel(value: unknown): value is EnergyChannel {
  return value === 'P' || value === 'Q'
}

const monitorRemoteAvailable = (unit: EnergyDevice) =>
  deviceControlReachable(unit) && !unit.monitor.localControl
const remoteAvailable = (unit: EnergyDevice) => unit.ready && monitorRemoteAvailable(unit)

function setRunning(state: EnergyState, unit: EnergyDevice, running: boolean, at: number) {
  if (running === unit.monitor.running) return
  if (!running) {
    unit.monitor.resumeKw = unit.measuredKw
    unit.monitor.resumeKvar = unit.measuredKvar
  }
  unit.monitor.running = running
  unit.monitor.gridConnected = running
  unit.measuredKw = running ? Math.min(unitLimit(unit), unit.monitor.resumeKw) : 0
  unit.measuredKvar = running ? unit.monitor.resumeKvar : 0
  state.measuredKw = Math.round(sum(state.devices, 'measuredKw') * 10) / 10
  state.measuredKvar = Math.round(sum(state.devices, 'measuredKvar') * 10) / 10
  captureEnergyChange(state, at, 'P', false, [unit.id])
  captureEnergyChange(state, at, 'Q', false, [unit.id])
  captureEnergyChange(state, at, 'condition', false, [unit.id])
}

export function settleEnergyRestarts(state: EnergyState, now = Date.now()) {
  const due = state.devices
    .filter((unit) => unit.monitor.restartAt != null && unit.monitor.restartAt <= now)
    .sort((a, b) => a.monitor.restartAt! - b.monitor.restartAt!)
  for (const unit of due) {
    const at = unit.monitor.restartAt!
    delete unit.monitor.restartAt
    if (monitorRemoteAvailable(unit)) setRunning(state, unit, true, at)
  }
}

export function applyEnergyOperation(state: EnergyState, op: EnergyOperation, at = Date.now()) {
  settleEnergyRestarts(state, at)
  switch (op?.action) {
    case 'set-enabled':
      if (typeof op.enabled !== 'boolean') return bad('控制使能参数无效。')
      state.enabled = op.enabled
      return
    case 'set-automatic':
      if (typeof op.enabled !== 'boolean') return bad('自动投入参数无效。')
      if (op.enabled && !state.controlDevices.length) return bad('请先选择控制机组。', 409)
      if (op.enabled && !state.automatic) captureEnergyChange(state, at, 'clear')
      state.automatic = op.enabled
      return
    case 'set-strategy':
      if (!energyStrategies.some(({ id }) => id === op.strategy) || typeof op.enabled !== 'boolean')
        return bad('控制策略参数无效。')
      state.strategies[op.strategy] = op.enabled
      return
    case 'set-control-devices':
      if (state.automatic) return bad('退出自动投入后才能修改控制机组。', 409)
      if (
        !Array.isArray(op.devices) ||
        op.devices.some((id) => !state.devices.some((unit) => unit.id === id))
      )
        return bad('控制机组清单无效。')
      state.controlDevices = [...new Set(op.devices)]
      return
    case 'set-device-enabled': {
      const unit = state.devices.find(({ id }) => id === op.device)
      if (!unit || !isChannel(op.channel) || typeof op.enabled !== 'boolean')
        return bad('机组、通道或授权参数无效。')
      if (
        op.enabled &&
        ((!state.enabled && unit.generationMode !== 'manual') || !remoteAvailable(unit))
      )
        return bad('机组不可控或尚未退出投入，不能新增授权。', 409)
      unit.authorized[op.channel] = op.enabled
      return
    }
    case 'set-unit-engaged': {
      const unit = state.devices.find(({ id }) => id === op.device)
      if (!unit || typeof op.engaged !== 'boolean') return bad('机组或投入参数无效。')
      if (!remoteAvailable(unit)) return bad('机组不可控，不能切换投入。', 409)
      unit.generationMode = op.engaged ? 'follow-farm' : 'manual'
      return
    }
    case 'set-unit-mode': {
      const unit = state.devices.find(({ id }) => id === op.device)
      if (!unit || !energyUnitModes.some(({ id }) => id === op.mode))
        return bad('机组或发电模式无效。')
      if (!remoteAvailable(unit)) return bad('机组不可控，不能切换发电模式。', 409)
      unit.generationMode = op.mode
      return
    }
    case 'acknowledge-device-alarm': {
      const unit = state.devices.find(({ id }) => id === op.device)
      const event = unit?.monitor.alarms.find(({ id, at }) => id === op.eventId && at === op.at)
      if (event?.level !== 'warning') return bad('未找到对应告警。', 404)
      event.acknowledgedAt ??= Math.max(event.at, at)
      return
    }
    case 'set-device-control-mode': {
      const unit = state.devices.find(({ id }) => id === op.device)
      if (!unit || !deviceControlModes.some(({ id }) => id === op.mode))
        return bad('机组或控制模式无效。')
      if (!deviceControlReachable(unit)) return bad('机组失联或正在重启，不能切换控制模式。', 409)
      unit.monitor.localControl = op.mode === 'local'
      unit.generationMode = op.mode === 'follow-farm' ? 'follow-farm' : 'manual'
      return
    }
    case 'restart-unit': {
      const unit = state.devices.find(({ id }) => id === op.device)
      if (!unit || !monitorRemoteAvailable(unit) || !unit.monitor.running)
        return bad('仅运行中且远控就绪的机组可模拟重启。', 409)
      setRunning(state, unit, false, at)
      unit.monitor.restartAt = at + 5000
      return
    }
    case 'set-unit-running':
    case 'set-unit-limit':
    case 'set-unit-angle': {
      const unit = state.devices.find(({ id }) => id === op.device)
      if (!unit) return bad('机组不存在。')
      if (!monitorRemoteAvailable(unit)) return bad('需要通信正常且可远程操作。', 409)
      if (op.action === 'set-unit-angle') {
        if (op.axis !== 'pitch' && op.axis !== 'yaw') return bad('角度项无效。')
        if (unit.monitor.running || unit.generationMode !== 'manual')
          return bad('仅停机且处于单机手动时可调整模拟角度。', 409)
        const { min, max } = deviceAngleLimits[op.axis]
        if (!Number.isFinite(op.degrees) || op.degrees < min || op.degrees > max)
          return bad('角度超出 Mock 范围。')
        unit.monitor[op.axis === 'pitch' ? 'pitchDeg' : 'yawDeg'] = op.degrees
        captureEnergyChange(state, at, op.axis, false, [unit.id])
      } else if (op.action === 'set-unit-running') {
        if (typeof op.running !== 'boolean') return bad('运行状态无效。')
        setRunning(state, unit, op.running, at)
      } else {
        if (
          op.limitKw !== null &&
          (!Number.isFinite(op.limitKw) ||
            op.limitKw < 0 ||
            op.limitKw > energyUnitTargetLimits.P.max)
        )
          return bad('限功率目标超出 Mock 范围。')
        unit.monitor.limitKw = op.limitKw
        captureEnergyChange(state, at, 'condition', false, [unit.id])
        if (unit.measuredKw > unitLimit(unit)) {
          unit.measuredKw = unitLimit(unit)
          state.measuredKw = Math.round(sum(state.devices, 'measuredKw') * 10) / 10
          captureEnergyChange(state, at, 'P', false, [unit.id])
        }
      }
      return
    }
    case 'release-unit-target': {
      const unit = state.devices.find((d) => d.id === op.device)
      if (!unit || !remoteAvailable(unit) || !isChannel(op.channel) || !unit.authorized[op.channel])
        return bad('设备或通道不可用。', 409)
      const key = op.channel === 'P' ? 'allocatedKw' : 'allocatedKvar'
      if (unit[key] === null || unit.generationMode !== 'manual')
        return bad('当前无单机手动覆盖。', 409)
      unit[key] = null
      return
    }
    case 'set-unit-target': {
      const unit = state.devices.find(({ id }) => id === op.device)
      if (!unit || !isChannel(op.channel)) return bad('机组或目标通道无效。')
      if (
        !remoteAvailable(unit) ||
        !unit.monitor.running ||
        unit.generationMode !== 'manual' ||
        !unit.authorized[op.channel]
      )
        return bad('需要机组就绪、运行、退出投入及对应通道授权。', 409)
      const { min, max } = energyUnitTargetLimits[op.channel]
      if (!Number.isFinite(op.target) || op.target < min || op.target > max)
        return bad('单机目标值超出范围。')
      if (op.channel === 'P' && op.target > unitLimit(unit))
        return bad('目标高于当前机组限功率值。', 409)
      const key = op.channel === 'P' ? 'measuredKw' : 'measuredKvar'
      const allocated = op.channel === 'P' ? 'allocatedKw' : 'allocatedKvar'
      unit[key] = unit[allocated] = op.target
      state[key] = Math.round(sum(state.devices, key) * 10) / 10
      captureEnergyChange(state, at, op.channel, false, [unit.id], op.target)
      return
    }
    case 'set-target': {
      if (state.automatic) return bad('退出全场自动投入后才能提交手工目标。', 409)
      if (!isChannel(op.channel)) return bad('目标通道无效。')
      const { min, max } = energyTargetLimits[op.channel]
      if (!Number.isFinite(op.target) || op.target < min || op.target > max)
        return bad('目标值超出范围。')
      const key = op.channel === 'P' ? 'measuredKw' : 'measuredKvar'
      const targetKey = op.channel === 'P' ? 'targetKw' : 'targetKvar'
      const allocatedKey = op.channel === 'P' ? 'allocatedKw' : 'allocatedKvar'
      const participants = state.devices.filter(
        (unit) =>
          state.controlDevices.includes(unit.id) &&
          remoteAvailable(unit) &&
          unit.monitor.running &&
          unit.generationMode === 'follow-farm' &&
          unit.authorized[op.channel],
      )
      const before = state[key]
      if (participants.length === 0) {
        state.feedback = {
          status: 'blocked',
          target: op.target,
          channel: op.channel,
          actual: before,
          units: 0,
          at,
        }
        return
      }
      const fixed = before - sum(participants, key)
      const low = op.channel === 'P' ? 0 : -1000
      const cap = (unit: EnergyDevice) => (op.channel === 'P' ? unitLimit(unit) : 1000)
      const byCapacity = [...participants].sort((a, b) => cap(a) - cap(b))
      const totalMax = participants.reduce((sum, item) => sum + cap(item), 0)
      let remaining = Math.min(totalMax, Math.max(low * participants.length, op.target - fixed))
      for (const [i, unit] of byCapacity.entries()) {
        const rounded = Math.round((remaining * 10) / (participants.length - i)) / 10
        const next = Math.min(cap(unit), Math.max(low, rounded))
        unit[allocatedKey] = unit[key] = next
        remaining -= next
      }
      state[targetKey] = op.target
      state[key] = Math.round(sum(state.devices, key) * 10) / 10
      captureEnergyChange(
        state,
        at,
        op.channel,
        true,
        participants.map(({ id }) => id),
      )
      if (op.channel === 'P') state.history = trajectory(at, before, state.measuredKw, op.target)
      state.feedback = {
        status: Math.abs(state[key] - op.target) <= 0.05 ? 'applied' : 'limited',
        channel: op.channel,
        target: op.target,
        actual: state[key],
        units: participants.length,
        at,
      }
      return
    }
    default:
      return bad('未知的 Mock 控制操作。')
  }
}
