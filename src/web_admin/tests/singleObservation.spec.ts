import { shallowMount } from '@vue/test-utils'
import { expect, it } from 'vitest'
import EnergyTurbineObservation from '../src/components/workbench/EnergyTurbineObservation.vue'
import TurbineMultiAxisTrend from '../src/components/workbench/TurbineMultiAxisTrend.vue'

it('shows native single-unit movement by default and restores the rated preset on request', async () => {
  const chart = shallowMount(EnergyTurbineObservation, {
    props: {
      fixed: true,
      preferenceScope: 'single-observation-test',
      variables: ['measuredKw', 'nacelleWindSpeed', 'commandP'],
      devices: [{ id: 'a', group: 'g', ratedKw: 3000, communicating: true }],
      frames: [
        { at: 1, farm: [], units: { a: [1603, null, 8.1, null, null, null] } },
        { at: 1001, farm: [], units: { a: [1625, null, 8.5, null, null, null] } },
      ],
    },
  })
  const ranges = () => chart.getComponent(TurbineMultiAxisTrend).props('axisRanges')
  expect(ranges()).toEqual({
    measuredKw: { min: 1603, max: 1625 },
    nacelleWindSpeed: { min: 8.1, max: 8.5 },
  })
  await chart.setProps({ singleAxisMode: 'fixed' })
  expect(ranges()).toEqual({
    measuredKw: { min: 0, max: 3000 },
    nacelleWindSpeed: { min: 0, max: 12 },
  })
})
