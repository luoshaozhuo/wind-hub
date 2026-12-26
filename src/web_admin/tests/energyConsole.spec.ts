import { describe, expect, it } from 'vitest'
import { applyEnergyOperation, makeEnergyState } from '../src/mocks/energyConsole'
import { energyStrategies } from '../src/domain/workbench'

const at = 1_700_000_000_000
const manualState = () => {
  const state = makeEnergyState(at)
  applyEnergyOperation(state, { action: 'set-enabled', enabled: true })
  return state
}

describe('energy console Mock control', () => {
  it('keeps automatic strategies independent and never reissues a hand setpoint on transitions', () => {
    const state = makeEnergyState(at)
    const step = { action: 'set-target', channel: 'P', target: 5000 } as const
    for (const { id } of energyStrategies) {
      expect(
        applyEnergyOperation(state, { action: 'set-strategy', strategy: id, enabled: true }, at),
      ).toBeUndefined()
    }
    expect(state.strategies).toEqual({ agc: true, avc: true, pfr: true, inr: true, pvr: true })
    applyEnergyOperation(state, { action: 'set-strategy', strategy: 'avc', enabled: false }, at)
    applyEnergyOperation(state, { action: 'set-automatic', enabled: true }, at)
    expect(applyEnergyOperation(state, step, at + 1000)?.status).toBe(409)
    expect(state.feedback).toBeNull()
    expect(state.measuredKw).toBe(4860)
    applyEnergyOperation(state, { action: 'set-automatic', enabled: false }, at + 2000)
    expect(state.strategies).toEqual({ agc: true, avc: false, pfr: true, inr: true, pvr: true })
    expect(state.enabled).toBe(false)
    expect(applyEnergyOperation(state, step, at + 3000)).toBeUndefined()
    const feedback = state.feedback
    applyEnergyOperation(state, { action: 'set-automatic', enabled: true }, at + 4000)
    applyEnergyOperation(state, { action: 'set-automatic', enabled: false }, at + 5000)
    expect(state.feedback).toBe(feedback)
    expect(
      state.telemetry.changes
        .filter(({ issued }) => issued && state.targetKw === 5000)
        .filter(({ channel }) => channel === 'P'),
    ).toHaveLength(1)
  })
  it('limits dispatch to selected eligible turbines and rejects a scope change while engaged', () => {
    const state = makeEnergyState(at)
    const choose = (devices: string[]) =>
      applyEnergyOperation(state, { action: 'set-control-devices', devices }, at)
    expect(choose(['foreign'])?.status).toBe(400)
    expect(choose(['WTG-02', 'WTG-04', 'WTG-05'])).toBeUndefined()
    applyEnergyOperation(state, { action: 'set-target', channel: 'Q', target: 100 }, at)
    expect(state.feedback).toMatchObject({ status: 'blocked', units: 0 })
    applyEnergyOperation(state, { action: 'set-automatic', enabled: true }, at + 1000)
    expect(choose(['WTG-01'])?.status).toBe(409)
    applyEnergyOperation(state, { action: 'set-automatic', enabled: false }, at + 2000)
    choose([])
    expect(
      applyEnergyOperation(state, { action: 'set-automatic', enabled: true }, at + 3000)?.status,
    ).toBe(409)
    choose(['WTG-01', 'WTG-01'])
    expect(state.controlDevices).toEqual(['WTG-01'])
    applyEnergyOperation(state, { action: 'set-target', channel: 'Q', target: 150 }, at + 4000)
    expect(state.feedback).toMatchObject({ status: 'applied', units: 1, actual: 150 })
  })
  it('uses explicit unit disengagement for manual P/Q without a global button', () => {
    const state = makeEnergyState(at)
    const set = { action: 'set-unit-target', device: 'WTG-01', channel: 'P', target: 1250 } as const
    const change = (device: string, engaged: boolean) =>
      applyEnergyOperation(state, { action: 'set-unit-engaged', device, engaged }, at)
    expect(state.enabled).toBe(false)
    expect(applyEnergyOperation(state, set, at)?.status).toBe(409)
    expect(change('WTG-05', false)?.status).toBe(409)
    expect(change('WTG-01', false)).toBeUndefined()
    expect(state.telemetry.changes).toHaveLength(0)
    expect(applyEnergyOperation(state, set, at)).toBeUndefined()
    expect(state.devices[0]?.allocatedKw).toBe(1250)
    expect(change('WTG-01', true)).toBeUndefined()
    expect(applyEnergyOperation(state, { ...set, channel: 'Q' }, at)?.status).toBe(409)
    expect(state.telemetry.changes).toHaveLength(1)
  })
  it('reports the P target and preserves unparticipating measurements', () => {
    const state = manualState()
    applyEnergyOperation(state, { action: 'set-target', channel: 'P', target: 5200 }, at)
    expect(state.feedback).toEqual({
      status: 'applied',
      channel: 'P',
      at,
      units: 1,
      target: 5200,
      actual: 5200,
    })
    expect(state.devices.map((d) => d.measuredKw)).toEqual([1950, 1430, 1215, 605, 0])
    expect(state.history.at(-1)?.measuredKw).toBe(5200)
    expect(state.measuredKvar).toBe(315)
  })
  it('reports capacity limits rather than inventing achieved output', () => {
    const state = manualState()
    applyEnergyOperation(state, { action: 'set-target', channel: 'P', target: 9000 }, at)
    expect(state.feedback).toMatchObject({
      status: 'limited',
      target: 9000,
      actual: 6250,
      units: 1,
    })
    expect(state.devices[0]?.allocatedKw).toBe(3000)
  })
  it('does not apply P when the device only has Q authorization', () => {
    const state = manualState()
    applyEnergyOperation(state, {
      action: 'set-device-enabled',
      device: 'WTG-01',
      channel: 'P',
      enabled: false,
    })
    applyEnergyOperation(state, { action: 'set-target', channel: 'P', target: 5200 }, at)
    expect(state.feedback).toMatchObject({ status: 'blocked', actual: 4860, units: 0 })
    expect(state.targetKw).toBeNull()
    applyEnergyOperation(state, { action: 'set-target', channel: 'Q', target: -100 }, at)
    expect(state.feedback).toMatchObject({ status: 'applied', actual: -100, units: 1 })
    expect(state.devices[0]?.measuredKvar).toBe(-310)
    expect(state.measuredKw).toBe(4860)
  })
  it('does not authorize a local or offline turbine', () => {
    const state = manualState()
    for (const device of ['WTG-04', 'WTG-05']) {
      const result = applyEnergyOperation(state, {
        action: 'set-device-enabled',
        device,
        channel: 'P',
        enabled: true,
      })
      expect(result?.status).toBe(409)
    }
    expect(state.devices.filter((d) => d.authorized.P).map((d) => d.id)).toEqual(['WTG-01'])
  })
})
