import { expect, it } from 'vitest'
import {
  outputOptions,
  resolveUnits,
  validateRoutes,
  decodeRoutes,
} from '../src/native-config/gatewayMapping'
const source = {
  device: 'PCC01',
  protocol: 'iec104',
  model: 'meter',
  point: 'active_power',
  unit: 'watt',
  symbol: 'W',
  dtype: 'float32',
}
const target = {
  ...source,
  device: 'G1',
  protocol: 'modbus',
  point: 'emsSyzAct',
  unit: 'kilowatt',
  symbol: 'kW',
}
const catalog = { ports: [source, target], gateway: true, sources: [source], targets: [target] }
const row = {
  source_device_id: source.device,
  source_point_id: source.point,
  variable_id: target.point,
}
it('保留异名源点与输出变量并按两端单位换算', () => {
  const pair = resolveUnits(row, catalog)
  expect(pair).toEqual({ label: 'W → kW', conversion: 'w_to_kw' })
  const item = { ...row, conversion: 'w_to_kw' }
  validateRoutes(decodeRoutes(JSON.stringify([item])), catalog)
  expect(() => validateRoutes([item, item], catalog)).toThrow(/重复/)

  expect(() => validateRoutes([{ ...item, source_device_id: 'other' }], catalog)).toThrow(/源点/)
})
it('先选源点，只提供可换算且未占用的输出单位和变量', () => {
  const options = {
    ...catalog,
    targets: [
      target,
      { ...target, point: 'active_raw', unit: 'watt', symbol: 'W' },
      { ...target, point: 'reactive', unit: 'kilovar', symbol: 'kvar' },
      { ...target, point: 'state', dtype: 'bool', unit: 'none' },
    ],
  }
  expect(outputOptions({ ...row, source_point_id: '' }, options, new Set()).size).toBe(0)
  expect([...outputOptions(row, options, new Set()).keys()]).toEqual(['kilowatt', 'watt'])
  expect([...outputOptions(row, options, new Set(['active_raw'])).keys()]).toEqual(['kilowatt'])
  expect(outputOptions(row, options, new Set()).get('kilowatt')?.points).toEqual([target])
})
it.each([
  ['var', 'kilovar', 'var_to_kvar'],
  ['radian_per_second', 'revolution_per_minute', 'rad_s_to_rpm'],
  ['volt', 'volt', ''],
])('映射 %s 到 %s', (a, b, c) => {
  expect(
    resolveUnits(row, {
      ...catalog,
      sources: [{ ...source, unit: a }],
      targets: [{ ...target, unit: b }],
    }).conversion,
  ).toBe(c)
})
