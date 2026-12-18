import { createHash } from 'node:crypto'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { expect, it, vi } from 'vitest'
import {
  appendFarm,
  editInventory,
  getConfigCounts,
  getTable,
  openConfig,
  validateForExport,
} from '../src/native-config/database'
import { newReleaseConfig } from './releaseFixture'
import { loadStartupDatabase } from '../src/native-config/startupDatabase'
import metadata from '../release-baseline/default_db.manifest.json'

vi.mock('sql.js/dist/sql-wasm.wasm?url', () => ({
  default: resolve(process.cwd(), 'node_modules/sql.js/dist/sql-wasm.wasm'),
}))

it('supports importing the historical demo and dictionary-only fixtures', async () => {
  const bytes = Uint8Array.from(readFileSync(resolve('release-baseline/default_db.sqlite3')))
  expect(bytes.length).toBe(metadata.size)
  expect(createHash('sha256').update(bytes).digest('hex')).toBe(metadata.sha256)
  const demo = await openConfig(bytes)
  expect(demo.farms).toEqual([{ id: 'demo_hybrid', name: metadata.name }])
  await validateForExport(demo)
  const tables = Object.keys(metadata.rows) as Parameters<typeof getConfigCounts>[1]
  expect(await getConfigCounts(demo, tables, 'demo_hybrid')).toEqual(metadata.rows)
  const sets = (await getTable(demo, 'pt_set', '', '', 1, 40)).data.map((row) => row.id)
  expect(sets).toEqual(
    expect.arrayContaining([
      'ads_4xems',
      'bess_sim',
      'dcems_g1',
      'grid_pv_sim_shared',
      'grid_sim',
      'gw2mw',
      'iec104_wtg',
      'ppc_sim',
      'pv_sim',
      'tz2mw',
      'wtg_sim',
    ]),
  )
  const groups = (await getTable(demo, 'pt_group', '', '', 1, 40)).data.map((row) => row.group)
  expect(groups).toEqual(
    expect.arrayContaining([
      'all',
      'control',
      'converter',
      'electrical',
      'generator',
      'hub',
      'measurement',
      'meteorology',
      'pitch',
      'status',
      'unclassified',
      'weather',
      'yaw',
    ]),
  )
  const devices = (await getTable(demo, 'inst_device', 'demo_hybrid', '', 1)).data
  expect(new Set(devices.map((row) => row.protocol))).toEqual(new Set(['ads', 'iec104', 'modbus']))
  expect(devices.every((row) => row.enabled === 0 && String(row.ip).startsWith('192.0.2.'))).toBe(
    true,
  )
  for (const table of [
    'task_collector',
    'task_delivery',
    'task_gateway',
    'task_commander',
    'task_data_generator',
    'serv_gateway',
    'serv_sink',
  ] as const) {
    const { data } = await getTable(demo, table, 'demo_hybrid', '', 1)
    expect(data.length).toBeGreaterThan(0)
    expect(data.every((row) => row.enabled === 0)).toBe(true)
  }
  try {
    const blank = await newReleaseConfig()
    expect(blank.hash).toBe(metadata.base_sha256)
    expect(blank.farms).toEqual([])
    expect(
      (await getConfigCounts(blank, ['pt_point', 'inst_device', 'task_collector'], '')).inst_device,
    ).toBe(0)
  } finally {
    vi.unstubAllGlobals()
  }
})

const deployBytes = Uint8Array.from(
  readFileSync(resolve('../../deploy/windhub_configuration.sqlite3')),
)
const digest = createHash('sha256').update(deployBytes).digest('hex')
it('initializes from the deployment database and preserves an existing selection', async () => {
  vi.stubGlobal('__WINDHUB_SEED_SHA256__', digest)
  const bytes = deployBytes
  const fetcher = vi.fn(async () => new Response(bytes))
  vi.stubGlobal('fetch', fetcher)
  try {
    expect(await loadStartupDatabase(() => true)).toBeUndefined()
    expect(fetcher).not.toHaveBeenCalled()
    const initial = (await loadStartupDatabase(() => false))!
    expect(initial.farms.map((f) => f.id)).toEqual(['simulation'])
    expect(initial.hash).toBe(createHash('sha256').update(bytes).digest('hex'))
    await validateForExport(initial)
    expect(fetcher).toHaveBeenCalledWith(
      expect.stringContaining('config-presets/windhub_configuration.sqlite3'),
    )
    const opened = vi.fn().mockReturnValueOnce(false).mockReturnValue(true)
    expect(await loadStartupDatabase(opened)).toBeUndefined()
  } finally {
    vi.unstubAllGlobals()
  }
})

it('rejects a damaged deployment database without falling back to another library', async () => {
  vi.stubGlobal('__WINDHUB_SEED_SHA256__', digest)
  vi.stubGlobal(
    'fetch',
    vi.fn(async () => new Response(new Uint8Array(10))),
  )
  try {
    await expect(loadStartupDatabase(() => false)).rejects.toThrow('部署配置库校验失败')
  } finally {
    vi.unstubAllGlobals()
  }
})

it.each(['current', 'blank'] as const)(
  'appends a %s farm without changing existing farms',
  async (basis) => {
    const original = await openConfig(deployBytes)
    const copy = await appendFarm(
      original,
      basis === 'blank' ? '' : 'simulation',
      'wind-new',
      '新风场',
      basis,
    )
    await validateForExport(copy)
    expect(copy.farms).toEqual([...original.farms, { id: 'wind-new', name: '新风场' }])
    const sql = await (
      await import('sql.js')
    ).default({ locateFile: () => resolve('node_modules/sql.js/dist/sql-wasm.wasm') })
    const before = new sql.Database(original.bytes)
    const after = new sql.Database(copy.bytes)
    try {
      for (const [table] of before.exec(
        "SELECT name FROM sqlite_master WHERE type='table' AND (name LIKE 'pt_%' OR name LIKE 'meta_%' OR name IN ('dev_model','inst_broker','serv_configuration'))",
      )[0].values) {
        const query = 'SELECT * FROM ' + table
        expect(after.exec(query)).toEqual(before.exec(query))
      }
      for (const table of [
        'inst_device',
        'dev_group',
        'serv_collector',
        'serv_gateway',
        'serv_sink',
        'serv_storage_farm',
        'serv_commander',
        'serv_data_generator',
      ]) {
        const rows = 'SELECT * FROM ' + table + " WHERE farm_id='farm-a'"
        expect(after.exec(rows)).toEqual(before.exec(rows))
        const sourceRows = 'SELECT * FROM ' + table + " WHERE farm_id='simulation'"
        expect(after.exec(sourceRows)).toEqual(before.exec(sourceRows))
        const count = (db: typeof after, id: string) =>
          db.exec('SELECT COUNT(*) FROM ' + table + " WHERE farm_id='" + id + "'")[0].values[0][0]
        expect(count(after, 'wind-new')).toEqual(
          basis === 'current' ? count(before, 'simulation') : 0,
        )
      }
      for (const [task, service, key] of [
        ['task_delivery', 'serv_sink', 'sink_service_id'],
        ['task_gateway', 'serv_gateway', 'gateway_id'],
        ['task_commander', 'serv_commander', 'commander_id'],
        ['task_collector', 'serv_collector', 'collector_id'],
        ['task_data_generator', 'serv_data_generator', 'generator_id'],
      ]) {
        const byFarm = (db: typeof before, farm: string) =>
          db.exec(
            `SELECT t.* FROM ${task} t JOIN ${service} s ON t.${key}=s.id WHERE s.farm_id='${farm}' ORDER BY t.id`,
          )[0]?.values ?? []
        for (const farm of ['simulation', 'farm-a'])
          expect(byFarm(after, farm)).toEqual(byFarm(before, farm))
        expect(byFarm(after, 'wind-new').map((row) => row[0])).toEqual(
          basis === 'current'
            ? byFarm(before, 'simulation').map((row) => 'wind-new:' + row[0])
            : [],
        )
      }
      expect(after.exec("SELECT id FROM serv_sink WHERE farm_id='wind-new' AND enabled=1")).toEqual(
        [],
      )
      expect(original.hash).toBe(digest)
      await expect(appendFarm(original, 'simulation', 'farm-a', '重复', basis)).rejects.toThrow(
        '已存在',
      )
    } finally {
      before.close()
      after.close()
    }
  },
)

it('persists server ownership, prevents unauthorized control and rebinds actual endpoints', async () => {
  const seed = await openConfig(deployBytes)
  const farm = 'simulation'
  expect(seed.inventory?.instances.map((i) => i.kind).sort()).toEqual([
    'kafka',
    'nats',
    'redis',
    'tdengine',
  ])
  const external = await editInventory(seed, farm, {
    op: 'server',
    edit: false,
    item: { id: 'outside', managed: false, address: 'redis.example.org', farms: [] },
  })
  const item = {
    id: 'cache01',
    server: 'outside',
    kind: 'redis' as const,
    port: 6380,
    managed: false,
    alias: '',
  }
  await expect(
    editInventory(external, farm, {
      op: 'instance',
      edit: false,
      item: { ...item, managed: true },
    }),
  ).rejects.toThrow('外部服务器')
  await expect(
    editInventory(external, farm, {
      op: 'instance',
      edit: false,
      item: { ...item, server: 'absent' },
    }),
  ).rejects.toThrow('服务器')
  const added = await editInventory(external, farm, { op: 'instance', edit: false, item })
  await expect(editInventory(added, farm, { op: 'removeServer', id: 'outside' })).rejects.toThrow(
    '迁移',
  )
  const bound = await editInventory(added, farm, {
    op: 'bind',
    id: 'sink:ems_redis',
    target: item.id,
  })
  await expect(editInventory(bound, farm, { op: 'removeInstance', id: item.id })).rejects.toThrow(
    '引用',
  )
  const checked = await openConfig(bound.bytes)
  const outputs = await getTable(checked, 'inst_sink', farm, '', 1)
  expect(outputs.data.find((d) => d.id === 'ems_redis')).toMatchObject({
    hostname: 'redis.example.org',
    port: 6380,
  })
  const copied = await appendFarm(checked, farm, 'copy', '复用', 'current')
  expect(copied.inventory?.servers.find((s) => s.id === 'outside')?.farms).toEqual(
    expect.arrayContaining(['copy', farm]),
  )
  const blank = await appendFarm(checked, farm, 'blank', '空白', 'blank')
  expect(blank.inventory).toEqual(checked.inventory)

  await validateForExport(blank)
})
