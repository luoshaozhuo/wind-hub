import type { HostLoadSample } from '../domain/overview'

export const hostTrendWindowMs = 10 * 60_000
export const hostTrendSampleMs = 10_000

/** Demo hosts have a deterministic signal independent of client polling. */
export function demoHostTrend(at: number, load: (at: number) => HostLoadSample) {
  const start = Math.ceil((at - hostTrendWindowMs) / hostTrendSampleMs) * hostTrendSampleMs
  const samples: HostLoadSample[] = []
  for (let t = start; t < at; t += hostTrendSampleMs) samples.push(load(t))
  samples.push(load(at))
  return samples
}
