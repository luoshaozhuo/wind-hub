// @vitest-environment jsdom
import { describe, expect, it, vi } from 'vitest'
import { resolve } from 'node:path'
import { emptyDraftRows } from '../src/domain/configDraftSchema'
import { derivePointTable } from '../src/domain/configCatalog'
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
