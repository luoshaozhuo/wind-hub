import { describe, expect, it } from 'vitest'
import { energyPlotFrames, energyWindow, sampleEnergyFrame } from '../src/domain/energyTelemetry'
import { energyResponse } from '../src/domain/energyResponse'
import { applyEnergyOperation, makeEnergyState } from '../src/mocks/energyConsole'
import { energyRecordingCsv } from '../src/composables/useEnergyRecording'
const start = 1_790_000_000_000
const commandTime = start + 30_000
function manual() {
  const state = makeEnergyState(start)
  applyEnergyOperation(state, { action: 'set-enabled', enabled: true }, start)
  return state
}
describe('aligned mock observation and response', () => {
  it('preserves earlier values and appends the actual command and timed measured response', () => {
    const state = manual()
    const prior = sampleEnergyFrame(state.telemetry, start - 60_000)
    const atCommand = sampleEnergyFrame(state.telemetry, commandTime)
    applyEnergyOperation(state, { action: 'set-target', channel: 'P', target: 5500 }, commandTime)
    expect(sampleEnergyFrame(state.telemetry, start - 60_000)).toEqual(prior)
    expect(sampleEnergyFrame(state.telemetry, commandTime).farm[0]).toBe(atCommand.farm[0])
    expect(sampleEnergyFrame(state.telemetry, commandTime).farm.slice(4)).toEqual([5500, null])
    const rows = energyWindow(state.telemetry, commandTime + 30_000, 10)
    expect(rows.find((row) => row.at === commandTime + 8_000)?.farm[0]).toBeLessThan(5500)
    expect(rows.find((row) => row.at === commandTime + 20_000)?.farm[0]).toBe(5500)
    expect(rows.every(({ units }) => units['WTG-05']?.every((v) => v === null))).toBe(true)
  })
  it('computes actual time-domain values when enough samples exist', () => {
    const state = manual()
    applyEnergyOperation(state, { action: 'set-target', channel: 'Q', target: 600 }, commandTime)
    const first = energyResponse(state.telemetry, state.feedback!, commandTime + 3_000)
    const next = energyResponse(state.telemetry, state.feedback!, commandTime + 10_000)
    expect(first).toMatchObject({ state: 'sampling', elapsed: 3, rise: null, settling: null })
    expect(next).toMatchObject({ state: 'sampling', elapsed: 10, settling: null })
    expect(next).not.toEqual(first)
    const result = energyResponse(state.telemetry, state.feedback!, commandTime + 21_000)
    expect(result).toMatchObject({ state: 'steady', overshoot: 0 })
    expect(energyResponse(state.telemetry, state.feedback!, commandTime + 25_000)).toEqual(result)
    if (result.state !== 'steady') throw new Error('expected completed result')
    expect(result.rise).toBeGreaterThan(0)
    expect(result.settling).toBeGreaterThan(result.rise!)
  })
  it('counts through a constrained downward response without calling the requested target achieved', () => {
    const state = manual()
    applyEnergyOperation(state, { action: 'set-target', channel: 'P', target: 3000 }, commandTime)
    expect(state.feedback).toMatchObject({ status: 'limited', actual: 3250 })
    const get = (seconds: number) =>
      energyResponse(state.telemetry, state.feedback!, commandTime + seconds * 1000)
    expect(get(-1)).toEqual({ state: 'not-available' })
    expect(get(3)).toMatchObject({ state: 'sampling', elapsed: 3, riseElapsed: expect.any(Number) })
    expect(get(10)).toMatchObject({ state: 'sampling', elapsed: 10, rise: expect.any(Number) })
    const end = get(21)
    expect(end).toMatchObject({ state: 'steady', elapsed: 15, settling: 15, overshoot: 0 })
    if (!('steadyError' in end)) throw new Error('missing error')
    expect(end.steadyError).toBeLessThan(-249)
    expect(get(30)).toEqual(end)
  })
  it('limited or blocked operations cannot be reported as accurately tracking the target', () => {
    const state = manual()
    applyEnergyOperation(state, { action: 'set-target', channel: 'P', target: 9000 }, commandTime)
    const limited = energyResponse(state.telemetry, state.feedback!, commandTime + 21_000)
    expect(limited).toMatchObject({ state: 'steady' })
    if (!('steadyError' in limited)) throw new Error('missing limited-step error')
    expect(limited.steadyError).toBeGreaterThanOrEqual(2750)
    expect(limited.steadyError).toBeLessThan(2770)
    applyEnergyOperation(state, {
      action: 'set-device-enabled',
      device: 'WTG-01',
      channel: 'P',
      enabled: false,
    })
    applyEnergyOperation(
      state,
      { action: 'set-target', channel: 'P', target: 5600 },
      commandTime + 30_000,
    )
    expect(energyResponse(state.telemetry, state.feedback!, commandTime + 61_000)).toEqual({
      state: 'blocked',
    })
    expect(sampleEnergyFrame(state.telemetry, commandTime + 31_000).farm[4]).toBe(9000)
  })
  it('advances the newest sample each second for all ranges without moving old grid samples', () => {
    const { telemetry } = manual()
    const end = commandTime + 45_000
    for (const minutes of [10, 30, 60] as const) {
      const before = energyWindow(telemetry, end, minutes)
      const after = energyWindow(telemetry, end + 1000, minutes)
      expect(after.at(-1)?.at).toBe(end + 1000)
      expect(after.at(-2)).toEqual(before.at(-1))
      expect(after.some(({ at }) => at === before[5]?.at)).toBe(true)
    }
    const raw = Array.from({ length: 3600 }, (_, i) => ({
      at: start + i * 1000,
      farm: [],
      units: {},
    }))
    const rendered = energyPlotFrames(raw)
    expect(rendered[0]).toBe(raw[0])
    expect(rendered.slice(-60)).toEqual(raw.slice(-60))
    expect(rendered.length).toBeLessThanOrEqual(720)
    expect(raw).toHaveLength(3600)
  })
  it('covers a day in the overview without expanding to one point per second', () => {
    const { telemetry } = manual()
    const end = commandTime + 70_000
    const frames = energyWindow(telemetry, end, 1440)
    expect(frames[0]?.at).toBe(end - 86_400_000)
    expect(frames[frames.length - 1]?.at).toBe(end)
    expect(frames.length).toBeLessThan(400)
    expect(energyWindow(telemetry, end + 1000, 1440).at(-2)).toEqual(frames.at(-1))
  })
  it('isolates per-device manual commands, preserves P/Q gating and emits no fake farm command', () => {
    const state = manual()
    const target = {
      action: 'set-unit-target',
      device: 'WTG-01',
      channel: 'P',
      target: 1400,
    } as const
    expect(applyEnergyOperation(state, target, commandTime)?.status).toBe(409)
    expect(
      applyEnergyOperation(
        state,
        { action: 'set-unit-mode', device: 'WTG-04', mode: 'manual' },
        start,
      )?.status,
    ).toBe(409)
    applyEnergyOperation(
      state,
      { action: 'set-unit-mode', device: 'WTG-01', mode: 'manual' },
      start,
    )
    applyEnergyOperation(state, target, commandTime)
    expect(state.devices[0]?.measuredKw).toBe(1400)
    expect(state.devices[1]?.measuredKw).toBe(1430)
    const frame = sampleEnergyFrame(state.telemetry, commandTime + 20_000)
    expect(frame.farm[4]).toBeNull()
    expect(frame.units['WTG-01']?.[0]).toBe(1400)
    applyEnergyOperation(
      state,
      { action: 'set-target', channel: 'P', target: 6800 },
      commandTime + 25_000,
    )
    expect(state.feedback?.status).toBe('blocked')
    const csv = energyRecordingCsv('demo', [
      { ...frame, farm: [], units: { 'WTG-01': frame.units['WTG-01']! } },
    ])
    expect(csv).toContain('"WTG-01"')
    expect(csv).not.toContain('"WTG-02"')
    expect(csv).not.toContain('"farm",""')
  })
})
