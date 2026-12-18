import type { FarmSnapshot } from '../api/deviceOverview'
import {
  deviceMonitorReading,
  deviceMonitorWindow,
  withDemoGridRequests,
} from '../domain/deviceOverview'
import { energyWindow, type EnergyOverviewMinutes } from '../domain/energyTelemetry'
import type { EnergyState } from '../domain/workbench'
import { extendOverviewDemoFrame, overviewDemoFleetForSession } from './deviceOverviewFleet'
import { settleEnergyRestarts } from './energyConsole'

export function monitoringFleet(farm: string, state: EnergyState) {
  const extra = overviewDemoFleetForSession(farm, state.telemetry.initial.at)
  settleEnergyRestarts(state)
  settleEnergyRestarts(extra)
  return extra
}

export function monitorSnapshot(
  state: EnergyState,
  farm: string,
  minutes: EnergyOverviewMinutes,
  at: number,
): FarmSnapshot {
  const extra = monitoringFleet(farm, state)
  const devices = [...state.devices, ...extra.devices]
  const frames = withDemoGridRequests(
    energyWindow(state.telemetry, at, minutes).map((sample) =>
      extendOverviewDemoFrame(sample, extra),
    ),
  )
  const frame = frames[frames.length - 1]!
  return {
    farm,
    minutes,
    devices,
    automatic: state.automatic,
    strategies: state.strategies,
    frame,
    trend: frames.map(({ at, farm }) => ({ at, farm })),
    readings: Object.fromEntries(
      devices.map((u) => [u.id, deviceMonitorReading(frame, u.id, state.telemetry.initial.at, u)]),
    ),
    sources: Object.fromEntries(
      devices.map((unit) => [
        unit.id,
        {
          quality: unit.quality,
          timestamp:
            unit.communicating && unit.quality === 'GOOD' ? new Date(frame.at).toISOString() : null,
        },
      ]),
    ),
    writable: false,
    config_hash: null,
  }
}

export function monitorDetail(state: EnergyState, farm: string, device: string, at: number) {
  const extra = monitoringFleet(farm, state)
  const source = extra.devices.some((u) => u.id === device) ? extra : state
  const unit = source.devices.find((u) => u.id === device)
  if (!unit) return
  const detail = deviceMonitorWindow(source.telemetry, device, at, unit)
  const { at: _, ...role_values } = detail[detail.length - 1]!
  return { unit, detail, role_values }
}
