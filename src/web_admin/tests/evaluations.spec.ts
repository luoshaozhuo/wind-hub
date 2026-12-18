import { it, expect } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { getResponse } from 'msw'
import { evaluationHandlers, statistics } from '../src/mocks/evaluations'
import { replayInput, percentiles, type Summary, type Verdict } from '../src/api/evaluations'
import { sessionHeaders } from '../src/mocks/authorization'
it('复核只能顺序追加，原判不变，非合格与不合格状态不进分母', async () => {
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
  const body = {
    farm_id: 'wh',
    opinion: '需核对测量时标',
    evidence_refs: original.evidence_refs,
    verdict: 'REVIEW_PENDING',
  }
  expect((await request(path + '/reviews', body, 'op'))?.status).toBe(201)
  expect((await request(path + '/reviews', body, 'op'))?.status).toBe(201)
  expect((await request(path + '/reviews', body))?.status).toBe(409)
  const after = await read()
  expect(after.summary.original_verdict).toBe('FAIL')
  expect(after.summary.effective_verdict).toBe('REVIEW_PENDING')
  expect(after.reviews).toHaveLength(1)
  const replay = await (await request('replays', replayInput(after)))!.json()
  const batch = replay.key.batch_id
  expect((await request('replays/' + batch + '?farm_id=other'))?.status).toBe(404)
  expect((await (await request('replays/' + batch + '?farm_id=wh'))!.json()).state).toBe(
    'COMPLETED',
  )
  const current = async () =>
    (await (await request('evaluations' + query))!.json()).items as Summary[]
  const [candidate] = (await (await request('evaluations' + query + '&batch_id=' + batch))!.json())
    .items
  expect(candidate.event_id).toBe(row.event_id)
  expect(candidate.key.result_id).not.toBe(row.key.result_id)
  expect(await current()).toHaveLength(rows.length)
  const adoption = 'evaluations/' + candidate.key.result_id + '/reviews'
  expect(
    (await request(adoption, { ...body, expected_selected_result_id: rows[0]!.key.result_id }))
      ?.status,
  ).toBe(409)
  expect(
    (
      await request(adoption, {
        ...body,
        verdict: 'FAIL',
        expected_selected_result_id: row.key.result_id,
      })
    )?.status,
  ).toBe(201)
  const selected = await current()
  expect(selected).toHaveLength(rows.length)
  expect(selected.find((r) => r.event_id === row.event_id)?.key.result_id).toBe(
    candidate.key.result_id,
  )
  expect((await read()).summary.effective_verdict).toBe('REVIEW_PENDING')
  expect(
    (await request(adoption, { ...body, expected_selected_result_id: row.key.result_id }))?.status,
  ).toBe(409)
  const missing = rows.find((s) => s.original_verdict === 'INCOMPLETE')!
  const gap = await (await request('evaluations/' + missing.key.result_id + '?farm_id=wh'))!.json()
  expect((await (await request('replays', replayInput(gap)))!.json()).state).toBe('PARTIAL')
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
  expect(statistics([after.summary], row.window)[0].denominator).toBe(0)
  expect(
    percentiles(
      [0, 20, null].map((value) => ({ ...row, metrics: [{ ...row.metrics[0], value }] })),
    )[0],
  ).toMatchObject({ count: 2, p50: 10, p90: 18 })
})
