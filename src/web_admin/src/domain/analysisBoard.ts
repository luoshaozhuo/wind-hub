import { explorationMethods, windowSizes } from './exploration'
import type { AnalysisResult, Method, Selection } from './exploration'

export type AnalysisSnapshot = { selection: Selection; method: Method; parameter: number }
const key = 'wind-hub:explore:v1'
// Separate the reusable range from the next navigation's preconfigured card.
export function writeAnalysisSnapshot(snapshot: AnalysisSnapshot, handoff = false, farm = '') {
  try {
    sessionStorage.setItem(
      key + ':' + encodeURIComponent(farm) + (handoff ? ':handoff' : ''),
      JSON.stringify(snapshot),
    )
  } catch {
    /* Browser storage is optional. */
  }
}
export function readAnalysisSnapshot(handoff = false, farm = ''): AnalysisSnapshot | undefined {
  try {
    const id = key + ':' + encodeURIComponent(farm) + (handoff ? ':handoff' : '')
    const s = JSON.parse(sessionStorage.getItem(id) ?? 'null')
    if (handoff) sessionStorage.removeItem(id)
    if (
      s &&
      ['WTG-01', 'WTG-02'].includes(s.selection?.device) &&
      ['power', 'load'].includes(s.selection?.signal) &&
      [0, 30, 60].includes(s.selection?.start) &&
      windowSizes.includes(s.selection?.length) &&
      Object.prototype.hasOwnProperty.call(explorationMethods, s.method) &&
      typeof s.parameter === 'number' &&
      Number.isFinite(s.parameter)
    )
      return s
  } catch {
    /* Browser storage is optional. */
  }
}

export const analysisDefaults: Partial<Record<Method, number>> = {
  spectrum: 32,
  spectrogram: 32,
  stats: 10,
  association: 12,
  cluster: 3,
  anomaly: 3,
  fatigue: 3,
}
export const parameterLabels: Partial<Record<Method, string>> = {
  spectrum: '窗长（点）',
  spectrogram: '窗长（点）',
  stats: '分箱数',
  association: '最大滞后（秒）',
  cluster: '组数',
  anomaly: '阈值（σ）',
  load: '载荷谱工况',
  fatigue: '示例 S–N 斜率 m',
}
export function parameterOptionsFor(method: Method) {
  switch (method) {
    case 'spectrum':
    case 'spectrogram':
      return [32, 64]
    case 'stats':
      return [6, 10, 16, 20]
    case 'association':
      return [6, 12, 24, 30]
    case 'cluster':
      return [2, 3, 4]
    case 'anomaly':
      return [2, 3, 4, 5]
    case 'load':
      return [0, 1, 2, 3]
    case 'fatigue':
      return [3, 4, 5]
    default:
      return []
  }
}

export function downloadAnalysis(
  selection: Selection,
  method: Method,
  parameter: number,
  result: AnalysisResult,
  series: Pick<import('./exploration').AnalysisSeries, 'source' | 'datasetVersion'>,
) {
  const record = {
    source: series.source,
    datasetVersion: series.datasetVersion,
    selection,
    method,
    parameter,
    result,
  }
  const blob = new Blob([JSON.stringify(record, null, 2)], {
    type: 'application/json;charset=utf-8',
  })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = 'wind-hub-analysis-' + method + '.json'
  link.click()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}
