import { API_BASE } from './client'
import { stages, type Evidence } from './controlHistory'
export const topics = ['energy_manager.device_control', 'energy_manager.control_execution'] as const
export type Observation = {
  farm_id: string
  device_id: string
  service_id: string
  runtime_instance_id: string
  topic: (typeof topics)[number]
  sequence: string
  config_hash: string
  records: Evidence[]
  reason?: string
}
export type Kind = 'snapshot' | 'data' | 'gap' | 'closed'
export function sequenceGuard(farm: string, device: string) {
  const heads = new Map<string, { instance: string; seq: bigint; hash: string }>()
  return (kind: Kind, frame: Observation) => {
    if (!frame || frame.farm_id !== farm || frame.device_id !== device)
      throw Error('观测对象不一致。')
    if (kind === 'closed' || kind === 'gap') throw Error(frame.reason || '观测中断。')
    if (
      !topics.includes(frame.topic) ||
      !frame.service_id ||
      !frame.runtime_instance_id ||
      !frame.config_hash ||
      typeof frame.sequence !== 'string' ||
      !/^\d{1,20}$/.test(frame.sequence) ||
      BigInt(frame.sequence) > 18446744073709551615n ||
      !Array.isArray(frame.records) ||
      frame.records.some(
        (r) =>
          !r ||
          r.farm_id !== farm ||
          r.device_id !== device ||
          !r.evidence_id ||
          r.config_hash !== frame.config_hash ||
          !Object.prototype.hasOwnProperty.call(stages, r.stage),
      )
    )
      throw Error('观测来源或证据无效。')
    const key = JSON.stringify([frame.service_id, frame.topic])
    const prev = heads.get(key)
    const seq = BigInt(frame.sequence)
    if (
      kind === 'data' &&
      (!prev ||
        prev.instance !== frame.runtime_instance_id ||
        prev.hash !== frame.config_hash ||
        seq !== prev.seq + 1n)
    )
      throw Error('观测实例、配置或序号不连续。')
    if (kind === 'snapshot' && prev) throw Error('观测快照已重置。')
    heads.set(key, { instance: frame.runtime_instance_id, hash: frame.config_hash, seq })
  }
}
// 使用同一 fetch 入口支持真实流与内嵌预览。只接受新快照，断线后不拼接旧帧。
export async function observe(
  farm_id: string,
  device: string,
  signal: AbortSignal,
  receive: (frame: Observation) => void,
) {
  const query = new URLSearchParams({ farm_id, device_ids: device })
  for (const topic of topics) query.append('topics', topic)
  const response = await fetch(API_BASE + '/api/v1/observations?' + query, {
    credentials: 'include',
    redirect: 'error',
    cache: 'no-store',
    headers: { Accept: 'text/event-stream' },
    signal,
  })
  if (
    !response.ok ||
    !response.body ||
    !response.headers.get('content-type')?.startsWith('text/event-stream')
  )
    throw Error('无法订阅控制时序，请核对权限。')
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader()
  const stop = () => void reader.cancel().catch(() => {})
  signal.addEventListener('abort', stop, { once: true })
  const accept = sequenceGuard(farm_id, device)
  let buffer = ''
  try {
    while (!signal.aborted) {
      const { value, done } = await reader.read()
      if (signal.aborted) return
      if (done) throw Error('观测连接已关闭。')
      buffer += value
      if (buffer.length > 2097152) throw Error('观测缓冲区已满。')
      let boundary
      while ((boundary = /\r?\n\r?\n/.exec(buffer))) {
        const lines = buffer.slice(0, boundary.index).split(/\r?\n/)
        buffer = buffer.slice(boundary.index + boundary[0].length)
        const kind = lines
          .find((l) => l.startsWith('event:'))
          ?.slice(6)
          .trim()
        const data = lines
          .filter((l) => l.startsWith('data:'))
          .map((l) => l.slice(5).trimStart())
          .join('\n')
        if (!kind && !data) continue
        if (kind !== 'snapshot' && kind !== 'data' && kind !== 'gap' && kind !== 'closed')
          throw Error('未知观测事件。')
        const frame: Observation = JSON.parse(data)
        accept(kind, frame)
        receive(frame)
      }
    }
  } finally {
    signal.removeEventListener('abort', stop)
    stop()
  }
}
