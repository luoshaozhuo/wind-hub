import type { MonitorSnapshot } from '../api/deviceOverview'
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
  device: string,
): MonitorSnapshot {
  const extra = monitoringFleet(farm, state)
  const devices = [...state.devices, ...extra.devices]
  const at = Math.floor(Date.now() / 1000) * 1000
  const frames = withDemoGridRequests(
    energyWindow(state.telemetry, at, minutes).map((sample) =>
      extendOverviewDemoFrame(sample, extra),
    ),
  )
  const frame = frames[frames.length - 1]!
  const source = extra.devices.some((u) => u.id === device) ? extra : state
  const unit = source.devices.find((u) => u.id === device)
  return {
    farm,
    minutes,
    device,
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
    detail: unit ? deviceMonitorWindow(source.telemetry, device, at, unit) : [],
    writable: false,
    config_hash: null,
    operations: {},
  }
}
