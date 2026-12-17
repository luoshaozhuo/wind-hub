import { expect, it } from 'vitest'
import { visibleTagCount } from '../src/utils/visibleTagCount'

it('keeps the maximum fitting prefix, reserving the native summary chip only for excess tags', () => {
  const tags = [75, 80, 72]
  expect(visibleTagCount(239, tags, 36, 6)).toBe(3)
  expect(visibleTagCount(238, tags, 36, 6)).toBe(2)
  expect(visibleTagCount(202, tags, 36, 6)).toBe(1)
  expect(visibleTagCount(203, tags, 36, 6)).toBe(2)
  expect(visibleTagCount(90, [], 36, 6)).toBe(1)
})
