import { nextTick } from 'vue'
import { shallowMount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import TurbineMultiAxisTrend from '../src/components/workbench/TurbineMultiAxisTrend.vue'
import WorkbenchChart from '../src/components/workbench/WorkbenchChart.vue'
import { workbenchTrendLanes } from '../src/utils/chartTheme'
import type { TurbineTrendSeries } from '../src/domain/turbineScope'

describe('stacked lanes with shared time', () => {
  it('aligns rows, shares compatible axes, and keeps chart height stable during legend changes', async () => {
    const series: TurbineTrendSeries[] = [
      { pointId: 'p', unit: 'kW', data: [[1000, 900]] },
      { pointId: 'q', unit: 'kvar', data: [[1000, 300]] },
      { pointId: 'wind', unit: 'm/s', data: [[1000, 8]] },
      { pointId: 'agc', axisGroup: 'p', dashed: true, unit: 'kW', data: [[1000, 910]] },
    ]
    const chart = shallowMount(TurbineMultiAxisTrend, {
      props: {
        device: 'WTG-01',
        preference: 'multi-axis-trend-test',
        series,
        extent: { from: 0, to: 2000 },
        zoom: true,
        legendItems: series.map(({ pointId }) => ({ id: pointId, label: pointId })),
      },
    })
    const getOption = () => chart.getComponent(WorkbenchChart).props('option')
    const full = getOption()
    expect(full.grid).toMatchObject([
      { top: 45, left: 54, height: 52 },
      { top: 127, left: 54 },
      { top: 209, left: 54 },
    ])
    expect(full.xAxis).toMatchObject([
      { type: 'time', min: 0, max: 2000, axisLabel: { show: false } },
      { type: 'time', min: 0, max: 2000, axisLabel: { show: false } },
      { type: 'time', min: 0, max: 2000, axisLabel: { show: true } },
    ])
    expect(full.yAxis).toMatchObject([
      { gridIndex: 0, name: 'kW', nameGap: 8, offset: 7 },
      { gridIndex: 1, name: 'kvar' },
      { gridIndex: 2, name: 'm/s' },
    ])
    expect(full.series).toMatchObject([
      { id: 'p', xAxisIndex: 0, yAxisIndex: 0, clip: true },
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
    expect(full.title).toMatchObject({ left: 10, top: 7, text: 'WTG-01' })
    expect(full.legend).toMatchObject({ type: 'scroll', selected: { p: true, agc: true } })
    chart
      .getComponent(WorkbenchChart)
      .vm.$emit('legendChange', { p: false, agc: true, q: true, wind: true })
    await nextTick()
    expect(getOption().yAxis).toMatchObject([{ name: 'kW' }, { name: 'kvar' }, { name: 'm/s' }])
    chart
      .getComponent(WorkbenchChart)
      .vm.$emit('legendChange', { p: false, agc: false, q: true, wind: true })
    await nextTick()
    expect(getOption().yAxis).toMatchObject([{ name: 'kvar' }, { name: 'm/s' }])
    expect(plot.getAttribute('style')).toBe(fullStyle)
    expect(getOption().series).toMatchObject([
      { id: 'p', data: [] },
      { id: 'q', yAxisIndex: 0 },
      { id: 'wind', yAxisIndex: 1 },
      { id: 'agc', data: [] },
    ])
    chart
      .getComponent(WorkbenchChart)
      .vm.$emit('legendChange', { p: false, agc: false, q: false, wind: false })
    await nextTick()
    expect(getOption().legend).toMatchObject({
      selected: { p: false, agc: false, q: false, wind: false },
    })
    expect(getOption().xAxis).toMatchObject({ show: false })
    localStorage.clear()
  })
})

it('keeps nearby adaptive tick labels distinct above one thousand', () => {
  const { yAxis } = workbenchTrendLanes([{ unit: 'kW', color: '#2563a6', min: 1561, max: 1620 }], {
    top: 45,
    height: 151,
    laneGap: 30,
  })
  const label = yAxis[0]!.axisLabel.formatter
  expect([label(1570), label(1580), label(1590)]).toEqual(['1,570', '1,580', '1,590'])
})

it('applies each height per visible Y axis without duplicating a shared command lane or changing time', async () => {
  const series: TurbineTrendSeries[] = [
    { pointId: 'p', unit: 'kW', data: [[1000, 900]] },
    { pointId: 'command', axisGroup: 'p', unit: 'kW', data: [[1000, 910]] },
    { pointId: 'q', unit: 'kvar', data: [[1000, 300]] },
  ]
  const chart = shallowMount(TurbineMultiAxisTrend, {
    props: {
      device: 'WTG-01',
      preference: 'lane-height-test',
      series,
      legendItems: series.map(({ pointId }) => ({ id: pointId, label: pointId })),
      extent: { from: 0, to: 2000 },
      laneHeight: 'standard',
    },
  })
  const plot = chart.getComponent(WorkbenchChart)
  for (const [laneHeight, height] of [
    ['compact', 40],
    ['standard', 52],
    ['tall', 76],
  ] as const) {
    await chart.setProps({ laneHeight })
    expect(plot.props('option').grid).toMatchObject([{ height }, { height }])
    expect(plot.props('option').xAxis).toMatchObject([
      { min: 0, max: 2000 },
      { min: 0, max: 2000 },
    ])
  }
  plot.vm.$emit('legendChange', { p: true, command: true, q: false })
  await nextTick()
  expect(plot.props('option').grid).toMatchObject([{ height: 76 }])
  localStorage.clear()
})
