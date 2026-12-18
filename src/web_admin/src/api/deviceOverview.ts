import { resource } from './resource'
import type { DeviceMonitorFrame } from '../domain/deviceOverview'
import type { EnergyFrame, EnergyOverviewMinutes } from '../domain/energyTelemetry'
import type { EnergyOperation, EnergyState } from '../domain/workbench'

export type MonitorOperation = Extract<
  EnergyOperation,
  {
    action:
      | 'set-device-control-mode'
      | 'restart-unit'
      | 'set-unit-running'
      | 'set-unit-limit'
      | 'set-unit-angle'
  }
>
export type MonitorSnapshot = Pick<EnergyState, 'devices' | 'automatic' | 'strategies'> & {
  farm: string
  minutes: EnergyOverviewMinutes
  device: string
  frame: EnergyFrame
  trend: Pick<EnergyFrame, 'at' | 'farm'>[]
  readings: Record<string, Omit<DeviceMonitorFrame, 'at'>>
  sources: Record<string, { quality: string; timestamp: string | null }>
  detail: DeviceMonitorFrame[]
  writable: boolean
  config_hash: string | null
  operations: Record<string, Partial<Record<CommandKind, string>>>
}

export type FarmSnapshot = Omit<MonitorSnapshot, 'operations' | 'detail' | 'device'>
export type DeviceSnapshot = {
  farm_id: string
  device_id: string
  config_hash: string | null
  role_values: Omit<DeviceMonitorFrame, 'at'>
  detail: DeviceMonitorFrame[]
  writable: boolean
  operations: MonitorSnapshot['operations'][string]
}
export async function readMonitor(
  farm: string,
  minutes: EnergyOverviewMinutes,
  device: string,
  signal: AbortSignal,
): Promise<MonitorSnapshot> {
  const end = Math.floor(Date.now() / 1000) * 1000 + 1000
  const query = new URLSearchParams({
    farm_id: farm,
    from: new Date(end - minutes * 60000).toISOString(),
    to: new Date(end).toISOString(),
  })
  const [data, unit] = await Promise.all([
    resource<FarmSnapshot>('monitor?' + query, undefined, signal),
    device
      ? resource<DeviceSnapshot>(
          'devices/' + encodeURIComponent(device) + '?' + query,
          undefined,
          signal,
        )
      : undefined,
  ])
  if (
    data.farm !== farm ||
    data.minutes !== minutes ||
    !Number.isFinite(data.frame?.at) ||
    !Array.isArray(data.devices) ||
    !Array.isArray(data.trend) ||
    !data.sources ||
    !data.readings
  )
    throw new Error('设备监控数据与当前查询不一致。')
  if (
    device &&
    (!unit ||
      unit.farm_id !== farm ||
      unit.device_id !== device ||
      !data.devices.some((d) => d.id === device) ||
      unit.config_hash !== data.config_hash ||
      !Array.isArray(unit.detail) ||
      !unit.role_values ||
      !unit.operations)
  )
    throw Error('设备详情与当前风场、设备或配置版本不匹配。')
  return {
    ...data,
    device,
    detail: unit?.detail ?? [],
    readings: unit ? { ...data.readings, [device]: unit.role_values } : data.readings,
    writable: unit ? unit.writable === true && data.writable === true : data.writable,
    operations: unit ? { [device]: unit.operations } : {},
  }
}

type CommandKind = 'start' | 'stop' | 'restart' | 'mode' | 'limit' | 'release' | 'pitch' | 'yaw'
export type Command = {
  farm_id: string
  device_id: string
  operation_id: string
  value: number | string | null
  expires_at: string
  config_hash: string
}
export type CommandCheck = {
  confirmation_id: string
  expires_at: string
  farm_id: string
  version: string
  count: number
  targets: { device_id: string; operation_id: string; observed_at: string; current: string }[]
}
export type CommandResult = {
  command_id: string
  device_id: string
  farm_id: string
  protocol_state: string
  feedback_state: string
  state: string
}
function intent(op: MonitorOperation): [CommandKind, Command['value']] {
  switch (op.action) {
    case 'set-unit-running':
      return [op.running ? 'start' : 'stop', null]
    case 'restart-unit':
      return ['restart', null]
    case 'set-device-control-mode':
      return ['mode', op.mode]
    case 'set-unit-limit':
      return [op.limitKw === null ? 'release' : 'limit', op.limitKw]
    case 'set-unit-angle':
      return [op.axis, op.degrees]
  }
}
export async function prepareCommand(snapshot: MonitorSnapshot, operation: MonitorOperation) {
  const [kind, value] = intent(operation)
  const operation_id = snapshot.operations?.[operation.device]?.[kind]
  if (
    !snapshot.writable ||
    !operation_id ||
    !snapshot.config_hash ||
    snapshot.device !== operation.device
  )
    throw Error('设备未授权或缺少已生效操作配置。')
  const payload: Command = {
    farm_id: snapshot.farm,
    device_id: operation.device,
    operation_id,
    value,
    expires_at: new Date(Date.now() + 30000).toISOString(),
    config_hash: snapshot.config_hash,
  }
  const check = await resource<CommandCheck>('confirmations', {
    action: 'commands',
    farm_id: snapshot.farm,
    base_digest: snapshot.config_hash,
    payload,
  })
  const target = check.targets[0]
  if (
    !check.confirmation_id ||
    check.farm_id !== snapshot.farm ||
    check.version !== snapshot.config_hash ||
    check.count !== 1 ||
    check.targets.length !== 1 ||
    target.device_id !== operation.device ||
    target.operation_id !== operation_id ||
    !target.observed_at ||
    !target.current
  )
    throw Error('核对单与当前设备或操作不一致。')
  return { payload, check, target }
}
