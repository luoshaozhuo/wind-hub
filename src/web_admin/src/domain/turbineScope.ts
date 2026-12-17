import { analysisDevices } from './workbench'

export const workbenchTurbines = [...analysisDevices, 'WTG-04'] as const

export const workbenchGroups = [
  { id: 'A01', devices: [analysisDevices[0], analysisDevices[1]] },
  { id: 'B01', devices: [analysisDevices[2], workbenchTurbines[3]] },
] as const

export function workbenchScopeDevices(scope: string): readonly string[] {
  if (scope === 'all') return workbenchTurbines
  return (
    workbenchGroups.find(({ id }) => 'group:' + id === scope)?.devices ??
    (workbenchTurbines.some((id) => id === scope) ? [scope] : [])
  )
}

export type TurbineTrendSeries = {
  pointId: string
  unit: string
  axisGroup?: string
  dashed?: boolean
  data: readonly [number, number | null][]
}
