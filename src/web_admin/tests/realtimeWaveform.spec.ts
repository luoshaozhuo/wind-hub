import { expect, it } from 'vitest'
import { rollingWave, syntheticWave } from '../src/mocks/realtimeWaveform'

const t = Date.parse('2026-12-12T00:00:00Z')
it('keeps a bounded one-second window, never duplicates a sample, and preserves gaps', () => {
  const initial = rollingWave([], t, 'active_power', 'WTG-01', true)
  expect(initial).toHaveLength(60)
  expect(initial[59]?.at).toBe(t)
  expect(rollingWave(initial, t + 450, 'active_power', 'WTG-01')).toBe(initial)
  const resumed = rollingWave(initial, t + 4000, 'active_power', 'WTG-01')
  expect(resumed.slice(-2)).toEqual([
    { at: t + 1000, value: null },
    { at: t + 4000, value: syntheticWave(t + 4000, 'active_power', 'WTG-01') },
  ])
  expect(resumed.length).toBeLessThanOrEqual(60)
  expect(syntheticWave(t, 'reactive_power', 'WTG-01')).not.toBe(
    syntheticWave(t, 'active_power', 'WTG-01'),
  )
})
