import { resource } from './resource'
import { API_BASE, ApiError } from './client'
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
}

const endpoint = '/api/v1/monitoring/overview'
async function request(query: URLSearchParams, init: RequestInit) {
  const response = await fetch(API_BASE + endpoint + '?' + query, {
    ...init,
    signal: init.signal
      ? AbortSignal.any([init.signal, AbortSignal.timeout(6000)])
      : AbortSignal.timeout(6000),
    cache: 'no-store',
  })
  const result = await response.json().catch(() => null)
  if (!response.ok || !result)
    throw new ApiError(
      result?.error?.message ?? '设备监控服务不可用，请稍后重试。',
      response.status,
    )
  return result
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
  if (device) query.set('device_ids', device)
  const data = await resource<MonitorSnapshot>('monitor?' + query, undefined, signal)
  if (
    data.farm !== farm ||
    data.minutes !== minutes ||
    data.device !== device ||
    !Number.isFinite(data.frame?.at) ||
    !Array.isArray(data.devices) ||
    !Array.isArray(data.trend) ||
    !Array.isArray(data.detail) ||
    !data.sources ||
    !data.readings
  )
    throw new Error('设备监控数据与当前查询不一致。')
  return data
}

export async function writeMonitor(farm: string, operation: MonitorOperation) {
  const result = await request(new URLSearchParams({ farm }), {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(operation),
  })
  if (
    result.farm !== farm ||
    result.device !== operation.device ||
    result.action !== operation.action ||
    result.status !== 'accepted'
  )
    throw new Error('操作结果未知，请先核对设备反馈。')
}
