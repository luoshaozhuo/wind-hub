import { expect, it } from 'vitest'
import { lanesFor, type Evidence } from '../src/api/controlHistory'
it('高精度时标先减基准，缺少源时标和数值时不补点，缺证保留空轨', () => {
  const row: Evidence = {
    stage: 'sample',
    farm_id: 'farm',
    device_id: 'device',
    instance_id: 'collector',
    seq: '1',
    resolution_ns: '1',
    source_ns: '1800000000000000001',
    received_ns: '1800000000000000999',
    quality: 'GOOD',
    clock_source: 'PTP',
    sync_quality: 'GOOD',
    cycle_id: 'cycle',
    request_id: '',
    command_id: '',
    trial_id: '',
    round_no: 0,
    config_hash: 'v',
    signal_id: 'P',
    unit: 'kW',
    value: 0,
    evidence_id: 'sample-1',
  }
  const lanes = lanesFor(
    [
      row,
      { ...row, source_ns: null },
      { ...row, value: null },
      { ...row, signal_id: 'Q', unit: 'kvar' },
    ],
    1800000000000,
  )
  expect(lanes).toHaveLength(6)
  expect(lanes[0].points.map((p) => [p.at, p.value])).toEqual([[0.000001, 0]])
  expect(lanes[0].missing).toBe(2)
  expect(lanes.slice(2).every((l) => l.points.length === 0)).toBe(true)
})
