import { expect, it } from 'vitest'
import { demoHostTrend } from '../src/mocks/hostLoadTrend'

it('renders the full bounded demo window even after a long polling pause', () => {
  const load = (at: number) => ({ at, cpu: 25, memory: 40 })
  const initial = demoHostTrend(1_800_000, load)
  const resumed = demoHostTrend(2_700_843, load)
  expect(initial[0]?.at).toBe(1_200_000)
  expect(resumed[0]?.at).toBe(2_110_000)
  expect(resumed.at(-1)?.at).toBe(2_700_843)
  expect(resumed).toHaveLength(61)
  expect(resumed.slice(1).every(({ at }, i) => at - resumed[i]!.at <= 10_000)).toBe(true)
})
