import type { Evidence, Stage } from '../api/controlHistory'
import type { Round, TrialPlan } from '../api/trials'
const ns = (ms: number) => String(BigInt(ms) * 1000000n)
// 独立阶跃演示用一阶响应；同一批冻结样本供时序与响应复盘读取。
export function trialEvidence(
  farm_id: string,
  plan: TrialPlan,
  round: Round,
  baseline: Record<string, number>,
  device_id: string,
) {
  const rows: Evidence[] = []
  const start = Date.parse(round.started_at)
  const spec = plan.cases[round.case_no - 1]
  const base = baseline[device_id]
  const idx = round.device_ids.indexOf(device_id)
  if (idx < 0 || !Number.isFinite(base)) return rows
  const id = round.status.trial_id
  const cycle_id = round.cycle_ids[0]
  const weight = 1 / round.device_ids.length
  const target = Math.max(0, Math.min(3000, base + spec.step * weight))
  const kp = spec.settings.find((v) => v.parameter_id === 'kp')?.value ?? 1
  const tau = (1.5 + 0.15 * idx + 0.05 * round.repeat_no) / kp
  function append(t: number, stage: Stage, signal_id: string, value: number, unit = 'kW') {
    const seq = String(rows.length + 1)
    rows.push({
      farm_id,
      device_id,
      stage,
      instance_id: 'demo-' + stage,
      source_ns: ns(t),
      received_ns: ns(t + 1),
      seq,
      clock_source: 'MOCK',
      sync_quality: 'SIMULATED',
      resolution_ns: '1000000',
      config_hash: plan.config_hash,
      cycle_id,
      request_id: cycle_id + '-' + device_id,
      command_id: cycle_id + '-' + device_id + '-cmd',
      trial_id: id,
      round_no: round.status.round_index,
      signal_id,
      unit,
      quality: 'GOOD',
      value,
      evidence_id: cycle_id + '-' + device_id + '-' + seq,
    })
  }
  append(start, 'sample', 'baseline', base)
  append(start + 1, 'compute', 'weight', weight, '1')
  append(start + 1, 'compute', 'step', spec.step)
  append(start + 1, 'compute', 'kp', kp, '1')
  append(start + 2, 'output', 'allocated', target)
  append(start + 5, 'dispatch', 'issued', target)
  for (let ms = 0; ms < plan.hold_ms; ms += 500) {
    append(
      start + 5 + ms,
      'feedback',
      'measured',
      base + (target - base) * (1 - Math.exp(-ms / 1000 / tau)),
    )
  }
  return rows
}
