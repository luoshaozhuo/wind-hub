import { defineComponent } from 'vue'
import { shallowMount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import TurbineMultiAxisTrend from '../src/components/workbench/TurbineMultiAxisTrend.vue'
import WorkbenchChart from '../src/components/workbench/WorkbenchChart.vue'
import type { TurbineTrendSeries } from '../src/domain/turbineScope'

describe('one plot with shared time and separate value axes', () => {
  it('overlays series, shares compatible axes, and keeps the grid fixed during legend changes', async () => {
    const series: TurbineTrendSeries[] = [
      { pointId: 'p', unit: 'kW', data: [[1000, 900]] },
      { pointId: 'q', unit: 'kvar', data: [[1000, 300]] },
      { pointId: 'wind', unit: 'm/s', data: [[1000, 8]] },
      { pointId: 'agc', axisGroup: 'p', dashed: true, unit: 'kW', data: [[1000, 910]] },
    ]
    const tag = defineComponent({
      emits: ['change'],
      template: '<button @click="$emit(\'change\')"><slot /></button>',
    })
    const chart = shallowMount(TurbineMultiAxisTrend, {
      props: {
        device: 'WTG-01',
        preference: 'multi-axis-trend-test',
        series,
        extent: { from: 0, to: 2000 },
        zoom: true,
        legendItems: series.map(({ pointId }) => ({ id: pointId, label: pointId })),
      },
      global: { stubs: { ElCheckTag: tag } },
    })
    const getOption = () => chart.getComponent(WorkbenchChart).props('option')
    const full = getOption()
    expect(Array.isArray(full.grid)).toBe(false)
    expect(full.xAxis).toMatchObject({ type: 'time', min: 0, max: 2000 })
    expect(full.yAxis).toMatchObject([
      { show: true, position: 'left', offset: 0, name: 'kW' },
      { show: true, position: 'right', offset: 0, name: 'kvar' },
      { show: true, position: 'left', offset: 38, name: 'm/s' },
    ])
    expect(full.series).toMatchObject([
      { id: 'p', xAxisIndex: 0, yAxisIndex: 0 },
      { id: 'q', xAxisIndex: 0, yAxisIndex: 1 },
      { id: 'wind', xAxisIndex: 0, yAxisIndex: 2 },
      { id: 'agc', xAxisIndex: 0, yAxisIndex: 0, lineStyle: { type: 'dashed' } },
    ])
    const [p, , , agc] = chart.findAll('button')
    await p!.trigger('click')
    expect(getOption().yAxis).toMatchObject([{ show: true }, { show: true }, { show: true }])
    await agc!.trigger('click')
    expect(getOption().yAxis).toMatchObject([{ show: false }, { show: true }, { show: true }])
    expect(getOption().grid).toEqual(full.grid)
    expect(getOption().series).toMatchObject([
      { id: 'q', yAxisIndex: 1 },
      { id: 'wind', yAxisIndex: 2 },
    ])
    localStorage.clear()
  })
})
