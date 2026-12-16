import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { resolve } from 'node:path'
import { writeFileSync } from 'node:fs'
import {
  editConfig,
  getTable,
  getOptions,
  newConfig,
  openConfig,
  validateForExport,
  type Edit,
  type Version,
} from '../src/native-config/database'
import defaults from '../src/native-config/defaults.json'

import { serveReleaseFixture } from './releaseFixture'
import { releasePreset } from '../src/native-config/releaseOriginal'

beforeEach(() => {
  serveReleaseFixture()
})
afterEach(() => vi.unstubAllGlobals())

vi.mock('sql.js/dist/sql-wasm.wasm?url', () => ({
  default: resolve(process.cwd(), 'node_modules/sql.js/dist/sql-wasm.wasm'),
}))

describe('authorable native SQLite', () => {
  it.each(['1.0.0', '2.1.0'] as const)(
    'starts blank, creates a custom %s device and delivery path, exports and reopens',
    async (version: Version) => {
      let file = await newConfig(version)
      expect(file.farms).toHaveLength(0)
      expect((await getTable(file, 'pt_business_point', '', '', 1)).total).toBe(
        version === '2.1.0' ? releasePreset.seed_rows.pt_business_point : 0,
      )
      expect((await getTable(file, 'meta_unit', '', '', 1)).total).toBeGreaterThan(10)
      const write = async (
        table: Edit['table'],
        input: Edit['input'],
        extra: Partial<Edit> = {},
      ) => {
        file = await editConfig(file, { table, input, ...extra })
      }
      await write('dev_farm', { id: 'qa_farm', name: 'QA Farm', enabled: '1' })
      await write(
        'meta_quantity',
        { name: 'qa_signal', base_unit: 'qa_unit' },
        { baseUnit: { symbol: 'qu', scale_to_base: '1', offset_to_base: '0' } },
      )
      await write('pt_business_point', { name: 'qa_point', unit: 'qa_unit', dtype: 'float32' })
      await write('pt_set', { id: 'qa_set', name: 'QA Point Set' })
      await write('pt_table', { name: 'qa_table', protocol: 'modbus' })
      await write(
        'pt_point',
        {
          name: 'qa_raw',
          set_id: 'qa_set',
          protocol: 'modbus',
          raw_dtype: 'float32',
          business_point_name: 'qa_point',
          raw_unit: 'qa_unit',
          scale: '1',
          offset: '0',
        },
        { child: { register_type: 'input', address: '0', count: '2', slave_id: '1' } },
      )
      await write('pt_member', {
        table_name: 'qa_table',
        point_name: 'qa_raw',
        point_set_id: 'qa_set',
      })
      await write('pt_group', { group: 'qa_points' })
      await write('pt_point_group', {
        point_name: 'qa_raw',
        point_set_id: 'qa_set',
        group: 'qa_points',
      })
      await write('dev_model', {
        id: 'qa_model',
        name: 'QA Model',
        device_type: 'turbine',
        point_table_name: 'qa_table',
      })
      await write('dev_group', { group: 'qa_devices', farm_id: 'qa_farm' })
      const device = {
        id: 'qa_device',
        name: 'QA Device',
        model_id: 'qa_model',
        farm_id: 'qa_farm',
        group: 'qa_devices',
        protocol: 'modbus',
        ip: '192.0.2.10',
        port: '502',
        enabled: '1',
      }
      await expect(editConfig(file, { table: 'inst_device', input: device })).rejects.toThrow(
        '扩展配置',
      )
      expect((await getTable(file, 'inst_device', 'qa_farm', '', 1)).total).toBe(0)
      await write('inst_device', device, { child: { slave_id: '1' } })
      await write('inst_broker', {
        id: 'qa_broker',
        name: 'QA Broker',
        type: 'nats',
        hostname: 'nats',
        port: '4222',
      })
      await write(
        'inst_sink',
        { id: 'qa_target', target_type: 'redis', hostname: 'redis', port: '6379', enabled: '1' },
        { child: {} },
      )
      const common = {
        configuration_id: 'configuration',
        farm_id: 'qa_farm',
        bind_host: '0.0.0.0',
        broker_id: 'qa_broker',
        enabled: '1',
      }
      await write('serv_collector', {
        ...defaults.serv_collector,
        ...common,
        id: 'qa_collector',
        name: 'QA Collector',
        hostname: 'collector',
        port: '50054',
        delivery_mode: 'realtime',
        metrics_windows_s: '[60,300,3600]',
      })
      await write('task_collector', {
        id: 'qa_collect',
        collector_id: 'qa_collector',
        device_group: 'qa_devices',
        point_group: 'qa_points',
        interval_ms: '1000',
        enabled: '1',
      })
      await write('serv_sink', {
        ...defaults.serv_sink,
        ...common,
        id: 'qa_sink',
        name: 'QA Sink',
        hostname: 'sink',
        port: '50053',
      })
      await write('task_delivery', {
        id: 'qa_delivery',
        sink_service_id: 'qa_sink',
        collector_id: 'qa_collector',
        device_group: 'qa_devices',
        point_group: 'qa_points',
        sink_id: 'qa_target',
        data_level: 'business',
        delivery_mode: 'realtime',
        policy: 'periodic',
        period_ms: '1000',
        enabled: '1',
      })
      await write('serv_gateway', {
        ...defaults.serv_gateway,
        ...common,
        id: 'qa_gateway',
        name: 'QA Gateway',
        hostname: 'gateway',
        port: '50055',
      })
      await write('task_gateway', {
        id: 'qa_gateway_task',
        gateway_id: 'qa_gateway',
        device_id: 'qa_device',
        listen_host: '192.0.2.20',
        listen_port: '1502',
        control: '{"enabled":false,"target":{"kind":"none"},"mappings":[]}',
      })
      await write('serv_commander', {
        ...defaults.serv_commander,
        ...common,
        id: 'qa_commander',
        name: 'QA Commander',
        hostname: 'commander',
        port: '50052',
        sqlite_path: '/tmp/qa-commander.sqlite3',
        audit_nats_servers: '["nats://nats:4222"]',
      })
      await write('task_commander', {
        id: 'qa_command',
        commander_id: 'qa_commander',
        device_id: 'qa_device',
        gateway_task_id: 'qa_gateway_task',
      })
      await write('serv_data_generator', {
        ...defaults.serv_data_generator,
        ...common,
        id: 'qa_generator',
        name: 'QA Generator',
        hostname: 'generator',
        port: '50061',
        recording_directory: '/tmp/qa-recording',
      })
      await write('task_data_generator', {
        id: 'qa_generation',
        generator_id: 'qa_generator',
        scenario: '{}',
        model_parameters: '{}',
        enabled: '0',
      })
      for (const [table, id] of [
        ['task_delivery', 'qa_delivery'],
        ['task_gateway', 'qa_gateway_task'],
        ['task_commander', 'qa_command'],
        ['task_data_generator', 'qa_generation'],
      ] as const) {
        expect((await getTable(file, table, 'qa_farm', '', 1)).data[0]?.id).toBe(id)
        expect((await getTable(file, table, 'not-qa', '', 1)).total).toBe(0)
      }
      const result = await getTable(file, 'task_collector', 'qa_farm', 'qa_collect', 1)
      expect(result.data[0]?.id).toBe('qa_collect')
      const options = await getOptions(file, [['meta_unit', 'unit']], 'qa_farm')
      expect(options['meta_unit.unit']).toContain('qa_unit')
      await validateForExport(file)
      const reopened = await openConfig(file.bytes)
      expect(reopened.hash).toBe(file.hash)
      expect(reopened.bytes).toEqual(file.bytes)
      expect((await getTable(reopened, 'inst_device', 'other', '', 1)).total).toBe(0)
      if (process.env.WINDHUB_QA_EXPORT_PREFIX)
        writeFileSync(
          process.env.WINDHUB_QA_EXPORT_PREFIX + '-' + version + '.sqlite3',
          reopened.bytes,
        )
    },
  )
})

it('lists only enabled farms in database order without deleting disabled records', async () => {
  let file = await newConfig('2.1.0')
  for (const [id, enabled] of [
    ['b_active', '1'],
    ['a_disabled', '0'],
    ['a_active', '1'],
  ] as const) {
    file = await editConfig(file, { table: 'dev_farm', input: { id, name: id, enabled } })
  }
  const reopened = await openConfig(file.bytes)
  expect(reopened.farms.map((farm) => farm.id)).toEqual(['a_active', 'b_active'])
  expect((await getTable(reopened, 'dev_farm', '', '', 1)).total).toBe(3)
  expect(reopened.hash).toBe(file.hash)
})
