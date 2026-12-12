import { beforeEach, describe, expect, it } from 'vitest'
import {
  parameterOptionsFor,
  readAnalysisSnapshot,
  writeAnalysisSnapshot,
} from '../src/domain/analysisBoard'
import type { AnalysisSnapshot } from '../src/domain/analysisBoard'

const snapshot: AnalysisSnapshot = {
  selection: { device: 'WTG-02', signal: 'load', start: 30, length: 120 },
  method: 'association',
  parameter: 24,
}

describe('analysis board and theme handoff', () => {
  beforeEach(() => sessionStorage.clear())

  it('keeps the saved range separate from one-time theme handoff', () => {
    writeAnalysisSnapshot(snapshot)
    const handoff: AnalysisSnapshot = { ...snapshot, method: 'stats', parameter: 10 }
    writeAnalysisSnapshot(handoff, true)
    expect(readAnalysisSnapshot(true)).toEqual(handoff)
    expect(readAnalysisSnapshot(true)).toBeUndefined()
    expect(readAnalysisSnapshot()).toEqual(snapshot)
  })

  it('rejects unsupported saved ranges and retains method-specific settings', () => {
    writeAnalysisSnapshot({ ...snapshot, selection: { ...snapshot.selection, start: 91 } })
    expect(readAnalysisSnapshot()).toBeUndefined()
    expect(parameterOptionsFor('association')).toContain(24)
    expect(parameterOptionsFor('identify')).toEqual([])
  })
})
