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

type ControlScopeDevice = Pick<
  FarmOverviewDevice,
  'id' | 'communicating' | 'measuredKw' | 'measuredKvar'
> & { ratedKw: number; quality: 'GOOD' | 'NOT_COLLECTED' }

export function summarizeControlScope(
  devices: readonly ControlScopeDevice[],
  ids: readonly string[],
) {
  const scope = new Set(ids)
  const members = devices.filter(({ id }) => scope.has(id))
  function total(field: 'measuredKw' | 'measuredKvar') {
    const sampled = members.filter(
      (unit) => unit.communicating && unit.quality === 'GOOD' && Number.isFinite(unit[field]),
    )
    return sampled.length === members.length && members.length === scope.size
      ? sampled.reduce((sum, unit) => sum + unit[field], 0)
      : null
  }
  return {
    count: scope.size,
    activeKw: total('measuredKw'),
    reactiveKvar: total('measuredKvar'),
    ratedKw:
      members.length === scope.size ? members.reduce((sum, unit) => sum + unit.ratedKw, 0) : null,
  }
}
