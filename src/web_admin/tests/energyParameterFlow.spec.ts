import { describe, expect, it } from 'vitest'
import {
  capabilityPoints,
  contextKey,
  contextFrom,
  groupChanges,
  groupError,
  graph,
  isEditable,
  materialize,
  modeOptions,
  parameterFields,
  nodeTone,
  stepDescriptions,
  type Context,
} from '../src/domain/energyParameterFlow'

describe('EM control parameter Mock configuration', () => {
  it('declares each process node exactly once and separates fixed and external rules', () => {
    expect(new Set(graph.map(([id]) => id)).size).toBe(25)
    for (const node of [
      'redis',
      'commander',
      'devices',
      'collector',
      'sink',
      'p-arb',
      'q-arb',
      'joint',
      'safety',
    ] as const)
      expect(isEditable(node)).toBe(false)
    expect(modeOptions('p-controller')).toEqual(['AGC', 'PFR', 'INR'])
    expect(modeOptions('q-controller')).toEqual(['AVC', 'PVR'])
  })
  it('distinguishes channel color from editing permissions and explains every actionable node', () => {
    expect(nodeTone('p-arb')).toBe('p')
    expect(isEditable('p-arb')).toBe(false)
    expect(nodeTone('p-controller')).toBe('p')
    expect(isEditable('p-controller')).toBe(true)
    expect(nodeTone('q-arb')).toBe('q')
    expect(nodeTone('joint')).toBe('shared')
    expect(nodeTone('signal')).toBe('shared')
    expect(nodeTone('tracking')).toBe('neutral')
    expect(nodeTone('collector')).toBe('neutral')
    expect(isEditable('collector')).toBe(false)
    expect(nodeTone('commander')).toBe('neutral')
    for (const [id, , lane] of graph)
      if (lane !== 'outside') expect(stepDescriptions[id], id).toBeTruthy()
    expect(stepDescriptions.global).toBeTruthy()
  })
  it('uses separate mode, device, and upper/lower draft contexts', () => {
    const up: Context = { id: 'p-allocation', mode: 'AGC', direction: 'up' }
    const down: Context = { ...up, direction: 'down' }
    expect(contextFrom(contextKey(up))).toMatchObject(up)
    expect(materialize(up).values.strategy).toBe('proportional')
    expect(materialize(down).values.strategy).toBe('equal')
    expect(materialize({ id: 'capability', device: 'PV-01' }).values.pRated).toBe(1800)
  })
  it('normalizes selectors and only exposes fields relevant to the selected algorithms', () => {
    const c: Context = { id: 'p-controller', mode: 'AGC' }
    const controller = materialize(c, { values: { law: 'PID' } })
    expect(controller.values).toMatchObject({
      kp: 1,
      ki: 0.1,
      kd: 0.02,
      antiWindup: 'conditional',
      df: 0.1,
    })
    expect(
      materialize(c, { ...controller, values: { ...controller.values, law: 'direct' } }).values.kd,
    ).toBeUndefined()
    const a: Context = { id: 'q-allocation', mode: 'AVC', direction: 'up' }
    const optimized = materialize(a, {
      values: { strategy: 'optimization', objective: 'balanced', solver: 'LP' },
    })
    expect(optimized.values).toMatchObject({ solver: 'QP', loading: 80 })
    expect(optimized.values.weight).toBeUndefined()
    const priority = materialize(a, { values: { strategy: 'priority' } })
    expect(priority.order).toHaveLength(5)
  })
  it('validates PFR assembly and directional compound limits', () => {
    const p: Context = { id: 'p-target', mode: 'PFR' }
    const valid = materialize(p, { values: { combine: '2', targetKind: '增量' } })
    expect(valid.values.combine).toBe('1')
    expect(valid.values.agcGain).toBe(0)
    expect(parameterFields(p, valid.values).find((f) => f.key === 'combine')?.options?.length).toBe(
      1,
    )
    expect(groupError(p, { ...valid, values: { ...valid.values, combine: '2' } })).toBeTruthy()
    expect(materialize(p, { values: { targetKind: '绝对值', combine: '0' } }).values.combine).toBe(
      '0',
    )
    const i: Context = { id: 'internal', mode: 'INR' }
    expect(groupError(i, materialize(i, { values: { on: 0.1, off: 0.2 } }))).toContain('退出阈值')
    const a: Context = { id: 'p-allocation', mode: 'AGC', direction: 'up' }
    expect(
      groupError(
        a,
        materialize(a, { values: { strategy: 'proportional', weight: 'mixed', weight1: 0.3 } }),
      ),
    ).toContain('之和')
  })
  it('previews circular capability inside joint bounds and rejects an infeasible envelope', () => {
    const c: Context = { id: 'capability', device: 'WTG-01' }
    const g = materialize(c, {
      values: {
        capability: 'circle',
        sRated: 2500,
        policy: 'reserve',
        pReserve: 100,
        qReserve: 100,
      },
    })
    const points = capabilityPoints(g.values)
    expect(points.length).toBeGreaterThan(80)
    expect(points[0]).toEqual(points[points.length - 1])
    for (const [p, q] of points) {
      expect(Math.hypot(p!, q!)).toBeLessThanOrEqual(2500.0000001)
      expect(p).toBeGreaterThanOrEqual(100)
      expect(Math.abs(q!)).toBeLessThanOrEqual(800)
    }
    expect(
      groupError(
        c,
        materialize(c, { values: { capability: 'circle', sRated: 50, pMin: 200, pMax: 300 } }),
      ),
    ).toContain('没有共同可行区间')
  })
  it('validates wind curve order, bindings, and shows a contextual comparison', () => {
    const wind: Context = { id: 'available', device: 'WTG-01' }
    const badCurve = materialize(wind, {
      values: { powerModel: 'wind' },
      curve: [
        { wind: 5, power: 3 },
        { wind: 4, power: 1 },
      ],
    })
    expect(groupError(wind, badCurve)).toContain('严格递增')
    const binding: Context = { id: 'binding' }
    const bindings = materialize(binding).bindings!
    const revised = {
      values: {},
      bindings: bindings.map((b, i) => (i === 0 ? { ...b, ttl: 9 } : b)),
    }
    expect(groupError(binding, revised)).toBe('')
    expect(groupChanges({ [contextKey(binding)]: revised })).toEqual([
      expect.objectContaining({
        context: '测点绑定',
        field: '测点 并网有功',
        before: expect.stringContaining('3 s'),
        after: expect.stringContaining('9 s'),
      }),
    ])
    expect(groupChanges({ [contextKey(wind)]: materialize(wind) })).toEqual([])
  })
  it('all complete initial Mock fixtures satisfy their field validation', () => {
    for (const [id] of graph) {
      if (!isEditable(id)) continue
      for (const mode of modeOptions(id).length ? modeOptions(id) : [undefined]) {
        const c: Context = { id, mode, device: 'WTG-01' }
        const group = materialize(c)
        if (id === 'internal' && mode === 'PFR') {
          expect(groupError(c, group)).toContain('额定频率')
          Object.assign(group.values, { frequency: 50, droop: 100 })
        }
        expect(groupError(c, group), id).toBe('')
      }
    }
  })
})
