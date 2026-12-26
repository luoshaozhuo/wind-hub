import { describe, it, expect } from 'vitest'
import {
  channel,
  controlStages,
  draftError,
  fields,
  normalizedDraft,
} from '../src/domain/energyOptions'

describe('EnergyManager preview option sections', () => {
  it('separates all stages and binds target options to verified mode and source combinations', () => {
    expect(controlStages.map(([id]) => id)).toEqual([
      'input',
      'calculation',
      'allocation',
      'capability',
      'dispatch',
      'startup',
    ])
    expect(channel('PFR')).toBe('P')
    expect(channel('PVR')).toBe('Q')
    expect(fields('input', 'PFR', {}, 'P').find((f) => f.key === 'source')?.options).toEqual([
      ['grpc', 'gRPC'],
      ['redis', 'Redis'],
      ['internal', '内部触发'],
    ])
    expect(
      normalizedDraft('input', 'PVR', { source: 'internal', targetKind: 'reactive' }, 'Q')
        .targetKind,
    ).toBe('voltage')
    expect(
      draftError(
        'input',
        'INR',
        { ...normalizedDraft('input', 'INR', { source: 'internal' }, 'P'), release: 0.2 },
        'P',
      ),
    ).toContain('退出阈值')
    expect(
      draftError('input', 'AVC', normalizedDraft('input', 'AVC', { source: 'redis' }, 'Q'), 'Q'),
    ).toContain('Redis')
  })
  it('reveals solver and coefficient fields conditionally and checks invalid drafts', () => {
    expect(normalizedDraft('calculation', 'AGC', { law: 'PID' }, 'P')).toMatchObject({
      kp: 1,
      ki: 0,
      kd: 0,
    })
    expect('kd' in normalizedDraft('calculation', 'AGC', { law: 'PI', kd: 3 }, 'P')).toBe(false)
    const draft = normalizedDraft(
      'allocation',
      'AGC',
      { strategy: 'optimization', objective: 'balanced', weight: 'mixed' },
      'P',
    )
    expect(draft.loading).toBe(0.8)
    expect(draftError('allocation', 'AGC', { ...draft, weight1: 0.5 }, 'P')).toContain('系数之和')
    expect(
      normalizedDraft('dispatch', 'AVC', { semantic: 'curtailment_upper_limit' }, 'Q').semantic,
    ).toBe('power_tracking')
  })
})
