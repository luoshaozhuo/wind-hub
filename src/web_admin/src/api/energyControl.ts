import { ApiError } from './client'
import type { EnergyOperation } from '../domain/workbench'
import { resource } from './resource'

export function energyIntent(farm_id: string, op: EnergyOperation, now = Date.now()) {
  const request_id = crypto.randomUUID()
  const base = { farm_id, request_id }
  switch (op.action) {
    case 'set-enabled':
      return {
        action: 'energy.enable',
        payload: {
          ...base,
          scope: 'CONTROL_SCOPE_SERVICE',
          channel: 'CONTROL_CHANNEL_BOTH',
          enabled: op.enabled,
        },
      }
    case 'set-strategy':
      return {
        action: 'energy.enable',
        payload: {
          ...base,
          scope: 'CONTROL_SCOPE_MODE',
          control_mode: 'CONTROL_MODE_' + op.strategy.toUpperCase(),
          channel:
            'CONTROL_CHANNEL_' + (op.strategy === 'avc' || op.strategy === 'pvr' ? 'Q' : 'P'),
          enabled: op.enabled,
        },
      }
    case 'set-device-enabled':
      return {
        action: 'energy.enable',
        payload: {
          ...base,
          scope: 'CONTROL_SCOPE_DEVICE',
          device_id: op.device,
          channel: 'CONTROL_CHANNEL_' + op.channel,
          enabled: op.enabled,
        },
      }
    case 'set-target':
    case 'set-unit-target':
    case 'release-unit-target': {
      const active = op.channel === 'P'
      const release = op.action === 'release-unit-target'
      if (!release && !Number.isFinite(op.target)) throw Error('目标数值无效。')
      return {
        action: 'energy.target',
        payload: {
          ...base,
          ...('device' in op ? { device_id: op.device } : {}),
          release,
          control_mode: active ? 'CONTROL_MODE_AGC' : 'CONTROL_MODE_AVC',
          ...(!release
            ? { target: active ? { p_agc_kw: op.target } : { q_avc_kvar: op.target } }
            : {}),
          target_timestamp: new Date(now).toISOString(),
          expires_at: new Date(now + 30000).toISOString(),
        },
      }
    }
    default:
      throw Error('操作不属于能量管理运行接口。')
  }
}
type Check = {
  confirmation_id: string
  expires_at: string
  farm_id: string
  request_id: string
  config_hash: string
  targets: string[]
}
export async function preflightEnergy(farm: string, operation: EnergyOperation, hash: string) {
  const { action, payload } = energyIntent(farm, operation)
  const check = await resource<Check>('confirmations', { action, payload })
  const target = 'device' in operation ? operation.device : farm
  if (
    !hash ||
    check.config_hash !== hash ||
    !check.confirmation_id ||
    check.farm_id !== farm ||
    check.request_id !== payload.request_id ||
    check.targets?.length !== 1 ||
    check.targets[0] !== target ||
    !(Date.parse(check.expires_at) > Date.now())
  )
    throw Error('控制范围或配置已变化，请重新核对。')
  return { action, payload, check }
}
export type CheckedEnergy = Awaited<ReturnType<typeof preflightEnergy>>
type Receipt = {
  accepted: boolean
  request_id: string
  message: string
  accepted_target?: Record<string, number>
  target_valid?: boolean
  effective_enabled?: boolean
}
export async function sendEnergy({ action, payload, check }: CheckedEnergy) {
  if (!(Date.parse(check.expires_at) > Date.now())) throw Error('控制核对已过期，请重新核对。')
  const result = await resource<Receipt>(
    action === 'energy.enable' ? 'energy/enable' : 'energy/target',
    { ...payload, confirmation_id: check.confirmation_id },
    undefined,
    'POST',
    payload.request_id,
  ).catch((error: unknown) => {
    if (
      error instanceof ApiError &&
      error.status >= 400 &&
      error.status < 500 &&
      error.status !== 408
    )
      throw error
    throw Error(
      '请求 ' + payload.request_id + ' 的受理结果未知，请核查操作记录和现场反馈，勿重复下发。',
    )
  })
  if (result.request_id !== payload.request_id || result.accepted !== true)
    throw Error(result.message || '未获得有效受理回执，请核查当前状态。')
  if ('enabled' in payload && result.effective_enabled !== payload.enabled)
    throw Error('实际使能状态与申请不符。')
  if ('release' in payload && result.target_valid !== !payload.release)
    throw Error('目标有效性与申请不符，请核查反馈。')
  if ('release' in payload) {
    const accepted = result.accepted_target
    if (
      payload.release
        ? accepted !== undefined
        : !accepted ||
          Object.keys(accepted).length !== 1 ||
          !payload.target ||
          Object.entries(payload.target).some(([k, v]) => accepted[k] !== v)
    )
      throw Error('受理目标与申请不一致，请核查设备反馈。')
  }
  return result
}
