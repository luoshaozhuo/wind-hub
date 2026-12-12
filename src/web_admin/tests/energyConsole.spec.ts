import { describe, expect, it } from 'vitest'
import { applyEnergyOperation, makeEnergyState } from '../src/mocks/energyConsole'
import { energyModes } from '../src/domain/workbench'

const at = 1_700_000_000_000
const manualState = () => {
  const state = makeEnergyState(at)
  applyEnergyOperation(state, { action: 'set-enabled', enabled: true })
  applyEnergyOperation(state, { action: 'set-mode', mode: 'manual' })
  return state
}

describe('energy console Mock control', () => {
  it('allows switching modes but rejects targets outside enabled manual mode', () => {
    const state = makeEnergyState(at)
    const operation = { action: 'set-target', channel: 'P', target: 5000 } as const
    expect(applyEnergyOperation(state, operation)?.status).toBe(409)
    applyEnergyOperation(state, { action: 'set-enabled', enabled: true })
    for (const { id } of energyModes.filter(({ id }) => id !== 'manual')) {
      expect(applyEnergyOperation(state, { action: 'set-mode', mode: id })).toBeUndefined()
      expect(applyEnergyOperation(state, operation)?.status).toBe(409)
    }
    expect(state.feedback).toBeNull()
    expect(state.measuredKw).toBe(4860)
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
