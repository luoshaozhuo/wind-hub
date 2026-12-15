// @vitest-environment jsdom
import { describe, expect, it, vi } from 'vitest'
import { resolve } from 'node:path'
import { spawnSync } from 'node:child_process'
import { selectedPreviewFarm, selectPreviewFarm } from '../src/mocks/farmCatalog'
import { emptyDraftRows } from '../src/domain/configDraftSchema'

import { derivePointTable, editPointTable } from '../src/domain/configCatalog'
import {
  addFarmToOpenedDatabase,
  buildFarmDatabase,
  bytesOf,
  canAddFarmToOpenedDatabase,
  getFarmDraft,
  importFarmDraft,
  inspectFarmDatabase,
  openDatabase,
  previewNativeTasks,
  reconcileDatabaseFarm,
  replaceOpenDatabase,
  saveFarmDraft,
  workingFarmRows,
} from '../src/mocks/configDraft'

vi.mock('sql.js/dist/sql-wasm.wasm?url', () => ({
  default: resolve(process.cwd(), 'node_modules/sql.js/dist/sql-wasm.wasm'),
}))

describe('isolated Mock SQLite configuration', () => {
  it('roundtrips bytes and counts, blocks broken references and keeps the base unchanged', async () => {
    const data = emptyDraftRows()
    data.device_types.push({ id: 'wind', name: '风机' })
    data.device_models.push({ id: 'mock', name: 'Mock 型号', type_id: 'wind' })
    data.instances.push({ id: 'wtg-01', type_id: 'wind', model: 'mock', enabled: '1' })
    const base = await saveFarmDraft('draft-unit-test-base', data)
    expect(base.tables).toBe(11)
    expect(base.records).toBe(6)
    expect(base.hash).toMatch(/^[a-f0-9]{64}$/)
    expect(new TextDecoder().decode(bytesOf(base).slice(0, 16))).toBe('SQLite format 3\x00')
    await expect(
      saveFarmDraft('draft-unit-test-base', { ...data, device_types: [] }),
    ).rejects.toThrow('引用')
    expect(getFarmDraft('draft-unit-test-base')?.hash).toBe(base.hash)
    const copy = await importFarmDraft(
      'draft-unit-test-copy',
      Uint8Array.from(bytesOf(base)).buffer,
    )
    expect(copy.rows).toEqual(base.rows)
    expect(copy.hash).toBe(base.hash)
    expect(bytesOf(copy)).toEqual(bytesOf(base))
    const edited = await saveFarmDraft('draft-unit-test-copy', {
      ...copy.rows,
      device_types: [{ id: 'wind', name: '风电机组' }],
    })
    expect(edited.hash).not.toBe(copy.hash)
    expect(getFarmDraft('draft-unit-test-base')?.rows.device_types[0]?.name).toBe('风机')
  })
})

describe('configuration catalog and point-table drilldown', () => {
  it('derives a standalone copy of only the selected table and preserves the imported lineage', async () => {
    const rows = emptyDraftRows()
    rows.point_tables.push({ id: 'main', protocol: 'ads' }, { id: 'other', protocol: 'modbus' })
    rows.points.push(
      { id: 'x', table_id: 'main', data_type: 'float32', address: '{"symbol":"MAIN.x"}' },
      { id: 'y', table_id: 'other', data_type: 'float32' },
    )
    const next = derivePointTable(rows, { id: 'copy', derived_from: 'main' })
    expect(next.point_tables.at(-1)).toEqual({ id: 'copy', protocol: 'ads', derived_from: 'main' })
    expect(next.points.filter((p) => p.table_id === 'copy').map((p) => p.id)).toEqual(['x'])
    next.points.at(-1)!.address = '{"symbol":"MAIN.copy"}'
    expect(rows.points[0]?.address).toBe('{"symbol":"MAIN.x"}')
    expect(() => derivePointTable(next, { id: 'copy', derived_from: 'main' })).toThrow('重复')
    const saved = await saveFarmDraft('draft-derive-check', next)
    const imported = await importFarmDraft(
      'draft-derive-import',
      Uint8Array.from(bytesOf(saved)).buffer,
    )
    expect(imported.rows).toEqual(saved.rows)
  })

  it('blocks cross-type model/group assignments and referenced model deletion', async () => {
    const rows = emptyDraftRows()
    rows.device_types.push({ id: 'wind', name: '风机' }, { id: 'pcs', name: 'PCS' })
    rows.device_models.push({ id: 'w1', name: 'Wind 1', type_id: 'wind' })
    rows.device_groups.push({ id: 'p', name: 'PCS Group', type_id: 'pcs' })
    rows.instances.push({
      id: 'wind01',
      type_id: 'wind',
      model: 'w1',
      host: '192.0.2.44',
      port: '502',
      enabled: '1',
    })
    const valid = await saveFarmDraft('draft-catalog-check', rows)
    expect(valid.rows.instances[0]?.port).toBe('502')
    await expect(
      saveFarmDraft('draft-catalog-check', { ...rows, device_models: [] }),
    ).rejects.toThrow('型号')
    await expect(
      saveFarmDraft('draft-catalog-check', {
        ...rows,
        instances: [{ ...rows.instances[0]!, type_id: 'pcs' }],
      }),
    ).rejects.toThrow('型号')
    await expect(
      saveFarmDraft('draft-catalog-check', {
        ...rows,
        instances: [{ ...rows.instances[0]!, group_id: 'p' }],
      }),
    ).rejects.toThrow('分组')
    expect(getFarmDraft('draft-catalog-check')?.hash).toBe(valid.hash)
  })
})

describe('point editor catalog from an imported SQLite file', () => {
  it('rejects a dictionary-only database without replacing any rows', async () => {
    const { default: initSql } = await import('sql.js')
    const { Database } = await initSql({
      locateFile: () => resolve(process.cwd(), 'node_modules/sql.js/dist/sql-wasm.wasm'),
    })
    const db = new Database()
    db.run(`
      CREATE TABLE pt_business_point(name TEXT, description TEXT, unit TEXT, dtype TEXT);
      CREATE TABLE meta_unit(unit TEXT, symbol TEXT);
      CREATE TABLE meta_datatype(dtype TEXT, description TEXT);
      CREATE TABLE meta_protocol_datatype(protocol TEXT, raw_dtype TEXT);
      CREATE TABLE meta_iec104_type(name TEXT, description TEXT);
      INSERT INTO pt_business_point VALUES ('power', '实际功率', 'kw', 'float32');
      INSERT INTO meta_unit VALUES ('kw', 'kW');
      INSERT INTO meta_datatype VALUES ('float32', '32 位浮点');
      INSERT INTO meta_protocol_datatype VALUES ('ads', 'REAL'), ('modbus', 'float32');
      INSERT INTO meta_iec104_type VALUES ('M_ME_NB_1','遥测');
    `)
    const bytes = Uint8Array.from(db.export()).buffer
    db.close()
    const rows = emptyDraftRows()
    rows.point_tables.push({ id: 'old-only', protocol: 'ads' })
    const prior = await saveFarmDraft('catalog-v157', rows)
    await expect(importFarmDraft('catalog-v157', bytes)).rejects.toThrow('仅字典')
    expect(getFarmDraft('catalog-v157')?.hash).toBe(prior.hash)
    expect(getFarmDraft('catalog-v157')?.rows.point_tables[0]?.id).toBe('old-only')
  })

  it('updates source without overwriting local points and rejects cycles', () => {
    const rows = emptyDraftRows()
    const old = { id: 'target', protocol: 'ads', derived_from: 's1' }
    rows.point_tables.push(
      old,
      { id: 's1', protocol: 'ads' },
      { id: 's2', protocol: 'ads' },
      { id: 'child', protocol: 'ads', derived_from: 'target' },
    )
    rows.points.push(
      { id: 'shared', table_id: 'target', business: 'local' },
      { id: 'shared', table_id: 's2', business: 'remote' },
      { id: 'new', table_id: 's2', business: 'remote' },
    )
    const changed = editPointTable(rows, { ...old, derived_from: 's2' }, old)
    expect(
      changed.points
        .filter((row) => row.table_id === 'target')
        .map(({ id, business }) => [id, business]),
    ).toEqual([
      ['shared', 'local'],
      ['new', 'remote'],
    ])
    expect(
      editPointTable(changed, { ...old, derived_from: '' }, changed.point_tables[0]!).points,
    ).toEqual(changed.points)
    expect(() => editPointTable(rows, { ...old, derived_from: 'child' }, old)).toThrow('循环')
  })
})

const release = spawnSync(
  'git',
  ['show', 'e4a2236685a4faa95aba5f1c4cbf8dd1fc8e9444:deploy/windhub_configuration.sqlite3'],
  { maxBuffer: 1024 * 1024 },
)

describe('complete native SQLite restore', () => {
  it.skipIf(release.status !== 0)(
    'reads gateway, command and generation tasks by service farm without modifying bytes',
    async () => {
      const fixture = Uint8Array.from(release.stdout)
      const { database } = await inspectFarmDatabase('simulation', fixture.buffer)
      for (const [kind, count] of [
        ['gateway', 6],
        ['commander', 2],
        ['generator', 1],
      ] as const) {
        const rows = await previewNativeTasks(database, 'simulation', kind)
        expect(rows).toHaveLength(count)
        expect(rows.every((row) => row.id && row.service && row.detail)).toBe(true)
        expect(await previewNativeTasks(database, 'unknown', kind)).toEqual([])
      }
      expect(bytesOf(database)).toEqual(fixture)
    },
  )
  it.skipIf(release.status !== 0)(
    'replaces all business data, preserves bytes, and edits only supported groups in place',
    async () => {
      const farm = 'native-v160'
      const prior = emptyDraftRows()
      prior.point_tables.push({ id: 'old-only', protocol: 'ads' })
      await saveFarmDraft(farm, prior)
      const fixture = Uint8Array.from(release.stdout)
      const imported = await importFarmDraft(farm, fixture.buffer)
      expect(imported.native).toBe(true)
      expect(imported.hash).toBe('363156224ca99c15c5d7114c28ea711887ac82fa8f05c2e4700cc84fbdba8eb0')
      expect(bytesOf(imported)).toEqual(fixture)
      expect(imported.tables).toBe(45)
      expect(imported.rows.device_models).toHaveLength(7)
      expect(imported.rows.instances).toHaveLength(15)
      expect(imported.rows.collector_tasks).toHaveLength(3)
      expect(imported.rows.delivery_tasks).toHaveLength(3)
      expect(imported.rows.point_tables.some(({ id }) => id === 'old-only')).toBe(false)
      expect(imported.pointCatalog?.business).toHaveLength(449)
      await expect(saveFarmDraft(farm, { ...imported.rows, instances: [] })).rejects.toThrow('暂仅')
      expect(getFarmDraft(farm)?.hash).toBe(imported.hash)
      expect(imported.nativePointGroupEdits).toBe(true)
      await expect(
        saveFarmDraft(farm, {
          ...imported.rows,
          point_groups: imported.rows.point_groups.filter(({ id }) => id !== 'all'),
        }),
      ).rejects.toThrow('引用')
      expect(getFarmDraft(farm)?.hash).toBe(imported.hash)

      const { default: initSql } = await import('sql.js')
      const { Database } = await initSql({
        locateFile: () => resolve(process.cwd(), 'node_modules/sql.js/dist/sql-wasm.wasm'),
      })
      const source = new Database(fixture)
      source.run(
        "CREATE TABLE future_extension(data TEXT); INSERT INTO future_extension VALUES ('keep');",
      )
      source.run(
        `INSERT INTO pt_group("group",description) VALUES ('untouched', '  preserve original spacing  ');`,
      )
      const full = await importFarmDraft(farm, Uint8Array.from(source.export()).buffer)
      const schema = (db: typeof source) =>
        db.exec('SELECT type,name,sql FROM sqlite_schema ORDER BY type,name')[0]?.values
      const edited = await saveFarmDraft(farm, {
        ...full.rows,
        point_groups: [...full.rows.point_groups, { id: 'v160-new-group', name: '新增' }],
      })
      const editedDb = new Database(bytesOf(edited))
      expect(edited.native).toBe(true)
      expect(edited.hash).not.toBe(full.hash)
      expect(edited.rows.point_groups).toContainEqual({ id: 'v160-new-group', name: '新增' })
      expect(editedDb.exec('SELECT data FROM future_extension')[0]?.values).toEqual([['keep']])
      expect(edited.rows.point_groups).toContainEqual({
        id: 'untouched',
        name: '  preserve original spacing  ',
      })
      expect(schema(editedDb)).toEqual(schema(source))
      expect(editedDb.exec('PRAGMA integrity_check')[0]?.values).toEqual([['ok']])
      source.run(`CREATE TRIGGER future_hook AFTER INSERT ON PT_GROUP BEGIN
        INSERT INTO future_extension VALUES ('unexpected');
      END;`)
      const unsafe = await importFarmDraft(farm, Uint8Array.from(source.export()).buffer)
      expect(unsafe.nativePointGroupEdits).toBe(false)
      await expect(
        saveFarmDraft(farm, {
          ...unsafe.rows,
          point_groups: [...unsafe.rows.point_groups, { id: 'blocked', name: '不能写入' }],
        }),
      ).rejects.toThrow('暂仅')
      expect(getFarmDraft(farm)?.hash).toBe(unsafe.hash)
      source.close()
      editedDb.close()
    },
  )
})

describe('opened database determines the global farm choices', () => {
  it.skipIf(release.status !== 0)(
    'clears absent selections, keeps a valid selection and scopes business rows',
    async () => {
      const { database } = await inspectFarmDatabase('', Uint8Array.from(release.stdout).buffer)
      const farms = database.farms!
      expect(farms.map(({ id }) => id)).toEqual(['simulation'])
      expect(reconcileDatabaseFarm(farms, 'demo-wind-farm')).toBe('')
      expect(reconcileDatabaseFarm(farms, farms[0]!.id)).toBe(farms[0]!.id)
      expect(reconcileDatabaseFarm(farms, '')).toBe('')
      replaceOpenDatabase(database)
      expect(openDatabase()?.hash).toBe(database.hash)
      expect(getFarmDraft('demo-wind-farm')).toBeUndefined()
      const ids = farms.map(({ id }) =>
        workingFarmRows(id, 'demo-wind-farm', {} as never).instances.map(({ id }) => id),
      )
      expect(ids.flat()).toHaveLength(5)
      expect(new Set(ids.flat()).size).toBe(5)
      expect(workingFarmRows('', 'demo-wind-farm', {} as never).instances).toEqual([])
      const selected = farms[0]!.id
      const scoped = workingFarmRows(selected, '', {} as never)
      const next = await saveFarmDraft(selected, {
        ...scoped,
        point_groups: [...scoped.point_groups, { id: 'v161-new-group', name: '新增' }],
      })
      expect(next.rows.instances).toHaveLength(15)
      expect(next.farms).toEqual(farms)
      expect(canAddFarmToOpenedDatabase()).toBe(true)
      const added = { id: 'secondary-farm', name: '新风场' }
      await addFarmToOpenedDatabase(added)
      const updated = openDatabase()!
      expect(updated.native).toBe(true)
      expect(updated.farms).toContainEqual(added)
      expect(updated.records).toBe(next.records + 1)
      expect(updated.tables).toBe(next.tables)
      expect(updated.hash).not.toBe(next.hash)
      expect(updated.rows).toEqual(next.rows)
      const reopened = await inspectFarmDatabase('', Uint8Array.from(bytesOf(updated)).buffer)
      expect(reopened.database.farms).toContainEqual(added)
      const { default: initSql } = await import('sql.js')
      const { Database } = await initSql({
        locateFile: () => resolve(process.cwd(), 'node_modules/sql.js/dist/sql-wasm.wasm'),
      })
      const unsafeDb = new Database(bytesOf(updated))
      unsafeDb.run('CREATE TRIGGER external AFTER INSERT ON DEV_FARM BEGIN SELECT 1; END;')
      const unsafe = await inspectFarmDatabase('', Uint8Array.from(unsafeDb.export()).buffer)
      unsafeDb.close()
      replaceOpenDatabase(unsafe.database)
      expect(canAddFarmToOpenedDatabase()).toBe(false)
      await expect(addFarmToOpenedDatabase({ id: 'blocked', name: 'no' })).rejects.toThrow('不支持')
      expect(openDatabase()?.hash).toBe(unsafe.database.hash)
    },
  )
})

it('persists a new farm in the opened Mock SQLite without switching or copying scoped configuration', async () => {
  const original = emptyDraftRows()
  original.device_types.push({ id: 'wind', name: '风机' })
  original.device_models.push({ id: 'mock', name: '风机型号', type_id: 'wind' })
  original.instances.push({ id: 'wtg-01', type_id: 'wind', model: 'mock', enabled: '1' })
  original.collector_tasks.push({ id: 'collect', device_id: 'wtg-01', enabled: '1' })
  original.delivery_tasks.push({ id: 'deliver', kind: 'kafka', enabled: '1' })
  original.collector_routes.push({ task_id: 'collect', delivery_id: 'deliver' })
  const initial = await buildFarmDatabase('primary', original)
  const { database } = await inspectFarmDatabase('', Uint8Array.from(bytesOf(initial)).buffer)
  replaceOpenDatabase(database)
  selectPreviewFarm('primary')
  await addFarmToOpenedDatabase({ id: 'secondary', name: '二号风场' })
  const afterAdd = openDatabase()!
  expect(selectedPreviewFarm()).toBe('primary')
  expect(afterAdd.hash).not.toBe(initial.hash)
  expect(afterAdd.records).toBe(initial.records + 1)
  expect(afterAdd.rows).toEqual(initial.rows)
  await expect(addFarmToOpenedDatabase({ id: 'SECONDARY', name: '重复' })).rejects.toThrow('已存在')
  expect(openDatabase()?.hash).toBe(afterAdd.hash)
  const { database: reopened } = await inspectFarmDatabase(
    '',
    Uint8Array.from(bytesOf(afterAdd)).buffer,
  )
  expect(reopened.farms).toEqual([
    { id: 'primary', name: 'primary' },
    { id: 'secondary', name: '二号风场' },
  ])
  replaceOpenDatabase(reopened)
  const scoped = workingFarmRows('secondary', '', {} as never)
  expect(scoped.instances).toEqual([])
  expect(scoped.collector_tasks).toEqual([])
  expect(scoped.delivery_tasks).toEqual([])
  expect(scoped.collector_routes).toEqual([])
  scoped.instances.push({ id: 'wtg-02', type_id: 'wind', model: 'mock', enabled: '1' })
  const edited = await saveFarmDraft('secondary', scoped)
  expect(edited.farms).toEqual(reopened.farms)
  expect(workingFarmRows('primary', '', {} as never).instances.map(({ id }) => id)).toEqual([
    'wtg-01',
  ])
  const { database: editedReopened } = await inspectFarmDatabase(
    '',
    Uint8Array.from(bytesOf(edited)).buffer,
  )
  replaceOpenDatabase(editedReopened)
  expect(workingFarmRows('secondary', '', {} as never).instances.map(({ id }) => id)).toEqual([
    'wtg-02',
  ])
})
