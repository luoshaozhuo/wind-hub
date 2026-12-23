import { it, expect } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { getResponse } from 'msw'
import { evaluationHandlers, statistics } from '../src/mocks/evaluations'
import { percentiles, type Summary, type Verdict } from '../src/api/evaluations'
import { sessionHeaders } from '../src/mocks/authorization'
it('预览拒绝历史写入，非合格与不合格状态不进分母', async () => {
  setActivePinia(createPinia())
  const handlers = evaluationHandlers(
    (farm) => farm === 'wh',
    () => 'snapshot',
  )
  const request = async (path: string, input?: unknown, key: string = crypto.randomUUID()) =>
    getResponse(
      handlers,
      new Request(
        'http://mock/api/v1/' + path,
        input
          ? {
              method: 'POST',
              headers: {
                'Content-Type': 'application/json',
                ...sessionHeaders(),
                'Idempotency-Key': key,
              },
              body: JSON.stringify(input),
            }
          : {},
      ),
    )
  const query = '?farm_id=wh&from=2020-01-01T00:00:00Z&to=2040-01-01T00:00:00Z'
  const rows: Summary[] = (await (await request('evaluations' + query))!.json()).items
  const row = rows.find((s) => s.effective_verdict === 'FAIL')!
  const path = 'evaluations/' + encodeURIComponent(row.key.result_id)
  const read = async () => (await request(path + '?farm_id=wh'))!.json()
  const original = await read()
  expect(original.summary.key.result_id).toBe(row.key.result_id)
  expect((await request('replays', { farm_id: 'wh' }))?.status).toBe(403)
  expect((await request('evaluation-deletions', { farm_id: 'wh' }))?.status).toBe(403)
  expect((await read()).summary).toEqual(original.summary)
  const cases: Verdict[] = [
    'FAIL',
    'PASS',
    'EXEMPT',
    'INCOMPLETE',
    'NOT_APPLICABLE',
    'REVIEW_PENDING',
  ]
  expect(
    statistics(
      cases.map((effective_verdict) => ({ ...row, effective_verdict })),
      row.window,
    )[0],
  ).toMatchObject({ numerator: 1, denominator: 2, exempt: 1, incomplete: 1 })
  expect(
    statistics([{ ...original.summary, effective_verdict: 'EXEMPT' }], row.window)[0].denominator,
  ).toBe(0)
  expect(
    percentiles(
      [0, 20, null].map((value) => ({ ...row, metrics: [{ ...row.metrics[0], value }] })),
    )[0],
  ).toMatchObject({ count: 2, p50: 10, p90: 18 })
})
