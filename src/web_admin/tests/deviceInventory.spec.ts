import { expect, it } from 'vitest'
import { buildBatchPreview } from '../src/domain/deviceBatch'
import type { DeviceModelDef } from '../src/domain/types'

const model: DeviceModelDef = {
  id: 'wind',
  device_type: 'wtg',
  manufacturer: '',
  protocol: 'modbus',
  point_table: 'wtg',
  properties: {},
  connection_defaults: {},
}
function rows(host_list: string, exclude = '2') {
  return buildBatchPreview(
    {
      model: 'wind',
      group: 'farm',
      from: 1,
      to: 3,
      exclude,
      id_pattern: 'T{num:02}',
      host_pattern: '',
      netid_pattern: '',
      host_list,
    },
    model,
    [],
  )
}
it('按有效机位绑定现场地址并保持编号', () => {
  expect(rows('10.1.2.7，10.1.2.9').map((r) => [r.id, r.host, r.error])).toEqual([
    ['T01', '10.1.2.7', ''],
    ['T03', '10.1.2.9', ''],
  ])
})
it.each([
  '10.0.0.1',
  '10.0.0.1 10.0.0.1',
  '127.0.0.1 10.0.0.2',
  '224.1.1.1 10.0.0.2',
  '10.0.0.1 10.0.0.2 10.0.0.3',
  '10.256.0.1 10.0.0.2',
])('拒绝错误清单 %s', (s) => {
  expect(rows(s).some((r) => r.error)).toBe(true)
})
it('拒绝过大的排除区间', () => {
  expect(rows('', '1-999999999')).toEqual([])
})
