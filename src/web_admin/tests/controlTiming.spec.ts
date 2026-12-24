import { describe, it, expect, vi } from 'vitest'
import {
  decodeTiming,
  readTiming,
  nodes,
  metrics,
  followCommand,
  type Timing,
} from '../src/api/controlTiming'
import { resource } from '../src/api/resource'
vi.mock('../src/api/resource', () => ({ resource: vi.fn() }))
const scope = { farm: 'f', device: 'd', start: 1800000000000, end: 1800000000100 }
const abort = new AbortController().signal
const row = {
  farm_id: 'f',
  device_id: 'd',
  command_id: 'cmd',
  request_id: 'req',
  source_ns: '1800000000000000001',
  unit: 'json',
  stage: 'commander_timing',
  evidence_id: 'one',
  signal_id: 'send',
  value: '{"T22":"1800000000000000001","duration_ns":2400000}',
} as Timing
const page = { snapshot: 'a', items: [row], gaps: [] }
describe('命令追溯', () => {
  it('保留纳秒和单调耗时，缺失值不补零', () => {
    const e = decodeTiming(row, scope, { command_id: 'cmd' })
    expect(nodes([e])[0].at).toBe(row.source_ns)
    expect(metrics([e, { ...e, info: { duration_ns: -1 } }])[0]).toMatchObject({
      count: 1,
      p95: '2.400',
    })
  })
  it('拒绝越界、身份错配及未知来源', () => {
    for (const change of [
      { device_id: 'other' },
      { farm_id: 'x' },
      { command_id: 'other' },
      { source_ns: '1800000000100000000' },
      { stage: 'toString' },
      { value: '[]' },
    ])
      expect(() =>
        decodeTiming({ ...row, ...change } as Timing, scope, { command_id: 'cmd' }),
      ).toThrow()
  })
  it('分页换代中止', async () => {
    vi.mocked(resource)
      .mockResolvedValueOnce({ ...page, next_cursor: 'b' })
      .mockResolvedValueOnce({ ...page, snapshot: 'c' })
    await expect(readTiming(scope, {}, abort)).rejects.toThrow('快照')
  })
  it('缺少子命令绑定不按相邻时间关联', async () => {
    vi.mocked(resource).mockResolvedValueOnce(page)
    const r = await followCommand(scope, 'cmd', abort)
    expect(r.missing).toContain('T03')
    expect(r.missing).not.toContain('T22')
    expect(r.gaps).toContain('缺少唯一子命令回执关联')
  })
})

it('同号目标与分配周期按快照筛选，并网点按真实来源查询', async () => {
  const at = row.source_ns
  const common = { channel: 'p', target_id: 'order', T13: at, control_cycle_id: 'p-38' }
  const entry = (id: string, device: string, cy: string, info: object) => ({
    ...row,
    stage: 'em_timing',
    signal_id: id,
    evidence_id: id + device,
    cycle_id: cy,
    device_id: device,
    value: JSON.stringify(info),
  })
  const input = (d: string, origin: string) =>
    entry('inputs', d, 'p-19', {
      ...common,
      origin,
      batch_id: origin + '-batch',
      part: 0,
      count: 1,
      samples: [['p', 'id', 'time']],
    })
  const wrong = {
    ...input('d', 'other'),
    evidence_id: 'bad',
    value: JSON.stringify({ ...common, T13: '1', origin: 'other', batch_id: 'wrong' }),
  }
  const pages = [
    [entry('binding', 'd', 'p-19', common)],
    [entry('submit', 'd', 'p-19', common)],
    [entry('allocation', 'd', 'p-19', common)],
    [entry('target', 'f', 'p-38', common)],
    [wrong, input('d', 'd')],
    [],
    [input('f', 'grid')],
    [],
  ]
  for (const items of pages) vi.mocked(resource).mockResolvedValueOnce({ ...page, items })
  const result = await followCommand(scope, 'cmd', abort)
  expect(result.rows.map((r) => r.evidence_id)).not.toContain('bad')
  expect(result.gaps.some((g) => g.includes('grid-batch'))).toBe(true)
  expect(vi.mocked(resource).mock.calls.at(-1)?.[0]).toContain('device_ids=grid')
})
