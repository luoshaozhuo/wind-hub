import { expect, it } from 'vitest'
import {
  captureFrame,
  newRecording,
  recordingCsv,
  validRecordingMinutes,
} from '../src/domain/waveRecording'
import { liveWaveTimes, rollingWave, syntheticWave } from '../src/mocks/realtimeWaveform'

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

it('accepts a configurable duration of one to sixty minutes and rejects samples at the deadline', () => {
  expect(validRecordingMinutes(0)).toBe(false)
  expect(validRecordingMinutes(61)).toBe(false)
  expect(validRecordingMinutes(60)).toBe(true)
  expect(() => newRecording('WTG-01', ['active_power'], t, 61)).toThrow('1–60')
  const take = newRecording('WTG-01', ['active_power'], t, 1)
  expect(take.deadline).toBe(t + 60_000)
  captureFrame(take, t + 59_999, [1])
  captureFrame(take, t + 60_000, [2])
  expect(take.frames).toEqual([{ at: t + 59_999, values: [1] }])
})

it('captures all device-variable pairs in a single group waveform without mixing CSV identities', () => {
  const take = newRecording('group:A01', ['active_power', 'reactive_power'], 1000, 2, [
    'WTG-01',
    'WTG-02',
  ])
  captureFrame(take, 1000, [100, 20])
  expect(take.frames).toHaveLength(0)
  captureFrame(take, 1000, [110, 22, 210, 32])
  const csv = recordingCsv(take)
  expect(csv).toContain('"WTG-01","reactive_power","22"')
  expect(csv).toContain('"WTG-02","active_power","210"')
  expect(csv.split('\r\n')).toHaveLength(5)
})

it('sets independent live windows sharing a bounded timeline with a native one-second edge', () => {
  for (const minutes of [10, 30, 60] as const) {
    const times = liveWaveTimes(t, minutes)
    expect(times[0]).toBe(t - minutes * 60_000)
    expect(times[times.length - 1]).toBe(t)
    expect(times.length).toBeLessThanOrEqual(602)
    expect(times.slice(-61)).toEqual(Array.from({ length: 61 }, (_, i) => t - (60 - i) * 1000))
    expect(new Set(times).size).toBe(times.length)
  }
})
