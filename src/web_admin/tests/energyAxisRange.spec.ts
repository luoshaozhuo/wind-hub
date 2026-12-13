import { expect, it } from 'vitest'
import { energyUnitAxisRanges, observedTrendMax } from '../src/domain/energyAxisRange'
import { defaultFleetSignals } from '../src/domain/energyUnitSignals'

it('keeps zero-to-rated baselines and expands either side for visible measurements and commands', () => {
  const frames = [
    {
      at: 1,
      farm: [],
      units: { a: [1250, 100, 8, 5], b: [3150, -1100, 13, 4, null, 3501], c: [null, null, null] },
    },
  ]
  const a = { id: 'a', ratedKw: 2400 }
  const b = { id: 'b', ratedKw: 3000 }
  const c = { id: 'c' }
  expect(energyUnitAxisRanges(frames, [a, b, c], defaultFleetSignals)).toEqual({
    measuredKw: { min: 0, max: 4000 },
    measuredKvar: { min: -1250, max: 1000 },
    nacelleWindSpeed: { min: 0, max: 14 },
    pitch: { min: 0, max: 90 },
  })
  expect(energyUnitAxisRanges(frames, [a, c], defaultFleetSignals)).toEqual({
    measuredKw: { min: 0, max: 2400 },
    measuredKvar: { min: 0, max: 1000 },
    nacelleWindSpeed: { min: 0, max: 12 },
    pitch: { min: 0, max: 90 },
  })
  expect(energyUnitAxisRanges(frames, [b], ['commandP'])).toEqual({
    measuredKw: { min: 0, max: 4000 },
  })
})

it('finds the signed maximum only among usable in-window samples', () => {
  expect(
    observedTrendMax(
      [
        [1, 300],
        [2, -9],
        [3, null],
        [4, -4],
      ],
      { from: 2, to: 4 },
    ),
  ).toBe(-4)
  expect(
    observedTrendMax([
      [1, null],
      [2, NaN],
    ]),
  ).toBeUndefined()
})
