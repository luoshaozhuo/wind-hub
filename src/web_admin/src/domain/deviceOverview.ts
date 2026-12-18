import { sampleEnergyFrame, type EnergyFrame, type EnergyTelemetry } from './energyTelemetry'
import { summarizeFarmDevices } from './energyFarmOverview'
import type { EnergyDevice } from './workbench'

export type DeviceMonitorAlarm = {
  version?: number
  recording_id?: string | null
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
    faults: events.filter((event) => event.level === 'error' && event.recoveredAt === null),
    alarms: events.filter((event) => event.level === 'warning' && event.acknowledgedAt === null),
  }
}
export function recentDeviceEvents(events: readonly DeviceMonitorAlarm[]) {
  const sorted = events.filter(({ at }) => Number.isFinite(at)).sort((a, b) => b.at - a.at)
  return {
    faults: sorted
      .filter(
        (event): event is Extract<DeviceMonitorAlarm, { level: 'error' }> =>
          event.level === 'error',
      )
      .slice(0, 10),
    alarms: sorted
      .filter(
        (event): event is Extract<DeviceMonitorAlarm, { level: 'warning' }> =>
          event.level === 'warning',
      )
      .slice(0, 10),
  }
}

export function deviceControlReachable(unit: EnergyDevice | undefined) {
  return unit?.communicating === true && unit.monitor.restartAt == null
}

type DeviceSensorSeed = {
  rotorRpm: number
  coolantC: number
  vibrationMs2: number
  phase: number
}
export const deviceControlModes = [
  { id: 'local', label: '就地控制' },
  { id: 'follow-farm', label: '跟随全场' },
  { id: 'central', label: '中央监控' },
] as const
export type DeviceControlMode = (typeof deviceControlModes)[number]['id']
export function deviceControlMode(unit: EnergyDevice): DeviceControlMode {
  if (unit.monitor.localControl) return 'local'
  return unit.generationMode === 'follow-farm' ? 'follow-farm' : 'central'
}
export type DeviceMonitorState = {
  localControl?: boolean
  restartAt?: number
  gridConnected: boolean
  running: boolean
  limitKw: number | null
  yawDeg: number
  pitchDeg: number
  alarms: DeviceMonitorAlarm[]
  powerCurve?: readonly (readonly [windMs: number, powerKw: number])[]
  sensorSeed?: DeviceSensorSeed
  resumeKw: number
  resumeKvar: number
}
export const deviceMetrics = [
  { key: 'powerKw', label: '有功功率', unit: 'kW' },
  { key: 'pitchDeg', label: '叶片 1 桨距角', unit: '°' },
  { key: 'yawDeg', label: '偏航角', unit: '°' },
  { key: 'windSpeed', label: '风速', unit: 'm/s' },
  { key: 'reactiveKvar', label: '无功功率', unit: 'kvar' },
  { key: 'blade2Deg', label: '叶片 2 桨距角', unit: '°' },
  { key: 'blade3Deg', label: '叶片 3 桨距角', unit: '°' },
  { key: 'rotorRpm', label: '叶轮转速', unit: 'rpm' },
  { key: 'coolantC', label: '变流器冷却水温', unit: '°C' },
  { key: 'vibrationMs2', label: '机舱振动加速度', unit: 'm/s²' },
] as const

export type DeviceMonitorFrame = {
  at: number
  powerKw: number | null
  reactiveKvar: number | null
  pitchDeg: number | null
  yawDeg: number | null
  windSpeed: number | null
  blade2Deg: number | null
  blade3Deg: number | null
  rotorRpm: number | null
  coolantC: number | null
  vibrationMs2: number | null
}

/** Interpolate only within the supplied curve and never substitute a measured or rated value. */
export function theoreticalDevicePower(
  wind: number | null | undefined,
  curve: DeviceMonitorState['powerCurve'],
): number | null {
  if (wind == null || !Number.isFinite(wind) || !curve?.length) return null
  const first = curve[0]!
  const last = curve[curve.length - 1]!
  if (
    wind < first[0] ||
    wind > last[0] ||
    curve.some(
      ([v, p], i) =>
        !Number.isFinite(v) || !Number.isFinite(p) || p < 0 || (i > 0 && v <= curve[i - 1]![0]),
    )
  )
    return null
  for (const [i, next] of curve.entries()) {
    if (wind === next[0]) return next[1]
    if (i > 0 && wind < next[0]) {
      const prev = curve[i - 1]!
      return prev[1] + ((wind - prev[0]) / (next[0] - prev[0])) * (next[1] - prev[1])
    }
  }
  return null
}

export function deviceTileSnapshot(unit: EnergyDevice, frame?: EnergyFrame | null) {
  const sample = unit.communicating && unit.quality === 'GOOD' ? frame?.units[unit.id] : undefined
  const { faults, alarms } = latestOutstandingEvents([unit])
  return {
    status: !unit.communicating
      ? ('offline' as const)
      : unit.monitor.running
        ? ('running' as const)
        : ('stopped' as const),
    event: faults[0] ?? alarms[0],
    actual: sample?.[0] ?? null,
    limit: unit.communicating ? unit.monitor.limitKw : undefined,
    theoretical: theoreticalDevicePower(sample?.[2], unit.monitor.powerCurve),
  }
}

export function heatmapDeviceStatus(
  tile: ReturnType<typeof deviceTileSnapshot>,
): 'running' | 'stopped' | 'offline' | 'warning' | 'fault' {
  if (tile.status === 'offline') return 'offline'
  if (tile.event?.level === 'error') return 'fault'
  if (tile.event?.level === 'warning') return 'warning'
  return tile.status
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

/** Sample the same observation for the matrix and the drawer; absent telemetry is not a zero. */
export function deviceMonitorReading(
  sample: EnergyFrame | null | undefined,
  id: string,
  initialAt?: number,
  device?: EnergyDevice,
): Omit<DeviceMonitorFrame, 'at'> {
  const available = !device || (device.communicating && device.quality === 'GOOD')
  const unit = available ? sample?.units[id] : undefined
  const seed = unit?.[2] != null && initialAt !== undefined ? device?.monitor.sensorSeed : undefined
  const running = unit?.[9] === 1
  const pitch = unit?.[3] ?? null
  const elapsed = ((sample?.at ?? 0) - (initialAt ?? 0)) / 1000
  const wave = (period: number, phase = 0) =>
    Math.sin((elapsed / period) * Math.PI * 2 + (seed?.phase ?? 0) + phase)
  const blade = (offset: number, phase: number) =>
    seed && pitch != null
      ? Math.max(0, Math.min(90, pitch + offset + 0.08 * wave(11, phase)))
      : null
  return {
    powerKw: unit?.[0] ?? null,
    reactiveKvar: unit?.[1] ?? null,
    windSpeed: unit?.[2] ?? null,
    pitchDeg: pitch,
    yawDeg: unit?.[4] ?? null,
    blade2Deg: blade(0.2, 1),
    blade3Deg: blade(-0.15, 2),
    rotorRpm: seed ? (running ? seed.rotorRpm + 0.35 * wave(17) : 0) : null,
    coolantC: seed ? seed.coolantC + 1.1 * wave(90) : null,
    vibrationMs2: seed ? (running ? seed.vibrationMs2 + 0.14 * wave(13) : 0.04) : null,
  }
}

export function deviceMonitorWindow(
  telemetry: EnergyTelemetry,
  id: string,
  end: number,
  device?: EnergyDevice,
): DeviceMonitorFrame[] {
  return Array.from({ length: 61 }, (_, i) => {
    const at = end - (60 - i) * 1000
    const sample =
      !device || (device.communicating && device.quality === 'GOOD')
        ? sampleEnergyFrame(telemetry, at)
        : null
    return { at, ...deviceMonitorReading(sample, id, telemetry.initial.at, device) }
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
