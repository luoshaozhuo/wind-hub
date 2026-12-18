import { it, expect, vi } from 'vitest'
import { topics, sequenceGuard, observe, type Observation } from '../src/api/observations'
const base: Observation = {
  farm_id: 'f',
  device_id: 'd',
  topic: topics[0],
  sequence: '9007199254740992',
  runtime_instance_id: 'one',
  config_hash: 'a',
  service_id: 'em',
  records: [],
}
it('各主题独立校验 64 位序号、运行实例、配置和观察范围', () => {
  const accept = sequenceGuard('f', 'd')
  expect(() => accept('data', base)).toThrow()
  accept('snapshot', base)
  accept('snapshot', { ...base, topic: topics[1], sequence: '0' })
  accept('data', { ...base, sequence: '9007199254740993' })
  accept('data', { ...base, topic: topics[1], sequence: '1' })
  for (const override of [
    { sequence: '9007199254740995' },
    { runtime_instance_id: 'two' },
    { device_id: 'b' },
    { farm_id: 'other' },
    { config_hash: 'b' },
  ])
    expect(() => accept('data', { ...base, sequence: '9007199254740994', ...override })).toThrow()
})
it('按 SSE 边界解析分块，缺口后不再追加', async () => {
  const msg = (kind: string, data: unknown) =>
    'event: ' + kind + '\r\ndata: ' + JSON.stringify(data) + '\r\n\r\n'
  const bytes = new TextEncoder().encode(
    ': ping\n\n' +
      msg('snapshot', base) +
      msg('gap', { ...base, reason: '队列溢出' }) +
      msg('data', base),
  )
  const response = new Response(
    new ReadableStream({
      start(c) {
        for (let i = 0; i < bytes.length; i += 7) c.enqueue(bytes.slice(i, i + 7))
        c.close()
      },
    }),
    { headers: { 'Content-Type': 'text/event-stream' } },
  )
  vi.stubGlobal('fetch', async () => response)
  const receive = vi.fn()
  try {
    await expect(observe('f', 'd', new AbortController().signal, receive)).rejects.toThrow(
      '队列溢出',
    )
    expect(receive).toHaveBeenCalledTimes(1)
  } finally {
    vi.unstubAllGlobals()
  }
})
