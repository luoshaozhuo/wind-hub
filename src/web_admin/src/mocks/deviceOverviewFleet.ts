import { energySnapshot, sampleEnergyFrame, type EnergyFrame } from '../domain/energyTelemetry'
import type { EnergyDevice } from '../domain/workbench'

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

/** Additional read-only observations for the Device Overview Mock only. */
export function makeOverviewDemoFleet(at: number) {
  const devices = Array.from({ length: 27 }, (_, i): EnergyDevice => {
    const fault = i % 7 === 0
    const offline = i % 7 === 3
    const warning = i % 7 === 1 || i % 7 === 4
    const running = !fault && !offline && i !== 16
    const measuredKw = running ? 880 + ((i * 271) % 1440) : 0
    const measuredKvar = running ? ((i * 31) % 250) - 65 : 0
    return {
      id: 'WTG-' + String(i + 6).padStart(2, '0'),
      group: i < 10 ? 'A01' : 'B01',
      model: 'Mock WTG-3.0',
      ratedKw: 3000,
      communicating: !offline,
      ready: false,
      generationMode: 'follow-farm',
      reason: offline ? '遥测超时' : '演示观测',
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
        resumeKw: measuredKw,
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
  const initial = energySnapshot(
    {
      devices,
      measuredKw: devices.reduce((sum, unit) => sum + unit.measuredKw, 0),
      measuredKvar: devices.reduce((sum, unit) => sum + unit.measuredKvar, 0),
      metMast: { temperature: 12.6, windSpeed: 8.3, direction: 238 },
      frequencyHz: 49.98,
      targetKw: null,
      targetKvar: null,
    },
    at,
  )
  return { devices, telemetry: { initial, changes: [] } }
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
