import { energySnapshot, captureEnergyChange } from '../domain/energyTelemetry'
import {
  energyModes,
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
    communicating: index < 4,
    ready: index < 3,
    generationMode: 'follow-farm',
    reason: index === 4 ? '遥测超时' : index === 3 ? '本地接管' : '远程就绪',
    quality: index === 4 ? 'NOT_COLLECTED' : 'GOOD',
    authorized: { P: index === 0, Q: index === 0 },
    allocatedKw: null,
    allocatedKvar: null,
  }))
  const state = {
    enabled: false,
    mode: 'free' as const,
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
function isChannel(value: unknown): value is EnergyChannel {
  return value === 'P' || value === 'Q'
}

export function applyEnergyOperation(state: EnergyState, op: EnergyOperation, at = Date.now()) {
  switch (op?.action) {
    case 'set-enabled':
      if (typeof op.enabled !== 'boolean') return bad('控制使能参数无效。')
      if (state.enabled && !op.enabled && state.mode === 'manual')
        captureEnergyChange(state, at, 'clear')
      state.enabled = op.enabled
      return
    case 'set-mode':
      if (!energyModes.some(({ id }) => id === op.mode)) return bad('控制模式无效。')
      if (state.mode === 'manual' && op.mode !== 'manual') captureEnergyChange(state, at, 'clear')
      state.mode = op.mode
      return
    case 'set-device-enabled': {
      const unit = state.devices.find(({ id }) => id === op.device)
      if (!unit || !isChannel(op.channel) || typeof op.enabled !== 'boolean')
        return bad('机组、通道或授权参数无效。')
      if (op.enabled && (!state.enabled || !unit.communicating || !unit.ready))
        return bad('全场未启用或机组不可控，不能新增授权。', 409)
      unit.authorized[op.channel] = op.enabled
      return
    }
    case 'set-unit-mode': {
      const unit = state.devices.find(({ id }) => id === op.device)
      if (!unit || !energyUnitModes.some(({ id }) => id === op.mode))
        return bad('机组或发电模式无效。')
      if (!state.enabled || !unit.communicating || !unit.ready)
        return bad('全场未启用或机组不可控，不能切换发电模式。', 409)
      unit.generationMode = op.mode
      return
    }
    case 'set-unit-target': {
      const unit = state.devices.find(({ id }) => id === op.device)
      if (!unit || !isChannel(op.channel)) return bad('机组或目标通道无效。')
      if (
        !state.enabled ||
        !unit.communicating ||
        !unit.ready ||
        unit.generationMode !== 'manual' ||
        !unit.authorized[op.channel]
      )
        return bad('需要全场启用、机组就绪、单机手动及对应通道授权。', 409)
      const { min, max } = energyUnitTargetLimits[op.channel]
      if (!Number.isFinite(op.target) || op.target < min || op.target > max)
        return bad('单机目标值超出范围。')
      const key = op.channel === 'P' ? 'measuredKw' : 'measuredKvar'
      const allocated = op.channel === 'P' ? 'allocatedKw' : 'allocatedKvar'
      unit[key] = unit[allocated] = op.target
      state[key] = Math.round(sum(state.devices, key) * 10) / 10
      captureEnergyChange(state, at, op.channel, false, [unit.id])
      return
    }
    case 'set-target': {
      if (!state.enabled || state.mode !== 'manual')
        return bad('仅在全场控制已启用且处于手动模式时允许提交目标。', 409)
      if (!isChannel(op.channel)) return bad('目标通道无效。')
      const { min, max } = energyTargetLimits[op.channel]
      if (!Number.isFinite(op.target) || op.target < min || op.target > max)
        return bad('目标值超出范围。')
      const key = op.channel === 'P' ? 'measuredKw' : 'measuredKvar'
      const targetKey = op.channel === 'P' ? 'targetKw' : 'targetKvar'
      const allocatedKey = op.channel === 'P' ? 'allocatedKw' : 'allocatedKvar'
      const participants = state.devices.filter(
        (unit) =>
          unit.communicating &&
          unit.ready &&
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
      const high = op.channel === 'P' ? 3000 : 1000
      const available = Math.min(
        high * participants.length,
        Math.max(low * participants.length, op.target - fixed),
      )
      let assigned = 0
      for (const [i, unit] of participants.entries()) {
        const cumulative = Math.round((available * (i + 1) * 10) / participants.length) / 10
        unit[allocatedKey] = unit[key] = Math.round((cumulative - assigned) * 10) / 10
        assigned = cumulative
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
