import type { ModuleState } from './workbench'

export type WindFarmOption = { id: string; name: string }

export type ConfigModuleState = {
  id: string
  name: string
  host: string
  state: ModuleState
  configHash: string | null
  lastKnownHash: string | null
}

export type ConfigurationSnapshot = {
  connected: boolean
  softwareVersion: string | null
  databaseVersion: number | null
  configHash: string | null
  modules: ConfigModuleState[]
}

export type ConfigUpdateResult = {
  id: string
  name: string
  result: 'updated' | 'current' | 'skipped'
  detail: string
}

export const normalizeFarmId = (input: string) => input.trim().toLowerCase()
export const validFarmId = (id: string) => /^[a-z0-9][a-z0-9._-]{0,63}$/.test(id)
