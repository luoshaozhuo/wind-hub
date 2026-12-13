import { expect, it } from 'vitest'
import { energyUnitAxisRanges } from '../src/domain/energyAxisRange'

it('keeps one range per signal and expands for any included machine without treating missing samples as zero', () => {
  const frames = [
    { at: 1, farm: [], units: { a: [1250, 100, 8], b: [3150, -1100, 13], c: [null, null, null] } },
  ]
  expect(energyUnitAxisRanges(frames, ['a', 'b', 'c'])).toEqual([
    { min: 0, max: 3500 },
    { min: -1250, max: 1000 },
    { min: 0, max: 14 },
  ])
  expect(energyUnitAxisRanges(frames, ['a', 'c'])).toEqual([
    { min: 0, max: 3000 },
    { min: -1000, max: 1000 },
    { min: 0, max: 12 },
  ])
})
