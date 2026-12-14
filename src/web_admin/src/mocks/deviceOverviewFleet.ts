import { energySnapshot, sampleEnergyFrame, type EnergyFrame } from '../domain/energyTelemetry'
import type { EnergyDevice, EnergyState } from '../domain/workbench'
import { makeEnergyState } from './energyConsole'

const faults = ['变桨驱动器故障', '变流器冷却故障', '偏航驱动故障', '主轴振动超限']
const alarms = ['齿轮箱油温偏高', '变流器温度偏高', '机舱风速波动', '偏航位置偏差', '机组功率受限']
const curve = [
  [0, 0],
  [3, 0],
  [5, 240],
  [7, 720],
  [9, 1770],
  [11, 2760],
  [12, 3000],
  [25, 3000],
] as const

/** A separate simulation, never added to the Energy Console fleet. */
export function makeOverviewDemoFleet(at: number): EnergyState {
  const devices = Array.from({ length: 27 }, (_, i): EnergyDevice => {
    const fault = i % 7 === 0
    const offline = i % 7 === 3
    const warning = i % 7 === 1 || i % 7 === 4
    const running = !fault && !offline && i !== 16
    const availableKw = 880 + ((i * 271) % 1440)
    const measuredKw = running ? availableKw : 0
    const measuredKvar = running ? ((i * 31) % 250) - 65 : 0
    return {
      id: 'WTG-' + String(i + 6).padStart(2, '0'),
      group: i < 10 ? 'A01' : 'B01',
      model: 'Mock WTG-3.0',
      ratedKw: 3000,
      communicating: !offline,
      ready: false,
      generationMode: 'follow-farm',
      reason: offline ? '遥测超时' : '设备总览样例',
      quality: offline ? 'NOT_COLLECTED' : 'GOOD',
      authorized: { P: false, Q: false },
      nacelleWindSpeed: offline ? 0 : 6.4 + ((i * 13) % 41) / 10,
      measuredKw,
      measuredKvar,
      allocatedKw: null,
      allocatedKvar: null,
      monitor: {
        gridConnected: running,
        running,
        limitKw: warning ? measuredKw + 160 : null,
        yawDeg: ((i * 7) % 29) - 14,
        pitchDeg: running ? 4 + (i % 8) / 2 : 84,
        powerCurve: curve,
        sensorSeed: {
          rotorRpm: 9 + (i % 7) * 0.6,
          coolantC: 33 + (i % 12),
          vibrationMs2: 0.45 + (i % 5) * 0.12,
          phase: i * 0.7,
        },
        resumeKw: offline ? 0 : availableKw,
        resumeKvar: measuredKvar,
        alarms: fault
          ? [0, 1].map((step) => ({
              id: 'demo-fault-' + step,
              level: 'error',
              message: faults[(i + step) % faults.length]!,
              at: at - (70 + i * 31 + step * 85) * 1000,
              recoveredAt: null,
            }))
          : warning
            ? [
                {
                  id: 'demo-warning',
                  level: 'warning',
                  message: alarms[i % alarms.length]!,
                  at: at - (65 + i * 35) * 1000,
                  acknowledgedAt: null,
                },
              ]
            : [],
      },
    }
  })
  // Closed history for one sample turbine, without inflating the live event counters.
  const example = devices[0]
  if (example) {
    for (let i = 0; i < 12; i++) {
      const recorded = at - (i + 1) * 40 * 60_000
      example.monitor.alarms.push(
        {
          id: 'history-fault-' + i,
          level: 'error',
          message: faults[i % faults.length]!,
          at: recorded,
          recoveredAt: recorded + 90_000,
        },
        {
          id: 'history-warning-' + i,
          level: 'warning',
          message: alarms[i % alarms.length]!,
          at: recorded + 10_000,
          acknowledgedAt: recorded + 60_000,
        },
      )
    }
  }
  const state = {
    ...makeEnergyState(at),
    controlDevices: [],
    devices,
    measuredKw: devices.reduce((sum, unit) => sum + unit.measuredKw, 0),
    measuredKvar: devices.reduce((sum, unit) => sum + unit.measuredKvar, 0),
    metMast: { temperature: 12.6, windSpeed: 8.3, direction: 238 },
    frequencyHz: 49.98,
    targetKw: null,
    targetKvar: null,
  }
  return { ...state, telemetry: { initial: energySnapshot(state, at), changes: [] } }
}

const sessions = new Map<string, { at: number; fleet: EnergyState }>()
export function overviewDemoFleetForSession(farm: string, at: number) {
  const existing = sessions.get(farm)
  if (existing?.at === at) return existing.fleet
  const fleet = makeOverviewDemoFleet(at)
  sessions.set(farm, { at, fleet })
  return fleet
}

export function extendOverviewDemoFrame(
  frame: EnergyFrame,
  demo: ReturnType<typeof makeOverviewDemoFleet> | null,
): EnergyFrame {
  if (!demo) return frame
  const extra = sampleEnergyFrame(demo.telemetry, frame.at)
  const add = (a: number | null | undefined, b: number | null | undefined) =>
    a == null || b == null ? null : a + b
  return {
    ...frame,
    units: { ...frame.units, ...extra.units },
    farm: [
      add(frame.farm[0], extra.farm[0]),
      add(frame.farm[1], extra.farm[1]),
      ...frame.farm.slice(2),
    ],
  }
}
