import type { EnergyTelemetry } from './energyTelemetry'
import type { DeviceControlMode, DeviceMonitorState } from './deviceOverview'
import type { DisplayRuntime } from './overview'

export type ModuleState = DisplayRuntime | 'degraded'
export type ModuleId =
  | 'configuration'
  | 'collector'
  | 'sink'
  | 'storage'
  | 'commander'
  | 'gateway-g1'
  | 'gateway-g2'
  | 'energy-manager'
  | 'energy-evaluator'
  | 'data-generator'
export interface ModuleSummary {
  historyCache?: {
    limit: number
    used: number
    seconds: number
    coverage: number | null
    sampledAt: string
  } | null
  id: ModuleId
  name: string
  hostId?: string
  role: string
  state: ModuleState
  configHash: string | null
  manageable: boolean
}
export interface DeploymentCheck {
  id: string
  label: string
  status: 'ready' | 'blocked'
  detail: string
}
export interface DeploymentPreview {
  phase: 'plan' | 'validated' | 'applied'
  checks: DeploymentCheck[]
}
export interface OperationEntry {
  id: string
  label: string
  time: string
}
export interface AdminSnapshot {
  plan_digest?: string
  modules: ModuleSummary[]
  desiredConfigHash: string
  deployment: DeploymentPreview
  history: OperationEntry[]
}
export type AdminOperation =
  { action: 'start' | 'stop' | 'reload'; id: ModuleId } | { action: 'plan' | 'validate' | 'deploy' }

export type DataLevel = 'raw' | 'protocol' | 'business'
export interface SampleFilter {
  deviceId: string
  pointId: string
  level: DataLevel
  startTime: string
  endTime: string
}
export interface Sample {
  time: string
  value: number | string | null
  quality: 'GOOD' | 'BAD' | 'UNCERTAIN' | 'NOT_COLLECTED'
}
export interface SampleResult {
  filter: SampleFilter
  rows: Sample[]
  unit: string
  intervalSeconds: number
}
export const analysisDevices = ['WTG-01', 'WTG-02', 'WTG-03'] as const
export const analysisPoints = [
  { id: 'active_power', label: '有功功率', unit: 'kW' },
  { id: 'reactive_power', label: '无功功率', unit: 'kvar' },
  { id: 'grid_frequency', label: '电网频率', unit: 'Hz' },
] as const

export interface StorageStats {
  persistedRows: number
  bufferRows: number
  writeUnknown: number
  partitions: {
    topic: string
    partition: number
    lag: number
    lastConfirmedOffset: number
    blockReason: string
  }[]
}

export const energyModes = [
  { id: 'manual', label: '手动' },
  { id: 'free', label: '自由发电' },
  { id: 'agc-avc', label: 'AGC / AVC' },
  { id: 'pfr', label: '一次调频' },
  { id: 'inr', label: '惯量响应' },
] as const
export type EnergyMode = (typeof energyModes)[number]['id']
export const energyStrategies = [
  { id: 'agc', label: 'AGC' },
  { id: 'avc', label: 'AVC' },
  { id: 'pfr', label: '一次调频' },
  { id: 'inr', label: '惯量响应' },
  { id: 'pvr', label: '一次调压' },
] as const
export type EnergyStrategy = (typeof energyStrategies)[number]['id']
export type EnergyChannel = 'P' | 'Q'
export const energyUnitModes = [
  { id: 'follow-farm', label: '跟随全场' },
  { id: 'free', label: '自由发电' },
  { id: 'manual', label: '手动' },
] as const
export type EnergyUnitMode = (typeof energyUnitModes)[number]['id']
export const energyUnitTargetLimits = { P: { min: 0, max: 3000 }, Q: { min: -1000, max: 1000 } }
export const energyTargetLimits = { P: { min: 0, max: 9000 }, Q: { min: -3000, max: 3000 } }

export interface EnergyDevice {
  id: string
  group: string
  model: string
  ratedKw: number
  communicating: boolean
  ready: boolean
  generationMode: EnergyUnitMode
  monitor: DeviceMonitorState
  reason: string
  quality: 'GOOD' | 'NOT_COLLECTED'
  authorized: Record<EnergyChannel, boolean>
  nacelleWindSpeed: number
  allocatedKw: number | null
  allocatedKvar: number | null
  measuredKw: number
  measuredKvar: number
}
export interface EnergyFeedback {
  status: 'applied' | 'limited' | 'blocked'
  channel: EnergyChannel
  target: number
  actual: number
  units: number
  at: number
}
export interface EnergyState {
  enabled: boolean
  automatic: boolean
  strategies: Record<EnergyStrategy, boolean>
  controlDevices: string[]
  targetKw: number | null
  targetKvar: number | null
  measuredKw: number
  measuredKvar: number
  frequencyHz: number
  metMast: { windSpeed: number; direction: number; temperature: number }
  telemetry: EnergyTelemetry
  feedback: EnergyFeedback | null
  history: { time: string; targetKw: number | null; measuredKw: number }[]
  devices: EnergyDevice[]
}
export type EnergyOperation =
  | { action: 'set-enabled'; enabled: boolean }
  | { action: 'set-automatic'; enabled: boolean }
  | { action: 'set-strategy'; strategy: EnergyStrategy; enabled: boolean }
  | { action: 'set-control-devices'; devices: string[] }
  | { action: 'set-device-enabled'; device: string; channel: EnergyChannel; enabled: boolean }
  | { action: 'set-target'; channel: EnergyChannel; target: number }
  | { action: 'set-unit-engaged'; device: string; engaged: boolean }
  | { action: 'set-unit-mode'; device: string; mode: EnergyUnitMode }
  | { action: 'set-unit-target'; device: string; channel: EnergyChannel; target: number }
  | { action: 'release-unit-target'; device: string; channel: EnergyChannel }
  | { action: 'acknowledge-device-alarm'; device: string; eventId: string; at: number }
  | { action: 'set-device-control-mode'; device: string; mode: DeviceControlMode }
  | { action: 'restart-unit'; device: string }
  | { action: 'set-unit-running'; device: string; running: boolean }
  | { action: 'set-unit-limit'; device: string; limitKw: number | null }
  | { action: 'set-unit-angle'; device: string; axis: 'pitch' | 'yaw'; degrees: number }
