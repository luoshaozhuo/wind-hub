import { describe, expect, it } from 'vitest'
import { sampleCompose } from '../src/domain/composeDeployment'
import { plannedDataLinks, pointMethod, tracePoint } from '../src/domain/dataLineage'
import type {
  DeviceInst,
  DeviceModelDef,
  PointDef,
  PointTableDef,
  TaskDef,
} from '../src/domain/types'

const device: DeviceInst = {
  device_id: 'wtg-001',
  model: 'a',
  device_group: 'turbines',
  host: '192.0.2.4',
  extensions: {},
  enabled: true,
  online: false,
}
const point: PointDef = {
  point_id: 'p',
  variable_name: 'active_power',
  point_groups: ['fast'],
  address: { type: 'holding', address: 120 },
  data_type: 'int16',
  scale: 0.1,
  offset: -2,
  unit: 'kw',
  description: '',
}
const second = { ...point, point_id: 'q', point_groups: ['slow'] }
const model: DeviceModelDef = {
  id: 'a',
  device_type: 'turbine',
  manufacturer: '',
  protocol: 'modbus',
  point_table: 'local',
  properties: {},
  connection_defaults: {},
}
const table: PointTableDef = { id: 'parent', protocol: 'modbus', extends: '', remove_points: [] }
const task: TaskDef = {
  task_id: 'group',
  device: '',
  device_group: 'turbines',
  point_group: 'fast',
  interval: 1,
  sinks: ['redis'],
  enabled: true,
  runtime: 'RUNNING',
  created_at: '',
  updated_at: '',
}
const config = {
  deviceModels: [model],
  pointTables: [table, { ...table, id: 'local', extends: 'parent' }],
  points: { parent: [point, second] },
  units: { kw: { name: '千瓦', symbol: 'kW' } },
  tasks: [task, { ...task, task_id: 'other-device', device: 'wtg-002', sinks: ['wrong'] }],
  sinks: [],
}

describe('point lineage', () => {
  it('resolves the inherited source and shows only tasks and destination bindings matching the device and point group', () => {
    const trace = tracePoint(config, device, 'p')
    expect(trace).toMatchObject({
      route: 'holding 120',
      origin: 'inherited',
      unit: 'kW',
      method: { name: '线性换算', description: '业务值 = 解码值 × 0.1 + (-2)' },
      tasks: [{ id: 'group', destinations: [{ id: 'redis', status: '未登记' }] }],
    })
    expect(tracePoint(config, device, 'q')?.tasks).toEqual([])
    expect(tracePoint(config, { ...device, enabled: false }, 'p')?.tasks[0]?.status).toBe(
      '设备停用',
    )
    expect(tracePoint(config, { ...device, model: 'missing' }, 'p')).toBeUndefined()
  })

  it('keeps Boolean pass-through and unknown conversions distinct from numeric scaling', () => {
    expect(pointMethod({ ...point, data_type: 'bool' }).name).toBe('布尔值直通')
    expect(pointMethod({ ...point, data_type: 'str' }).name).toBe('未确认')
  })

  it('uses default applicable configured relationships without feeding control or config links into data lineage', () => {
    const links = plannedDataLinks(sampleCompose(), true)
    expect(links).toEqual(
      expect.arrayContaining([
        expect.objectContaining({ relation: '可靠 · 历史投递' }),
        expect.objectContaining({ relation: '数据 · 实时／可靠输入' }),
      ]),
    )
    expect(links.every(({ relation }) => !/^(控制|依赖)/.test(relation))).toBe(true)
    const compose = sampleCompose()
    const withoutOptional = plannedDataLinks(
      { ...compose, doc: { ...compose.doc, 'x-wind-hub-links': [] } },
      true,
    )
    expect(withoutOptional.some(({ relation }) => relation === '可靠 · 历史投递')).toBe(false)
  })
})
