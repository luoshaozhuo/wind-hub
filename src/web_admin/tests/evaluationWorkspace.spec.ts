import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { it, expect, vi } from 'vitest'
import { openConfig, taskBindings } from '../src/native-config/database'
import { policyCatalog } from '../src/mocks/policies'
import { withEvaluation, targets, farm, tracking } from '../src/mocks/evaluationDemo'
vi.mock('sql.js/dist/sql-wasm.wasm?url', () => ({
  default: resolve('node_modules/sql.js/dist/sql-wasm.wasm'),
}))
it('独立演示库通过服务、规则和可靠分发关联十二台风机，不改变原库', async () => {
  const seed = await openConfig(
    Uint8Array.from(readFileSync('release-baseline/default_db.sqlite3')),
  )
  const data = await withEvaluation(seed)
  expect(await taskBindings(seed, 'task_evaluation', farm)).toHaveLength(0)
  expect(await taskBindings(data, 'task_evaluation', farm)).toHaveLength(3)
  const items = (await policyCatalog(data, farm)).items
  const t = items.find((v) => v.id === tracking)!
  expect(t.spec.target_ids).toEqual(targets)
  expect(t.spec.signal_bindings).toHaveLength(36)
  expect(items.find((v) => v.id === t.spec.rule_id)?.kind).toBe('rule')
  expect(items.find((v) => v.id === t.spec.service_id)?.kind).toBe('evaluator')
})

it('示例原始时序按 100 ms 对齐，缺测区间不按零值绘制', async () => {
  vi.stubEnv('VITE_DEMO_WORKSPACE', '1')
  try {
    const { eventSamples, signals } = await import('../src/mocks/evaluationDemo')
    const result = eventSamples(
      {
        farm,
        deviceId: targets[0],
        pointIds: signals.map((s) => s[1]),
        startTime: '2026-12-23T00:00:00Z',
        endTime: '2026-12-23T00:01:22Z',
      },
      0,
    )!
    expect(result.rowCount).toBe(2460)
    for (const s of result.series) {
      expect(s.rows.filter((x) => x.quality === 'GOOD')).toHaveLength(803)
      expect(s.rows[363].value).toBeNull()
      expect(s.rows[819].time).toBe('2026-12-23T00:01:21.900Z')
    }
  } finally {
    vi.unstubAllEnvs()
  }
})
import { breakdown, timeBuckets } from '../src/domain/evaluationAnalysis'
import type { Summary, Verdict } from '../src/api/evaluations'
it('机组与时间联动按左闭右开分段，缺测不计入合格率分母', () => {
  const row = (n: number, v: Verdict, id: string) =>
    ({
      window: { start: new Date(n).toISOString() },
      target_id: id,
      effective_verdict: v,
    }) as Summary
  const data = [
    row(0, 'INCOMPLETE', 'A'),
    row(49, 'FAIL', 'B'),
    row(50, 'PASS', 'A'),
    row(100, 'EXEMPT', 'B'),
  ]
  const bins = timeBuckets(data, { start: 0, end: 100 }, ['A', 'B'], 2)
  expect(bins.map((b) => b.total)).toEqual([2, 1])
  expect(bins[0].cells[1].fail).toBe(1)
  expect(bins[1].cells[0].pass).toBe(1)
  expect(breakdown(data).rate).toBe('50.0%')
  expect(bins[0].cells[0].rate).toBe('—')
})
it('自选测点支持仅取叶轮转速，并保留其单位和原始时间', async () => {
  vi.stubEnv('VITE_DEMO_WORKSPACE', '1')
  try {
    const { eventSamples } = await import('../src/mocks/evaluationDemo')
    const r = eventSamples(
      {
        farm,
        deviceId: targets[0],
        pointIds: ['rotor_speed'],
        startTime: '2026-12-23T00:00:00Z',
        endTime: '2026-12-23T00:01:22Z',
      },
      1,
    )!
    expect(r.rowCount).toBe(820)
    expect(r.series[0].unit).toBe('revolution_per_minute')
    expect(r.series[0].rows[0].time).toBe('2026-12-23T00:00:00.000Z')
  } finally {
    vi.unstubAllEnvs()
  }
})
import { deviceCards, keyMetric } from '../src/domain/evaluationAnalysis'
it.each([1, 10, 12, 100])('机组卡片与热图在 %i 台下逐页对应，保留零事件机组', (n) => {
  const ids = Array.from({ length: n }, (_, i) => 'WTG-' + (i + 1))
  const items = [
    {
      target_id: ids[n - 1],
      effective_verdict: 'FAIL',
      sample_count: '220',
      window: { start: new Date(55).toISOString() },
      metrics: [
        { name: 'direction', value: 1, unit: '1' },
        { name: 'delay_s', value: 6.8, unit: 's', quality: 'good' },
      ],
    } as Summary,
  ]
  const cards = deviceCards(items, ids)
  expect(cards).toHaveLength(n)
  expect(cards[0].device).toEqual(ids[n - 1])
  expect(cards[0].highlight).toContain('6.8')
  expect(keyMetric(items[0])).toBe('响应延迟 6.8 s')
  let count = 0
  for (let i = 0; i < n; i += 12) {
    const page = cards.slice(i, i + 12)
    const bins = timeBuckets(
      items,
      { start: 0, end: 120 },
      page.map((c) => c.device),
    )
    expect(bins[5].cells).toHaveLength(page.length)
    count += bins[5].cells.reduce((s, c) => s + c.fail, 0)
  }
  expect(count).toBe(1)
})
import { conditionText } from '../src/domain/evaluationAnalysis'
it('按原比较符显示零阈值与条件组', () => {
  expect(
    conditionText({
      group: {
        mode: 'all',
        terms: [
          {
            predicate: {
              variable: 'delay_s',
              comparison: 'LE',
              threshold: { number: 0, unit: 's' },
            },
          },
        ],
      },
    }),
  ).toBe('全部满足（响应延迟 ≤ 0 s）')
})
import { fleetGroups } from '../src/domain/evaluationAnalysis'
import { evaluationOptions } from '../src/native-config/evaluationOptions'
it('全场保留无评价任务的光伏与储能，机型与设备分组分别读取', async () => {
  const seed = await openConfig(
    Uint8Array.from(readFileSync('release-baseline/default_db.sqlite3')),
  )
  const { inventory } = await evaluationOptions(seed, farm)
  const categories = fleetGroups(inventory, targets, [])
  expect(
    categories.map((t) => [t.assets[0].type, t.assets.length, t.registered.length, t.rate]),
  ).toEqual([
    ['turbine', 12, 12, '—'],
    ['pv', 4, 0, '—'],
    ['pcs', 2, 0, '—'],
  ])
  expect(categories[0].assets[0].group).toBe('demo_wind_devices')
})

import { evaluationStamp, recentRange } from '../src/domain/evaluationAnalysis'
it('快捷时段按日历月回退，闰日和月末不溢出', () => {
  const end = new Date(2024, 2, 31, 14, 30)
  expect(recentRange(1, end)[0]).toEqual(new Date(2024, 1, 29, 14, 30))
  expect(recentRange(6, end)[0]).toEqual(new Date(2023, 8, 30, 14, 30))
  expect(recentRange(12, new Date(2024, 1, 29))[0]).toEqual(new Date(2023, 1, 28))
  expect(recentRange(0, end)[0]).toEqual(new Date(2024, 2, 24, 14, 30))
})
it('同类设备按实际分组并列，跨类型同组只出现一次', () => {
  const inventory = ['A', 'B', 'B'].map((group, i) => ({
    name: String(i),
    id: String(i),
    type: i === 2 ? 'pv' : 'turbine',
    group,
  }))
  expect(fleetGroups(inventory, ['0', '1', '2'], []).map((g) => g.assets.map((d) => d.id))).toEqual(
    [['1', '2'], ['0']],
  )
})

it('跨年同月同日下钻仍展示完整年份', () => {
  const start = new Date(2025, 0, 2, 10)
  const end = new Date(2026, 0, 2, 10)
  expect(evaluationStamp(start.toISOString())).toBe('2025-01-02 10:00:00')
  expect(evaluationStamp(+end)).toBe('2026-01-02 10:00:00')
})
