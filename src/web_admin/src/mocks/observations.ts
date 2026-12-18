import { http, HttpResponse } from 'msw'
import { topics, type Kind, type Observation } from '../api/observations'
import { accountRoles } from '../domain/admin'
import type { EnergyState } from '../domain/workbench'
import { sampleEnergyFrame } from '../domain/energyTelemetry'
import { authorize, failure, sessionHeaders } from './authorization'
export function observationHandler(
  energy: (farm: string) => Promise<EnergyState | undefined>,
  version: () => string,
) {
  return http.get('*/api/v1/observations', async ({ request }) => {
    const denied = authorize(request, accountRoles)
    if (denied) return denied
    const q = new URL(request.url).searchParams
    const farm_id = q.get('farm_id') ?? '',
      device_id = q.get('device_ids') ?? ''
    if (
      !farm_id ||
      !device_id ||
      q.getAll('device_ids').length !== 1 ||
      q.getAll('topics').join() !== topics.join()
    )
      return failure('观测范围无效。')
    const initial = await energy(farm_id)
    if (!initial?.devices.some((d) => d.id === device_id)) return failure('设备不可用。', 404)
    const auth = sessionHeaders()['X-CSRF-Token']
    const encoder = new TextEncoder()
    let timer: number | undefined
    let stopped = false
    function stop() {
      stopped = true
      window.clearTimeout(timer)
    }
    const body = new ReadableStream<Uint8Array>({
      cancel: stop,
      start(controller) {
        const end = () => {
          if (stopped) return
          stop()
          controller.close()
        }
        request.signal.addEventListener('abort', end, { once: true })
        let seq = 0n
        function send(kind: Kind, frame: Partial<Observation>) {
          controller.enqueue(
            encoder.encode(
              'event: ' +
                kind +
                '\ndata: ' +
                JSON.stringify({ farm_id, device_id, ...frame }) +
                '\n\n',
            ),
          )
        }
        async function tick() {
          try {
            const state = seq === 0n ? initial : await energy(farm_id)
            if (stopped) return
            if (authorize(request, accountRoles) || sessionHeaders()['X-CSRF-Token'] !== auth) {
              send('closed', { reason: '会话或权限变化。' })
              return end()
            }
            const unit = state?.devices.find((d) => d.id === device_id)
            if (!unit?.communicating || unit.quality !== 'GOOD' || !state) {
              send('gap', { reason: '设备观测不可用。' })
              return end()
            }
            const time = Date.now(),
              point = sampleEnergyFrame(state.telemetry, time).units[device_id]
            const stamp = String(BigInt(time) * 1000000n)
            const config_hash = version()
            for (const topic of topics) {
              const rows: Observation['records'] = []
              if (topic === topics[0] && point?.[0] != null) {
                rows.push({
                  farm_id,
                  device_id,
                  stage: 'sample',
                  instance_id: 'demo-em',
                  source_ns: stamp,
                  received_ns: stamp,
                  seq: String(seq),
                  clock_source: 'MOCK',
                  sync_quality: 'SIMULATED',
                  resolution_ns: '1000000',
                  config_hash,
                  cycle_id: 'demo-' + time,
                  request_id: '',
                  command_id: '',
                  trial_id: '',
                  round_no: 0,
                  signal_id: '有功',
                  unit: 'kW',
                  value: point[0],
                  quality: unit.quality,
                  evidence_id: device_id + '-sample-' + time,
                })
                if (point[5] != null)
                  rows.push({
                    ...rows[0]!,
                    stage: 'compute',
                    signal_id: '目标减实测',
                    value: point[5] - point[0],
                    evidence_id: device_id + '-compute-' + time,
                  })
              }
              send(seq === 0n ? 'snapshot' : 'data', {
                service_id: 'demo-em',
                runtime_instance_id: 'demo-em-live',
                topic,
                sequence: String(seq),
                config_hash,
                records: rows,
              })
            }
            seq++
            timer = window.setTimeout(tick, 1000)
          } catch {
            if (!stopped) {
              send('closed', { reason: '演示观测中断。' })
              end()
            }
          }
        }
        void tick()
      },
    })
    return new HttpResponse(body, {
      headers: { 'Content-Type': 'text/event-stream', 'Cache-Control': 'no-store' },
    })
  })
}
