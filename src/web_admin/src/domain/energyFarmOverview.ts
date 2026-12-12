export type EnergyTrendHours = 1 | 24 | 168

export type FarmOverviewDevice = {
  id: string
  group: string
  measuredKw: number
  measuredKvar: number
  nacelleWindSpeed: number
  communicating: boolean
  ready: boolean
  reason: string
  authorized: { P: boolean; Q: boolean }
}

export function summarizeFarmDevices(devices: readonly FarmOverviewDevice[]) {
  const online = devices.filter((device) => device.communicating)
  const ready = online.filter((device) => device.ready)
  const blocked = online.filter((device) => !device.ready)
  const wind = online
    .map((device) => device.nacelleWindSpeed)
    .filter(Number.isFinite)
    .sort((a, b) => a - b)
  function quantile(p: number) {
    if (!wind.length) return undefined
    const index = (wind.length - 1) * p
    const floor = Math.floor(index)
    const left = wind[floor]!
    return left + ((wind[Math.ceil(index)] ?? left) - left) * (index - floor)
  }
  function sum(set: readonly FarmOverviewDevice[], field: 'measuredKw' | 'measuredKvar') {
    const values = set.map((device) => device[field]).filter(Number.isFinite)
    return values.length || !set.length
      ? values.reduce((total, value) => total + value, 0)
      : undefined
  }
  return {
    online,
    ready,
    blocked,
    readyKw: sum(ready, 'measuredKw'),
    readyKvar: sum(ready, 'measuredKvar'),
    blockedKvar: sum(blocked, 'measuredKvar'),
    wind: [quantile(0), quantile(0.25), quantile(0.5), quantile(0.75), quantile(1)] as const,
  }
}

export function sampleFarmTrend(
  end: number,
  hours: EnergyTrendHours,
  latest: readonly [number, number, number | undefined, number],
) {
  return Array.from({ length: 61 }, (_, i) => {
    const at = end - (60 - i) * hours * 60_000
    const wave = (time: number, phase: number) =>
      Math.sin(time / 1_800_000 + phase) * 0.37 + Math.sin(time / 460_000 + phase) * 0.13
    const values = latest.map((value, index) => {
      if (value === undefined || !Number.isFinite(value)) return null
      if (i === 60) return value
      const amplitude =
        index === 0
          ? Math.abs(value) * 0.17
          : index === 1
            ? Math.max(80, Math.abs(value) * 0.2)
            : index === 2
              ? 1.9
              : 2.7
      return Number(
        (value + amplitude * (wave(at, index * 1.6) - wave(end, index * 1.6))).toFixed(2),
      )
    })
    return { at, values }
  })
}
