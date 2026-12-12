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
  | 'data-generator'
export interface ModuleSummary {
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

export interface EnergyState {
  enabled: boolean
  targetKw: number
  measuredKw: number
  frequencyHz: number
  updatedAt: string | null
  progress: 'PENDING' | 'ACCEPTED' | 'APPLIED' | 'FAILED' | 'UNKNOWN' | null
  history: { time: string; targetKw: number; measuredKw: number }[]
  devices: {
    id: string
    quality: 'GOOD' | 'NOT_COLLECTED'
    authorized: { P: boolean; Q: boolean }
    allocatedKw: number
    measuredKw: number
  }[]
}
export type EnergyOperation =
  | { action: 'set-enabled'; enabled: boolean }
  | { action: 'set-device-enabled'; device: string; channel: 'P' | 'Q'; enabled: boolean }
  | { action: 'set-target'; mode: 'AGC'; targetKw: number }
