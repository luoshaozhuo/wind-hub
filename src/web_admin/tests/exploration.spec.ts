import { describe, expect, it } from 'vitest'
import {
  analysisThemes,
  toolCategories,
  categoryForMethod,
  explorationMethods,
  analyzeSeries,
  loadRegimeCycles,
  rainflow,
} from '../src/domain/exploration'
import type { Selection, Method } from '../src/domain/exploration'
import { defaultPage, resolveLocation } from '../src/domain/workspaces'

import { getSamples, mockSeries } from '../src/mocks/exploration'
const runAnalysis = (selection: Selection, method: Method, parameter: number) =>
  analyzeSeries(selection, method, parameter, mockSeries(selection))
const power: Selection = { device: 'WTG-01', signal: 'power', start: 60, length: 240 }

describe('data exploration preview', () => {
  it('defaults to Data Workbench and keeps the independent tool and six themes at the same level', () => {
    const ws = resolveLocation('#/analysis').workspace
    expect(defaultPage(ws)).toBe('Explore')
    expect(ws.sections[0].pages.map(([, label]) => label)).toEqual([
      '数据工作台',
      '分析工具',
      '异常识别',
      '故障归因',
      '对比验证',
      '疲劳损伤',
      '工况归集',
      '模型偏差',
    ])
    expect(resolveLocation('#/analysis/AnalysisLoad').page).toBe('AnalysisRegime')
    for (const [id] of analysisThemes) expect(resolveLocation('#/analysis/' + id).page).toBe(id)
  })
  it('keeps time aligned across devices and uses only held-out samples for model scoring', () => {
    expect(getSamples(power).map((r) => r.time)).toEqual(
      getSamples(power, 'WTG-02').map((r) => r.time),
    )
    const predicted = runAnalysis(power, 'identify', 0)
    expect(predicted.series[0].data[0][0]).toBe(60 + Math.floor(240 * 0.7))
    expect(predicted.series[1].data).toHaveLength(72)
  })
  it('computes a reproducible 1 Hz time-frequency map and enforces physical load input', () => {
    const result = runAnalysis(power, 'spectrogram', 64)
    expect(result.heat?.points.length).toBeGreaterThan(0)
    expect(result.heat?.y).toHaveLength(33)
    expect(result.heat?.y[32]).toBe(0.5)
    expect(runAnalysis(power, 'spectrogram', 64)).toEqual(result)
    expect(() => runAnalysis(power, 'load', 0)).toThrow('需要载荷通道')
    expect(rainflow([0, 3, 0])).toEqual([
      { range: 3, weight: 0.5 },
      { range: 3, weight: 0.5 },
    ])
  })
  it('returns finite chart values for every method on eligible sample data', () => {
    for (const method of Object.keys(explorationMethods) as Method[]) {
      const selection =
        method === 'load' || method === 'fatigue' ? { ...power, signal: 'load' as const } : power
      const result = runAnalysis(selection, method, 0)
      expect(JSON.stringify(result)).not.toMatch(/NaN|Infinity|null/)
      expect((result.heat?.points.length ?? 0) + result.series.length).toBeGreaterThan(0)
    }
  })
})

it('does not connect disjoint operating intervals, and reports fatigue only for a load input', () => {
  const rows = [0, 3, 80, 85].map((load, time) => ({
    time: time < 2 ? time : time + 10,
    load,
    power: 0,
    model: 0,
    wind: 0,
    regime: 1,
  }))
  expect(loadRegimeCycles(rows, 1)).toEqual([
    { range: 3, weight: 0.5 },
    { range: 5, weight: 0.5 },
  ])
  expect(() => runAnalysis(power, 'fatigue', 3)).toThrow('需要载荷通道')
  expect(runAnalysis({ ...power, signal: 'load' }, 'fatigue', 3).metrics[0][0]).toContain(
    '窗口损伤',
  )
})

it('restricts tool routes to Data Exploration and maps topic methods to their category', () => {
  for (const category of toolCategories) {
    expect(resolveLocation('#/analysis/' + category.id).page).toBe(category.id)
    expect(resolveLocation('#/admin/' + category.id).page).not.toBe(category.id)
  }
  expect(resolveLocation('#/analysis/AnalysisMethods').page).toBe('ToolSignal')
  expect(categoryForMethod('association')?.id).toBe('ToolAssociation')
  expect(toolCategories.map(({ label }) => label)).toEqual([
    '时频域分析',
    '概率统计',
    '系统辨识',
    '关联分析',
    '判别与回归',
    '降维聚类',
  ])
  expect(categoryForMethod('fatigue')).toBeUndefined()
  expect(resolveLocation('#/analysis/ToolSpecialty').page).toBe('ToolSignal')
  expect(resolveLocation('#/analysis/AnalysisFatigue').page).toBe('AnalysisFatigue')
})
