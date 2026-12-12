import { describe, expect, it } from 'vitest'
import { summarizeFarmDevices } from '../src/domain/energyFarmOverview'
import type { FarmOverviewDevice } from '../src/domain/energyFarmOverview'

const turbine = (
  id: number,
  nacelleWindSpeed: number,
  ready: boolean,
  communicating = true,
): FarmOverviewDevice => ({
  id: 'WTG-' + id,
  group: '东区',
  measuredKw: id * 100,
  measuredKvar: -id * 10,
  nacelleWindSpeed,
  communicating,
  ready,
  reason: '',
  authorized: { P: false, Q: false },
})

describe('全场概览', () => {
  it('仅以在线机组计算风速分位数，并将离线机组排除在在线不可控分项之外', () => {
    const result = summarizeFarmDevices([
      turbine(1, 2, true),
      turbine(2, 4, false),
      turbine(3, 6, true),
      turbine(4, 8, false),
      turbine(5, 900, true, false),
    ])
    expect(result.online).toHaveLength(4)
    expect(result.ready).toHaveLength(2)
    expect(result.blocked).toHaveLength(2)
    expect(result.wind).toEqual([2, 3.5, 5, 6.5, 8])
    expect(result.readyKw).toBe(400)
    expect(result.readyKvar).toBe(-40)
    expect(result.blockedKvar).toBe(-60)
  })

  it('没有在线风速时不以 0 替代缺失值', () => {
    const result = summarizeFarmDevices([turbine(1, 20, true, false)])
    expect(result.wind.every((value) => value === undefined)).toBe(true)
  })
})
