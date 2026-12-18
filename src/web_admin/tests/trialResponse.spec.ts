import { it, expect } from 'vitest'
import { analyzeRound, expandScan } from '../src/domain/trialResponse'
import { trialEvidence } from '../src/mocks/trialEvidence'
import type { TrialPlan, Round } from '../src/api/trials'
it('等步长扫描禁止零步长、越界和无法到达的终点', () => {
  expect(expandScan(0.5, 1.5, 0.5)).toEqual([0.5, 1, 1.5])
  expect(expandScan(1, 0, -0.25)).toEqual([1, 0.75, 0.5, 0.25, 0])
  expect(expandScan(1, 2, 0)).toEqual([])
  expect(expandScan(-1, 1, 1)).toEqual([])
  expect(expandScan(1, 2, 0.3)).toEqual([])
})
it('群控冻结分配，缺失成员反馈时不得输出组指标', () => {
  const round = {
    started_at: '2026-12-18T00:00:00Z',
    status: { phase: 'COMPLETED', trial_id: 't', round_index: 1, config_hash: 'v' },
    device_ids: ['a', 'b'],
    cycle_ids: ['c'],
    case_no: 1,
    repeat_no: 1,
  } as Round
  const plan = {
    config_hash: 'v',
    hold_ms: 25000,
    cases: [{ step: 100, settings: [] }],
  } as TrialPlan
  const rows = round.device_ids.flatMap((device) =>
    trialEvidence('f', plan, round, { a: 2980, b: 1700 }, device),
  )
  const result = analyzeRound(round, rows)
  expect(result).toMatchObject({
    ok: true,
    target: 4780,
    allocated: 4750,
    residual: 30,
    settling: null,
  })
  expect(analyzeRound(round, rows.slice(1)).ok).toBe(false)
  expect(
    analyzeRound(
      round,
      rows.filter((r) => r.device_id === 'a'),
    ).ok,
  ).toBe(false)
  expect(
    analyzeRound(
      round,
      rows.map((r) => ({ ...r, sync_quality: 'UNKNOWN' })),
    ).ok,
  ).toBe(false)
})
