import type { Sample, Selection, AnalysisSeries } from '../domain/exploration'
export function getSamples(selection: Selection, device = selection.device): Sample[] {
  const second = device === 'WTG-02'
  const generated = Array.from({ length: 300 }, (_, time) => {
    const regime = (Math.floor(time / 38) + Math.floor(time / 114)) % 3
    const wind = 6.5 + regime * 1.7 + Math.sin(time / 7) * 0.7 + Math.sin(time / 2.9) * 0.25
    const model = 13 * wind * wind
    const disturbance =
      time >= 145 && time <= 168 ? Math.sin(((time - 145) / 23) * Math.PI) * 165 : 0
    return {
      time,
      wind,
      model,
      regime,
      power: model - (second ? 33 : 0) + Math.sin(time / 3) * 24 - (second ? 0.4 : 1) * disturbance,
      load:
        240 +
        (second ? 9 : 0) +
        wind * 10 +
        15 * Math.sin((time * Math.PI) / 4) +
        (time >= 145 && time <= 168 ? 24 * Math.sin((time * Math.PI) / 2) : 0),
    }
  })
  return generated.slice(selection.start, selection.start + selection.length)
}

export function mockSeries(selection: Selection): AnalysisSeries {
  return {
    source: 'mock',
    datasetVersion: 'wind-hub-synthetic-v1',
    samples: getSamples(selection),
    comparison: getSamples(selection, selection.device === 'WTG-01' ? 'WTG-02' : 'WTG-01'),
  }
}
