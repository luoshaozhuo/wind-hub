import { describe, expect, it } from 'vitest'
import { summarizeControlScope, summarizeFarmDevices } from '../src/domain/energyFarmOverview'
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

describe('纳入控制机组汇总', () => {
  const member = (id: number, communicating = true) => ({
    ...turbine(id, 8, false, communicating),
    ratedKw: 3000,
    quality: 'GOOD' as const,
  })

  it('只汇总已选择机组的同帧实测值，不用可控、通道授权或全场设备替代', () => {
    expect(summarizeControlScope([member(1), member(2), member(3)], ['WTG-1', 'WTG-3'])).toEqual({
      count: 2,
      activeKw: 400,
      reactiveKvar: -40,
      ratedKw: 6000,
    })
    expect(summarizeControlScope([member(1)], [])).toEqual({
      count: 0,
      activeKw: 0,
      reactiveKvar: 0,
      ratedKw: 0,
    })
  })

  it('离线保留铭牌，单通道缺失不冒充总量也不影响另一通道', () => {
    expect(summarizeControlScope([member(1), member(2, false)], ['WTG-1', 'WTG-2'])).toMatchObject({
      activeKw: null,
      reactiveKvar: null,
      ratedKw: 6000,
    })
    expect(
      summarizeControlScope([member(1), { ...member(2), measuredKvar: NaN }], ['WTG-1', 'WTG-2']),
    ).toMatchObject({ activeKw: 300, reactiveKvar: null, ratedKw: 6000 })
  })
})
