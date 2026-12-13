import { expect, it } from 'vitest'
import { applyTrendAxisPolicy, trendAxisExtents } from '../src/domain/trendAxisPolicy'
import type { TurbineTrendSeries } from '../src/domain/turbineScope'

const series = (pointId: string, data: TurbineTrendSeries['data'], axisGroup?: string) => ({
  pointId,
  unit: 'kW',
  data,
  axisGroup,
})

const extents = trendAxisExtents(
  [
    {
      id: 'a',
      series: [
        series('p', [
          [0, 9999],
          [1, 800],
          [2, 1200],
          [3, null],
          [4, NaN],
        ]),
        series('command', [[2, 1500]], 'p'),
        series('q', [
          [2, -40],
          [3, 30],
        ]),
        series('missing', [[2, null]]),
      ],
    },
    {
      id: 'b',
      series: [
        series('p', [
          [1, 250],
          [2, 600],
        ]),
        series('q', [
          [2, 50],
          [3, 80],
        ]),
      ],
    },
  ],
  { from: 1, to: 3 },
)
const presets = {
  a: { p: { min: 0, max: 1400 }, q: { min: 0, max: 100 }, missing: { min: 0, max: 1 } },
  b: { p: { min: 0, max: 1000 }, q: { min: 0, max: 100 } },
}

it('uses only finite samples in the time window, and includes a command on the measured axis', () => {
  expect(extents.a).toEqual({ p: { min: 800, max: 1500 }, q: { min: -40, max: 30 } })
  expect(applyTrendAxisPolicy(extents, presets, 'adaptive', false)).toEqual(extents)
})
it('shares limits per axis, not per unit of measurement or across all axes', () => {
  const result = applyTrendAxisPolicy(extents, presets, 'adaptive', true)
  expect(result.a).toEqual({ p: { min: 250, max: 1500 }, q: { min: -40, max: 80 } })
  expect(result.b).toEqual(result.a)
})
it('keeps fixed configured bounds even as measured extrema move', () => {
  const result = applyTrendAxisPolicy(extents, presets, 'fixed', false)
  expect(result.a).toEqual({
    p: { min: 0, max: 1400 },
    q: { min: 0, max: 100 },
    missing: { min: 0, max: 1 },
  })
  expect(result.b).toEqual(presets.b)
  expect(applyTrendAxisPolicy(extents, presets, 'fixed', true).b?.p).toEqual({ min: 0, max: 1400 })
})
it('pads coincident bounds only after combining all devices', () => {
  const input = { a: { p: { min: 10, max: 10 } }, b: { p: { min: 10, max: 20 } } }
  expect(applyTrendAxisPolicy(input, { a: {}, b: {} }, 'adaptive', true).a?.p).toEqual({
    min: 10,
    max: 20,
  })
  const single = applyTrendAxisPolicy(input, { a: {} }, 'adaptive', false).a?.p
  expect(single?.min).toBeLessThan(10)
  expect(single?.max).toBeGreaterThan(10)
})
