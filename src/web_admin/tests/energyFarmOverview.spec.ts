import { describe, expect, it } from 'vitest'
import { sampleFarmTrend, summarizeFarmDevices } from '../src/domain/energyFarmOverview'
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

  it('没有在线风速时不以 0 替代缺失值，并网曲线末值与概览一致', () => {
    const end = 1_790_000_000_000
    const result = summarizeFarmDevices([turbine(1, 20, true, false)])
    expect(result.wind.every((value) => value === undefined)).toBe(true)
    const rows = sampleFarmTrend(end, 168, [5300, -200, result.wind[2], 22.7])
    expect(rows).toHaveLength(61)
    expect(rows[0]!.at).toBe(end - 168 * 3_600_000)
    expect(rows.at(-1)).toEqual({ at: end, values: [5300, -200, null, 22.7] })
    expect(rows.every((row) => row.values[2] === null)).toBe(true)
  })
  it('保留不同时间范围内重叠采样点的一致读数', () => {
    const at = 1_790_000_000_000
    const latest = [5300, -200, 9, 22.7] as const
    const hour = sampleFarmTrend(at, 1, latest)
    const day = sampleFarmTrend(at, 24, latest)
    const common = day.find((row) => row.at === at - 24 * 60_000)
    expect(common).toBeDefined()
    expect(hour.find((row) => row.at === common?.at)).toEqual(common)
  })
})
