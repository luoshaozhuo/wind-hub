import { sampleEnergyFrame, type EnergyFrame, type EnergyTelemetry } from './energyTelemetry'
import { summarizeFarmDevices } from './energyFarmOverview'
import type { EnergyDevice } from './workbench'

export type DeviceMonitorAlarm = {
  id: string
  message: string
  at: number
} & (
  | { level: 'error'; recoveredAt: number | null }
  | { level: 'warning'; acknowledgedAt: number | null }
  | { level: 'info' }
)
export type DeviceMonitorEvent = DeviceMonitorAlarm & { device: string }

export function latestOutstandingEvents(units: readonly EnergyDevice[]) {
  const events = units
    .flatMap(({ id: device, monitor }) => monitor.alarms.map((alarm) => ({ ...alarm, device })))
    .filter(({ at }) => Number.isFinite(at))
    .sort((left, right) => right.at - left.at)
  return {
    faults: events
      .filter((event) => event.level === 'error' && event.recoveredAt === null)
      .slice(0, 10),
    alarms: events
      .filter((event) => event.level === 'warning' && event.acknowledgedAt === null)
      .slice(0, 10),
  }
}
export type DeviceMonitorState = {
  gridConnected: boolean
  running: boolean
  limitKw: number | null
  yawDeg: number
  pitchDeg: number
  alarms: DeviceMonitorAlarm[]
  resumeKw: number
  resumeKvar: number
}
export type DeviceMonitorFrame = {
  at: number
  powerKw: number | null
  reactiveKvar: number | null
  pitchDeg: number | null
  yawDeg: number | null
  windSpeed: number | null
}

export const deviceAngleLimits = { pitch: { min: 0, max: 90 }, yaw: { min: -180, max: 180 } }
export const summarizeEquipment = (units: readonly EnergyDevice[], frame?: EnergyFrame | null) => ({
  online: units.filter((u) => u.communicating).length,
  connected: units.filter((u) => u.communicating && u.monitor.gridConnected).length,
  total: units.length,
  wind: summarizeFarmDevices(
    units.map((unit) => ({
      ...unit,
      nacelleWindSpeed: frame?.units[unit.id]?.[2] ?? unit.nacelleWindSpeed,
    })),
  ).wind,
})

export function deviceMonitorWindow(
  telemetry: EnergyTelemetry,
  id: string,
  end: number,
): DeviceMonitorFrame[] {
  return Array.from({ length: 61 }, (_, i) => {
    const at = end - (60 - i) * 1000
    const unit = sampleEnergyFrame(telemetry, at).units[id]
    return {
      at,
      powerKw: unit?.[0] ?? null,
      reactiveKvar: unit?.[1] ?? null,
      windSpeed: unit?.[2] ?? null,
      pitchDeg: unit?.[3] ?? null,
      yawDeg: unit?.[4] ?? null,
    }
  })
}

function medianWind(frame: EnergyFrame) {
  const samples = Object.values(frame.units)
    .map((values) => values[2])
    .filter((value): value is number => typeof value === 'number')
    .sort((left, right) => left - right)
  const at = (samples.length - 1) / 2
  return samples.length ? (samples[Math.ceil(at)]! + samples[Math.floor(at)]!) / 2 : null
}

export function withDemoGridRequests(frames: readonly EnergyFrame[]): EnergyFrame[] {
  return frames.map((frame) => ({
    ...frame,
    // Incoming supervisory samples in the demo, not dispatch or device acknowledgments.
    farm: [
      frame.farm[0] ?? null,
      frame.farm[1] ?? null,
      medianWind(frame),
      frame.farm[3] ?? null,
      Math.round(5000 + 330 * Math.sin(Math.floor(frame.at / 90_000) / 3)),
      Math.round(300 + 65 * Math.cos(Math.floor(frame.at / 70_000) / 3)),
    ],
  }))
}
