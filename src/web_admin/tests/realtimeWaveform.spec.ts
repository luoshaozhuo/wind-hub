import { expect, it } from 'vitest'
import { captureFrame, newRecording, recordingCsv } from '../src/domain/waveRecording'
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

it('keeps every recorded frame beyond the rolling chart limit and exports all channels on one clock', () => {
  const points = ['active_power', 'grid_frequency'] as const
  const capture = newRecording('WTG-02', points, t)
  captureFrame(capture, t - 1000, [11, 50])
  for (let i = 0; i < 65; i++) captureFrame(capture, t + i * 1000, [2000 + i, 50])
  captureFrame(capture, t + 64000, [5, 6])
  captureFrame(capture, t + 65000, [7])
  capture.endedAt = t + 66000
  captureFrame(capture, t + 66000, [3000, 49])
  expect(capture.frames).toHaveLength(65)
  const csv = recordingCsv(capture).split('\r\n')
  expect(csv).toHaveLength(131)
  expect(csv[1]).toBe('"2026-12-12T00:00:00.000Z","WTG-02","active_power","2000","kW","mock","1"')
  expect(csv[2]).toBe('"2026-12-12T00:00:00.000Z","WTG-02","grid_frequency","50","Hz","mock","2"')
  expect(csv[csv.length - 1]).toContain('T00:01:04.000Z","WTG-02","grid_frequency"')
})

it('keeps duplicate-point channels distinct and starts at the exact take time', () => {
  const start = t + 438
  const capture = newRecording(
    'WTG-02',
    ['active_power', 'active_power', 'active_power', 'active_power'],
    start,
  )
  captureFrame(capture, t, [1, 1, 1, 1])
  captureFrame(capture, start, [2, 2, 2, 2])
  expect(capture.frames).toHaveLength(1)
  expect(recordingCsv(capture)).toContain(
    '00:00:00.438Z","WTG-02","active_power","2","kW","mock","4"',
  )
})
