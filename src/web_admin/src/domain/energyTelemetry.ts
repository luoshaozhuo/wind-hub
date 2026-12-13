import type { EnergyChannel, EnergyState } from './workbench'

export type EnergyFrame = {
  at: number
  farm: readonly (number | null)[]
  units: Record<string, readonly (number | null)[]>
}
export type EnergyCursor = { id: string; at: number; index: number }
export type EnergyMinutes = 10 | 30 | 60
export type EnergyOverviewMinutes = EnergyMinutes | 1440
type EnergyChange = {
  frame: EnergyFrame
  channel: EnergyChannel | 'clear' | 'pitch' | 'yaw' | 'condition'
  issued: boolean
  before?: EnergyFrame
  devices?: readonly string[]
  manualUnitTarget?: number
}
export const energyResponseSeconds = 20
export type EnergyTelemetry = { initial: EnergyFrame; changes: EnergyChange[] }
type Snapshot = Pick<
  EnergyState,
  'measuredKw' | 'measuredKvar' | 'devices' | 'metMast' | 'frequencyHz' | 'targetKw' | 'targetKvar'
>

export function energySnapshot(state: Snapshot, at: number): EnergyFrame {
  const wind = state.devices
    .filter(({ communicating }) => communicating)
    .map(({ nacelleWindSpeed }) => nacelleWindSpeed)
    .sort((a, b) => a - b)
  const center = (wind.length - 1) / 2
  const median = wind.length ? (wind[Math.floor(center)]! + wind[Math.ceil(center)]!) / 2 : null
  return {
    at,
    farm: [
      state.measuredKw,
      state.measuredKvar,
      median,
      state.metMast.temperature,
      state.targetKw,
      state.targetKvar,
    ],
    units: Object.fromEntries(
      state.devices.map((u) => [
        u.id,
        u.communicating
          ? [
              u.measuredKw,
              u.measuredKvar,
              u.nacelleWindSpeed,
              u.monitor.pitchDeg,
              u.monitor.yawDeg,
              u.allocatedKw,
              u.allocatedKvar,
              state.frequencyHz,
              u.monitor.limitKw ?? u.ratedKw,
              Number(u.monitor.running),
            ]
          : [null, null, null, null, null, null, null, null, null, null],
      ]),
    ),
  }
}

export function captureEnergyChange(
  state: EnergyState,
  at: number,
  channel: EnergyChange['channel'],
  issued = true,
  devices?: readonly string[],
  manualUnitTarget?: number,
) {
  const frame = energySnapshot(state, at)
  state.telemetry.changes.push({
    channel,
    issued,
    before: channel === 'clear' ? undefined : sampleEnergyFrame(state.telemetry, at),
    devices,
    manualUnitTarget,
    frame:
      channel === 'clear' ? { ...frame, farm: [...frame.farm.slice(0, 4), null, null] } : frame,
  })
}

function valueAt(
  value: number | null | undefined,
  at: number,
  anchor: number,
  phase: number,
  amplitude: number,
  shortAmplitude = 0,
) {
  if (value == null) return null
  const wave = (t: number) =>
    Math.sin(t / 450_000 + phase) * 0.71 + Math.sin(t / 181_000 + phase) * 0.29
  const shortWave = (t: number) =>
    0.72 * Math.sin(t / 5_300 + phase) + 0.28 * Math.sin(t / 1_900 + 2 * phase)
  const drift =
    shortAmplitude === 0 || value === 0 ? 0 : shortAmplitude * (shortWave(at) - shortWave(anchor))
  return Number((value + amplitude * (wave(at) - wave(anchor)) + drift).toFixed(2))
}

function response(
  start: number | null | undefined,
  end: number | null | undefined,
  elapsed: number,
) {
  if (start == null || end == null) return end ?? null
  const seconds = Math.max(0, elapsed / 1000)
  if (seconds >= energyResponseSeconds) return end
  const t = seconds / 2
  const fraction = (1 - (1 + t) * Math.exp(-t)) / (1 - 11 * Math.exp(-10))
  return Number((start + (end - start) * fraction).toFixed(2))
}

export function sampleEnergyFrame(telemetry: EnergyTelemetry, at: number): EnergyFrame {
  const initial = telemetry.initial
  let p: EnergyChange | undefined, q: EnergyChange | undefined
  const singleP = new Map<string, EnergyChange>()
  const singleQ = new Map<string, EnergyChange>()
  const commandsP = new Map<string, number | null>()
  const commandsQ = new Map<string, number | null>()
  const conditions = new Map<string, EnergyFrame>()
  const pitch = new Map<string, EnergyFrame>()
  const yaw = new Map<string, EnergyFrame>()
  let pCommand = initial.farm[4] ?? null,
    qCommand = initial.farm[5] ?? null
  for (const change of telemetry.changes) {
    const { frame, channel, issued, devices } = change
    if (frame.at > at) break
    if (channel === 'P') {
      p = change
      if (issued) pCommand = frame.farm[4] ?? null
      for (const device of devices ?? []) {
        singleP.set(device, change)
        if (issued || change.manualUnitTarget !== undefined)
          commandsP.set(device, frame.units[device]?.[5] ?? null)
      }
    } else if (channel === 'Q') {
      q = change
      if (issued) qCommand = frame.farm[5] ?? null
      for (const device of devices ?? []) {
        singleQ.set(device, change)
        if (issued || change.manualUnitTarget !== undefined)
          commandsQ.set(device, frame.units[device]?.[6] ?? null)
      }
    } else if (channel === 'clear') {
      pCommand = null
      qCommand = null
    } else if (channel === 'condition') {
      for (const device of devices ?? []) conditions.set(device, frame)
    } else {
      const angles = channel === 'pitch' ? pitch : yaw
      for (const device of devices ?? []) angles.set(device, frame)
    }
  }
  return {
    at,
    farm: [
      p
        ? response(p.before?.farm[0], p.frame.farm[0], at - p.frame.at)
        : valueAt(initial.farm[0], at, initial.at, 0.8, 240),
      q
        ? response(q.before?.farm[1], q.frame.farm[1], at - q.frame.at)
        : valueAt(initial.farm[1], at, initial.at, 1.7, 45),
      valueAt(initial.farm[2], at, initial.at, 2.9, 0.8),
      valueAt(initial.farm[3], at, initial.at, 4.2, 0.5),
      pCommand,
      qCommand,
    ],
    units: Object.fromEntries(
      Object.keys(initial.units).map((id, index) => {
        const unitP = singleP.get(id),
          unitQ = singleQ.get(id)
        return [
          id,
          [
            unitP
              ? response(
                  unitP.before?.units[id]?.[0],
                  unitP.frame.units[id]?.[0],
                  at - unitP.frame.at,
                )
              : valueAt(initial.units[id]?.[0], at, initial.at, index + 0.1, 78, 28),
            unitQ
              ? response(
                  unitQ.before?.units[id]?.[1],
                  unitQ.frame.units[id]?.[1],
                  at - unitQ.frame.at,
                )
              : valueAt(initial.units[id]?.[1], at, initial.at, index + 1.1, 12, 5),
            valueAt(initial.units[id]?.[2], at, initial.at, index + 2.1, 0.5, 0.18),
            pitch.has(id)
              ? (pitch.get(id)!.units[id]?.[3] ?? null)
              : valueAt(initial.units[id]?.[3], at, initial.at, index + 3.1, 0.15),
            yaw.has(id)
              ? (yaw.get(id)!.units[id]?.[4] ?? null)
              : valueAt(initial.units[id]?.[4], at, initial.at, index + 4.1, 1.7),
            commandsP.get(id) ?? null,
            commandsQ.get(id) ?? null,
            valueAt(initial.units[id]?.[7], at, initial.at, 1.4, 0.035),
            (conditions.get(id) ?? initial).units[id]?.[8] ?? null,
            (conditions.get(id) ?? initial).units[id]?.[9] ?? null,
          ],
        ]
      }),
    ),
  }
}

export function energyWindow(
  telemetry: EnergyTelemetry,
  end: number,
  minutes: EnergyOverviewMinutes,
) {
  const start = end - minutes * 60_000
  const points = new Set([start, end])
  // Keep older timestamps aligned while the newest, linked samples advance every second.
  const stride = minutes === 1440 ? 360_000 : minutes * 1000
  for (let at = Math.ceil(start / stride) * stride; at <= end; at += stride) points.add(at)
  for (let at = end - 60_000; at <= end; at += 1000) points.add(at)
  for (const { frame } of telemetry.changes.slice(-32))
    if (frame.at >= start && frame.at <= end) {
      points.add(frame.at)
      if (frame.at > start) points.add(frame.at - 1)
      for (let second = 1; second <= energyResponseSeconds; second++) {
        const sample = frame.at + second * 1000
        if (sample <= end) points.add(sample)
      }
    }
  return [...points].sort((a, b) => a - b).map((at) => sampleEnergyFrame(telemetry, at))
}

// Drawing may decimate a long take; download still reads the untouched recording.
export function energyPlotFrames(frames: readonly EnergyFrame[]) {
  if (frames.length <= 720) return frames
  const stride = Math.ceil((frames.length - 60) / 660)
  return frames.filter((_, i) => i % stride === 0 || i >= frames.length - 60)
}
