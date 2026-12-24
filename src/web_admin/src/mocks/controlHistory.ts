import { trialHistory } from './trials'
import { trialEvidence } from './trialEvidence'
import { http, HttpResponse } from 'msw'
import { accountRoles } from '../domain/admin'
import type { Evidence } from '../api/controlHistory'
import type { EnergyState } from '../domain/workbench'
import { sampleEnergyFrame } from '../domain/energyTelemetry'
import { authorize, failure } from './authorization'
import { paginate } from './pagination'
const ns = (ms: number) => String(BigInt(ms) * 1000000n)
export function historyHandler(
  energy: (farm: string) => Promise<EnergyState | undefined>,
  version: () => string,
) {
  return http.get('*/api/v1/control/history', async ({ request }) => {
    const denied = authorize(request, accountRoles)
    if (denied) return denied
    const q = new URL(request.url).searchParams
    const farm = q.get('farm_id') ?? '',
      device = q.get('device_ids') ?? ''
    const start = Date.parse(q.get('from') ?? ''),
      end = Date.parse(q.get('to') ?? '')
    if (!farm || !device || !(start < end) || end - start > 600000)
      return failure('请选择设备和十分钟内的时段。')
    if (q.get('timing_only') === 'true')
      return HttpResponse.json({
        snapshot: 'mock',
        items: [],
        next_cursor: null,
        total: 0,
        gaps: [{ reason: '无实栈时序证据' }],
        complete: false,
      })
    const trial = q.get('trial_id')
    if (trial) {
      const entry = trialHistory.get(farm)?.find((e) => e.status.trial_id === trial)
      if (!entry || !entry.plan.device_ids.includes(device)) return failure('未找到试验对象。', 404)
      const rows = entry.rounds.flatMap((r, i) => {
        if (!r.ended_at || Date.parse(r.ended_at) <= start || Date.parse(r.started_at) >= end)
          return []
        return trialEvidence(farm, entry.plan, r, entry.baselines[i], device).filter((row) => {
          const time = Number(BigInt(row.source_ns!) / 1000000n)
          return time >= start && time < Math.min(end, Date.parse(r.ended_at!))
        })
      })
      const result = await paginate(request, rows)
      if (!result.ok) return result
      return HttpResponse.json({ ...(await result.json()), gaps: [], complete: rows.length > 0 })
    }
    const state = await energy(farm)
    const unit = state?.devices.find((d) => d.id === device)
    if (!unit || !state) return failure('未找到该设备。', 404)
    const rows: Evidence[] = []
    const gaps: { from_ns: string; to_ns: string; reason: string }[] = []
    for (let t = Math.ceil(start / 1000) * 1000; t < end; t += 1000) {
      const frame = sampleEnergyFrame(state.telemetry, t)
      const actual = frame.units[device]?.[0]
      if (actual == null || !unit.communicating || unit.quality !== 'GOOD') {
        gaps.push({ from_ns: ns(t), to_ns: ns(Math.min(t + 1000, end)), reason: '原始读数不可用' })
        continue
      }
      const cycle_id = 'demo-' + t
      const row: Evidence = {
        farm_id: farm,
        device_id: device,
        stage: 'sample',
        instance_id: 'demo-collector',
        source_ns: ns(t),
        received_ns: ns(t + 1),
        seq: String(t / 1000),
        clock_source: 'MOCK',
        sync_quality: 'SIMULATED',
        resolution_ns: '1000000',
        config_hash: version(),
        cycle_id,
        request_id: '',
        command_id: '',
        trial_id: '',
        round_no: 0,
        signal_id: '有功',
        unit: 'kW',
        value: actual,
        quality: unit.quality,
        evidence_id: device + '-sample-' + t,
      }
      rows.push(row)
      const wind = frame.units[device]?.[2]
      if (wind != null)
        rows.push({
          ...row,
          signal_id: '风速',
          unit: 'm/s',
          value: wind,
          evidence_id: device + '-wind-' + t,
        })
      // 仅当存在真实的模拟目标时提供偏差，不从采集点推断发令时刻。
      const setpoint = frame.units[device]?.[5]
      if (setpoint != null && t + 2 < end)
        rows.push({
          ...row,
          stage: 'compute',
          instance_id: 'demo-em',
          source_ns: ns(t + 2),
          received_ns: ns(t + 3),
          signal_id: '目标减实测',
          value: setpoint - actual,
          evidence_id: device + '-compute-' + t,
        })
    }
    const response = await paginate(request, rows)
    if (!response.ok) return response
    const page = await response.json()
    gaps.push({
      from_ns: ns(start),
      to_ns: ns(end),
      reason: '本组演示观测未归档指令提交、实际发送及独立反馈证据',
    })
    return HttpResponse.json({ ...page, gaps, complete: false })
  })
}
