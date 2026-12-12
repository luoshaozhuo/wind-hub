// @vitest-environment jsdom
import { describe, expect, it, vi } from 'vitest'
import { resolve } from 'node:path'
import { emptyDraftRows } from '../src/domain/configDraftSchema'
import { dataTypesForProtocol, validatePointEdit } from '../src/domain/pointCatalog'
import { derivePointTable, editPointTable } from '../src/domain/configCatalog'
import { bytesOf, getFarmDraft, importFarmDraft, saveFarmDraft } from '../src/mocks/configDraft'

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
    expect(copy.hash).not.toBe(base.hash)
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
  it('reuses the named dictionary tables and keeps them isolated and exportable', async () => {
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
    const rows = emptyDraftRows()
    rows.point_tables.push({ id: 'a', protocol: 'ads' })
    const imported = await importFarmDraft(
      'catalog-v157',
      Uint8Array.from(db.export()).buffer,
      rows,
    )
    db.close()
    const catalog = imported.pointCatalog!
    expect(imported.rows.point_tables[0]?.id).toBe('a')
    expect(catalog.business[0]?.id).toBe('power')
    expect(dataTypesForProtocol(catalog, 'ads').map(({ id }) => id)).toEqual(['REAL'])
    expect(dataTypesForProtocol(catalog, 'modbus').map(({ id }) => id)).toEqual(['float32'])
    expect(() =>
      validatePointEdit({ data_type: 'REAL' }, undefined, 'ads', catalog, { symbol: 'MAIN.P' }),
    ).toThrow('业务点')
    expect(() =>
      validatePointEdit({ business: 'power', data_type: 'float32' }, undefined, 'ads', catalog, {
        symbol: 'MAIN.P',
      }),
    ).toThrow('数据类型')
    expect(
      validatePointEdit(
        { business: 'power', data_type: 'REAL', unit: 'kw' },
        undefined,
        'ads',
        catalog,
        { symbol: 'MAIN.P' },
      ),
    ).toBe('{"symbol":"MAIN.P"}')
    const resumed = await importFarmDraft(
      'catalog-v157-roundtrip',
      Uint8Array.from(bytesOf(imported)).buffer,
    )
    expect(resumed.pointCatalog).toEqual(catalog)
    expect(getFarmDraft('catalog-never-imported')).toBeUndefined()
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
