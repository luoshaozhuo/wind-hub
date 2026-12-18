import { ref } from 'vue'
import type { Evidence } from '../api/controlHistory'
import type { Round } from '../api/trials'

export const draftGain = ref<{ farm: string; hash: string; value: number; owner: string }>()
export function expandScan(start: number, end: number, step: number) {
  if (
    ![start, end, step].every(Number.isFinite) ||
    start < 0 ||
    end < 0 ||
    start > 10000 ||
    end > 10000 ||
    !step
  )
    return []
  const n = (end - start) / step
  if (n < 0 || n > 99 || Math.abs(n - Math.round(n)) > 1e-8) return []
  const values = Array.from({ length: Math.round(n) + 1 }, (_, i) =>
    Number((start + i * step).toPrecision(12)),
  )
  return new Set(values).size === values.length ? values : []
}
const ms = (row: Evidence) => Number(BigInt(row.source_ns!) / 1000000n)
function usable(row: Evidence) {
  return (
    row.quality === 'GOOD' &&
    row.value !== null &&
    Number.isFinite(row.value) &&
    row.source_ns !== null &&
    /^\d+$/.test(row.source_ns)
  )
}
export function analyzeRound(round: Round, rows: Evidence[]) {
  const failed = (reason: string) => ({ ok: false as const, round, reason })
  if (round.status.phase !== 'COMPLETED') return failed(round.status.reason || '轮次未完成')
  const records = rows.filter(
    (r) =>
      r.round_no === round.status.round_index &&
      r.trial_id === round.status.trial_id &&
      r.config_hash === round.status.config_hash,
  )
  const members = round.device_ids.map((device) => {
    const events = records.filter((r) => r.device_id === device && usable(r))
    const read = (name: string) => events.find((e) => e.signal_id === name)
    return {
      device,
      base: read('baseline')?.value,
      step: read('step')?.value,
      weight: read('weight')?.value,
      kp: read('kp')?.value,
      target: read('allocated')?.value,
      issued: read('issued'),
      samples: events.filter((e) => e.signal_id === 'measured').sort((a, b) => ms(a) - ms(b)),
    }
  })
  if (
    !members.length ||
    members.some(
      (m) =>
        m.base == null ||
        m.target == null ||
        !m.issued ||
        m.step == null ||
        m.weight == null ||
        !m.samples.length,
    )
  )
    return failed('缺少成员基线、分配、发令或反馈')
  const first = members[0]
  if (
    members.some((m) => m.step !== first.step || m.kp !== first.kp) ||
    Math.abs(members.reduce((s, m) => s + m.weight!, 0) - 1) > 1e-6
  )
    return failed('成员权重或条件不一致')
  if (
    records.some(
      (r) =>
        !usable(r) ||
        r.clock_source !== first.issued!.clock_source ||
        !['GOOD', 'SIMULATED'].includes(r.sync_quality),
    )
  )
    return failed('时钟不可比或样本质量不足')
  const origin = ms(first.issued!)
  const baseline = members.reduce((s, m) => s + m.base!, 0)
  const target = baseline + first.step!
  const allocated = members.reduce((s, m) => s + m.target!, 0)
  const step = target - baseline
  if (!step) return failed('未发生有效阶跃')
  if (
    members.some(
      (m) =>
        ms(m.issued!) !== origin ||
        m.samples.length !== first.samples.length ||
        m.samples.some((r, i) => ms(r) !== ms(first.samples[i])),
    )
  )
    return failed('成员时标不齐，不补点')
  const points = first.samples.map((row, i) => ({
    at: ms(row),
    value: members.reduce((s, m) => s + m.samples[i].value!, 0),
  }))
  if (points[0].at < origin || points.some((p, i) => i && p.at <= points[i - 1].at))
    return failed('反馈时标异常')
  const scaled = points.map((p) => (p.value - baseline) / step)
  function crossing(limit: number) {
    const index = scaled.findIndex((v) => v >= limit)
    return index < 0 ? null : (points[index].at - origin) / 1000
  }
  const delay = crossing(0.1),
    high = crossing(0.9)
  const settle = scaled.findIndex(
    (_, i) =>
      points[points.length - 1].at - points[i].at >= 3000 &&
      scaled.slice(i).every((v) => Math.abs(v - 1) <= 0.02),
  )
  const peak = scaled.reduce((best, v, i) => (v > scaled[best] ? i : best), 0)
  return {
    ok: true as const,
    round,
    origin,
    points,
    target,
    allocated,
    residual: target - allocated,
    delay,
    rise: delay != null && high != null ? high - delay : null,
    settling: settle < 0 ? null : (points[settle].at - origin) / 1000,
    peak: points[peak],
    overshoot: Math.max(0, scaled[peak] - 1) * 100,
    band: Math.abs(step) * 0.02,
    kp: first.kp,
    contributions: members.map((m) => ({
      device: m.device,
      weight: m.weight,
      allocated: m.target,
      measured: m.samples[m.samples.length - 1].value,
      saturated: Math.abs(m.target! - m.base! - m.weight! * step) > 1e-6,
    })),
  }
}
