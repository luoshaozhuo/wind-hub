import { Buffer } from 'node:buffer'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { resolve } from 'node:path'
import { writeFileSync } from 'node:fs'
import initSqlJs from 'sql.js'
import {
  editConfig,
  getTable,
  getOptions,
  getDeviceModelChoices,
  getDeliveryCollectorPairs,
  getDeliveryOutputs,
  openConfig,
  related,
  validateForExport,
  type Edit,
  type Version,
} from '../src/native-config/database'
import defaults from '../src/native-config/defaults.json'

import { newConfig, releasePreset } from './releaseFixture'

afterEach(() => vi.unstubAllGlobals())

vi.mock('sql.js/dist/sql-wasm.wasm?url', () => ({
  default: resolve(process.cwd(), 'node_modules/sql.js/dist/sql-wasm.wasm'),
}))

describe('authorable native SQLite', () => {
  it.each(['1.0.0', '2.1.0', '2.3.0'] as const)(
    'starts blank, creates a custom %s device and delivery path, exports and reopens',
    async (version: Version) => {
      let file = await newConfig(version)
      expect(file.farms).toHaveLength(0)
      expect((await getTable(file, 'pt_business_point', '', '', 1)).total).toBe(
        version !== '1.0.0' ? releasePreset.seed_rows.pt_business_point : 0,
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
      const baselineUnit = String((await getTable(file, 'meta_unit', '', '', 1)).data[0]!.unit)
      await expect(
        editConfig(file, {
          table: 'meta_quantity',
          input: { name: 'qa_signal', base_unit: baselineUnit },
        }),
      ).rejects.toThrow('不可独立编辑')
      await expect(
        editConfig(file, { table: 'meta_unit', input: { unit: 'qa_unit' } }),
      ).rejects.toThrow('不可独立编辑')
      await write('pt_business_point', { name: 'qa_point', unit: baselineUnit, dtype: 'float32' })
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
          raw_unit: baselineUnit,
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
      const priorPoint = { name: 'qa_raw', set_id: 'qa_set', protocol: 'modbus' }
      const changedPoint = {
        name: 'qa_raw_renamed',
        set_id: 'qa_set_moved',
        protocol: 'modbus',
        scale: '2',
      }
      const changedAddress = { register_type: 'input', address: '19', count: '2', slave_id: '1' }
      await write('pt_set', { id: 'qa_set_moved', name: 'Updated set' })
      await write('pt_point', changedPoint, { current: priorPoint, child: changedAddress })
      expect((await getTable(file, 'pt_point', '', 'qa_raw_renamed', 1)).data[0]).toMatchObject({
        name: 'qa_raw_renamed',
        set_id: 'qa_set_moved',
        scale: 2,
        business_point_name: 'qa_point',
      })
      expect((await getTable(file, 'pt_member', '', '', 1)).data).toContainEqual(
        expect.objectContaining({
          table_name: 'qa_table',
          point_name: 'qa_raw_renamed',
          point_set_id: 'qa_set_moved',
        }),
      )
      expect((await getTable(file, 'pt_point_group', '', '', 1)).data).toContainEqual(
        expect.objectContaining({
          group: 'qa_points',
          point_name: 'qa_raw_renamed',
          point_set_id: 'qa_set_moved',
        }),
      )
      const updatedExtension = await related(file, 'pt_point', changedPoint, true)
      expect(updatedExtension?.previous?.address).toBe(19)
      expect(
        await editConfig(file, {
          table: 'pt_point',
          current: changedPoint,
          input: changedPoint,
          child: changedAddress,
        }),
      ).toBe(file)
      await expect(
        editConfig(file, {
          table: 'pt_point',
          current: changedPoint,
          input: { ...changedPoint, set_id: 'not_present' },
          child: changedAddress,
        }),
      ).rejects.toThrow()
      expect((await getTable(file, 'pt_point', '', 'qa_raw_renamed', 1)).total).toBe(1)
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
      await write('pt_table', { name: 'qa_ads_table', protocol: 'ads' })
      await write('pt_table', { name: 'qa_iec_table', protocol: 'iec104' })
      await write(
        'dev_model',
        {
          id: 'qa_ads_model',
          name: 'QA ADS Model',
          device_type: 'turbine',
          point_table_name: 'qa_ads_table',
        },
        { modelFarm: 'qa_farm' },
      )
      await write('dev_model', {
        id: 'qa_iec_model',
        name: 'QA IEC Model',
        device_type: 'turbine',
        point_table_name: 'qa_iec_table',
      })
      expect(await getDeviceModelChoices(file)).toContainEqual({
        id: 'qa_ads_model',
        protocol: 'ads',
      })
      const validDeviceFile = file
      await expect(
        editConfig(file, {
          table: 'inst_device',
          input: { ...device, model_id: 'qa_ads_model' },
          current: device,
          child: { slave_id: '1' },
        }),
      ).rejects.toThrow('设备协议与型号点表不一致：qa_device')
      await expect(
        editConfig(file, {
          table: 'dev_model',
          input: {
            id: 'qa_model',
            name: 'QA Model',
            device_type: 'turbine',
            point_table_name: 'qa_ads_table',
          },
          current: { id: 'qa_model' },
        }),
      ).rejects.toThrow(/model referenced by device|设备协议与型号点表不一致/)
      expect(file).toBe(validDeviceFile)

      // An older draft may already contain the known mismatch. Opening it and repairing
      // the exact record remains possible, as does editing an unrelated resource.
      const sql = await initSqlJs({
        locateFile: () => resolve('node_modules/sql.js/dist/sql-wasm.wasm'),
      })
      const legacyDb = new sql.Database(file.bytes)
      legacyDb.run("UPDATE inst_device SET model_id='qa_ads_model' WHERE id='qa_device'")
      const legacy = await openConfig(legacyDb.export())
      legacyDb.close()
      const unrelated = await editConfig(legacy, {
        table: 'dev_group',
        input: { group: 'unrelated', farm_id: 'qa_farm' },
      })
      const repaired = await editConfig(unrelated, {
        table: 'inst_device',
        input: device,
        current: { ...device, model_id: 'qa_ads_model' },
        child: { slave_id: '1' },
      })
      await validateForExport(repaired)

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
      const collect = {
        id: 'qa_collect',
        collector_id: 'qa_collector',
        device_group: 'qa_devices',
        point_group: 'qa_points',
        interval_ms: '1000',
        enabled: '1',
      }
      await write('serv_sink', {
        ...defaults.serv_sink,
        ...common,
        id: 'qa_sink',
        name: 'QA Sink',
        hostname: 'sink',
        port: '50053',
      })
      const delivery = {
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
      }
      expect(await getDeliveryCollectorPairs(file, 'qa_farm')).toEqual([])
      const beforeDelivery = file.hash
      await expect(editConfig(file, { table: 'task_delivery', input: delivery })).rejects.toThrow(
        '分发任务缺少对应设备分组的采集任务：qa_delivery',
      )
      expect(file.hash).toBe(beforeDelivery)
      expect((await getTable(file, 'task_delivery', 'qa_farm', '', 1)).data).toHaveLength(0)
      await write('task_collector', collect)
      await write('pt_group', { group: 'qa_delivery_points' })
      await write('task_delivery', { ...delivery, point_group: 'qa_delivery_points' })
      expect(await getDeliveryCollectorPairs(file, 'qa_farm')).toEqual([
        { id: 'qa_collect', collector: 'qa_collector', group: 'qa_devices' },
      ])
      expect(await getDeliveryCollectorPairs(file, 'other_farm')).toEqual([])
      await expect(
        editConfig(file, {
          table: 'task_collector',
          input: collect,
          current: collect,
          remove: true,
        }),
      ).rejects.toThrow('分发任务缺少对应设备分组的采集任务：qa_delivery')
      expect((await getTable(file, 'task_collector', 'qa_farm', '', 1)).total).toBe(1)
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
      await write('dev_farm', { id: 'other_farm', name: 'Other Farm', enabled: '1' })
      await write('dev_group', { group: 'qa_devices', farm_id: 'other_farm' })
      await write(
        'inst_device',
        {
          ...device,
          id: 'qa_other_device',
          farm_id: 'other_farm',
          ip: '192.0.2.11',
        },
        { child: { slave_id: '1' } },
      )
      await write('serv_gateway', {
        ...defaults.serv_gateway,
        ...common,
        id: 'qa_other_gateway',
        name: 'Other Gateway',
        farm_id: 'other_farm',
        hostname: 'other-gateway',
        port: '50055',
      })
      await write('task_gateway', {
        id: 'qa_other_gateway_task',
        gateway_id: 'qa_other_gateway',
        name: 'Other Gateway',
        device_id: 'qa_other_device',
        listen_host: '192.0.2.21',
        listen_port: '1502',
        control: '{"enabled":false,"target":{"kind":"none"},"mappings":[]}',
      })
      const localGateway = {
        id: 'qa_local_output',
        target_type: 'gateway',
        hostname: 'gateway-local',
        port: '1502',
        enabled: '0',
      }
      await write('inst_sink', localGateway, { child: { gateway_id: 'qa_gateway_task' } })
      await write(
        'inst_sink',
        { ...localGateway, id: 'qa_other_output', hostname: 'gateway-other' },
        { child: { gateway_id: 'qa_other_gateway_task' } },
      )
      await write(
        'inst_sink',
        { id: 'qa_kafka', target_type: 'kafka', hostname: 'kafka', port: '9092', enabled: '0' },
        {
          child: { bootstrap_servers: '["kafka:9092"]', topic: 'qa-demo' },
        },
      )
      const choices = await getDeliveryOutputs(file, 'qa_farm')
      expect(choices).toContainEqual({ id: 'qa_target', mode: 'realtime' })
      expect(choices).toContainEqual({ id: 'qa_local_output', mode: 'realtime' })
      expect(choices).toContainEqual({ id: 'qa_kafka', mode: 'reliable' })
      expect(choices.some(({ id }) => id === 'qa_other_output')).toBe(false)
      expect(await getDeliveryOutputs(file, 'other_farm')).toContainEqual({
        id: 'qa_other_output',
        mode: 'realtime',
      })
      const failedBinding = file.hash
      await expect(
        editConfig(file, {
          table: 'task_delivery',
          input: { ...delivery, id: 'qa_bad_gateway', sink_id: 'qa_other_output', enabled: '0' },
        }),
      ).rejects.toThrow('网关输出与分发任务不在同一风场')
      await expect(
        editConfig(file, {
          table: 'task_delivery',
          input: { ...delivery, id: 'qa_bad_kafka', sink_id: 'qa_kafka', enabled: '0' },
        }),
      ).rejects.toThrow('分发模式与输出类型不匹配')
      expect(file.hash).toBe(failedBinding)
      await write('task_delivery', {
        ...delivery,
        id: 'qa_valid_gateway',
        sink_id: 'qa_local_output',
        enabled: '0',
      })
      const beforeRetarget = file.hash
      await expect(
        editConfig(file, {
          table: 'inst_sink',
          input: localGateway,
          current: localGateway,
          child: { gateway_id: 'qa_other_gateway_task' },
        }),
      ).rejects.toThrow('网关输出与分发任务不在同一风场')
      expect(file.hash).toBe(beforeRetarget)
      await write('serv_collector', {
        ...defaults.serv_collector,
        ...common,
        id: 'qa_reliable_collector',
        max_staleness_ms: null,
        name: 'Reliable Collector',
        hostname: 'collector-reliable',
        port: '50054',
        delivery_mode: 'reliable',
        metrics_windows_s: '[60,300,3600]',
      })
      await write('task_collector', {
        ...collect,
        id: 'qa_reliable_collect',
        collector_id: 'qa_reliable_collector',
        max_staleness_ms: null,
        name: 'Reliable Collector',
        enabled: '0',
      })
      const reliable = {
        ...delivery,
        id: 'qa_reliable_delivery',
        collector_id: 'qa_reliable_collector',
        max_staleness_ms: null,
        name: 'Reliable Collector',
        delivery_mode: 'reliable',
        policy: null,
        period_ms: null,
        enabled: '0',
      }
      const beforeReliable = file.hash
      await expect(editConfig(file, { table: 'task_delivery', input: reliable })).rejects.toThrow(
        '分发模式与输出类型不匹配',
      )
      expect(file.hash).toBe(beforeReliable)
      await write('task_delivery', { ...reliable, sink_id: 'qa_kafka' })
      // The exact invalid imported row is repairable; unrelated saves are not blocked.
      const staleDb = new sql.Database(file.bytes)
      staleDb.run("UPDATE task_delivery SET sink_id='qa_target' WHERE id='qa_reliable_delivery'")
      const stale = await openConfig(staleDb.export())
      staleDb.close()
      const unchangedOther = await editConfig(stale, {
        table: 'dev_group',
        input: { group: 'repair-proof', farm_id: 'qa_farm' },
      })
      const repairedDelivery = await editConfig(unchangedOther, {
        table: 'task_delivery',
        current: reliable,
        input: { ...reliable, sink_id: 'qa_kafka' },
      })
      await validateForExport(repairedDelivery)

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
        expect(
          (await getTable(file, table, 'qa_farm', '', 1)).data.some((row) => row.id === id),
        ).toBe(true)
        expect((await getTable(file, table, 'not-qa', '', 1)).total).toBe(0)
      }
      const result = await getTable(file, 'task_collector', 'qa_farm', 'qa_collect', 1)
      expect(result.data[0]?.id).toBe('qa_collect')
      const options = await getOptions(file, [['meta_unit', 'unit']], 'qa_farm')
      expect(options['meta_unit.unit']).toContain(baselineUnit)
      await validateForExport(file)
      const reopened = await openConfig(file.bytes)
      expect(reopened.hash).toBe(file.hash)
      expect(Buffer.compare(reopened.bytes, file.bytes)).toBe(0)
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

it('accepts a newly created disabled farm without making it selectable', async () => {
  const api = await import('../src/api/resource')
  const store = await import('../src/native-config/store')
  const seed = await newConfig('2.3.0')
  const input = { id: 'new-site', name: 'New', source: '', basis: 'blank' as const }
  const file = await editConfig(seed, {
    table: 'dev_farm',
    input: { id: input.id, name: input.name, enabled: '0' },
  })
  const headers = vi.spyOn(api, 'writeHeaders').mockReturnValue({
    'X-CSRF-Token': 'test',
    'Idempotency-Key': 'test',
  })
  try {
    const reply = (db: typeof seed) =>
      new Response(Uint8Array.from(db.bytes), {
        status: 201,
        headers: { ETag: '"' + db.hash + '"' },
      })
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValueOnce(reply(seed)).mockResolvedValueOnce(reply(file)),
    )
    await expect(store.requestFarmCreation(input, seed.hash)).rejects.toThrow('缺少新增风场')
    await store.requestFarmCreation(input, seed.hash)
    expect(store.nativeDraft.value?.hash).toBe(file.hash)
    expect(store.projectFarms.value).toEqual([])
  } finally {
    headers.mockRestore()
  }
})
