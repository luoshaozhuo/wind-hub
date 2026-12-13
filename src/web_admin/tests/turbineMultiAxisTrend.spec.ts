import { defineComponent } from 'vue'
import { shallowMount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import TurbineMultiAxisTrend from '../src/components/workbench/TurbineMultiAxisTrend.vue'
import WorkbenchChart from '../src/components/workbench/WorkbenchChart.vue'
import type { TurbineTrendSeries } from '../src/domain/turbineScope'

describe('stacked lanes with shared time', () => {
  it('aligns rows, shares compatible axes, and keeps chart height stable during legend changes', async () => {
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
    expect(full.grid).toMatchObject([
      { top: 40, left: 47 },
      { top: 110, left: 47 },
      { top: 180, left: 47 },
    ])
    expect(full.xAxis).toMatchObject([
      { type: 'time', min: 0, max: 2000, axisLabel: { show: false } },
      { type: 'time', min: 0, max: 2000, axisLabel: { show: false } },
      { type: 'time', min: 0, max: 2000, axisLabel: { show: true } },
    ])
    expect(full.yAxis).toMatchObject([
      { gridIndex: 0, name: 'kW' },
      { gridIndex: 1, name: 'kvar' },
      { gridIndex: 2, name: 'm/s' },
    ])
    expect(full.series).toMatchObject([
      { id: 'p', xAxisIndex: 0, yAxisIndex: 0 },
      { id: 'q', xAxisIndex: 1, yAxisIndex: 1 },
      { id: 'wind', xAxisIndex: 2, yAxisIndex: 2 },
      { id: 'agc', xAxisIndex: 0, yAxisIndex: 0, lineStyle: { type: 'dashed' } },
    ])
    expect(full.visualMap).toMatchObject([
      { seriesIndex: 0, dimension: 1, min: 900, max: 910 },
      { seriesIndex: 1, dimension: 1 },
      { seriesIndex: 2, dimension: 1 },
      { seriesIndex: 3, dimension: 1, min: 900, max: 910 },
    ])
    const plot = chart.getComponent(WorkbenchChart).element
    const fullStyle = plot.getAttribute('style')
    const [p, , , agc] = chart.findAll('button')
    await p!.trigger('click')
    expect(getOption().yAxis).toMatchObject([{ name: 'kW' }, { name: 'kvar' }, { name: 'm/s' }])
    await agc!.trigger('click')
    expect(getOption().yAxis).toMatchObject([{ name: 'kvar' }, { name: 'm/s' }])
    expect(plot.getAttribute('style')).toBe(fullStyle)
    expect(getOption().series).toMatchObject([
      { id: 'q', yAxisIndex: 0 },
      { id: 'wind', yAxisIndex: 1 },
    ])
    localStorage.clear()
  })
})
