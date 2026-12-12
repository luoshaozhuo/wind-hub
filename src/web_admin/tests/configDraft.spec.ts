// @vitest-environment jsdom
import { describe, expect, it, vi } from 'vitest'
import { resolve } from 'node:path'
import { emptyDraftRows } from '../src/domain/configDraftSchema'
import { bytesOf, getFarmDraft, importFarmDraft, saveFarmDraft } from '../src/mocks/configDraft'

vi.mock('sql.js/dist/sql-wasm.wasm?url', () => ({
  default: resolve(process.cwd(), 'node_modules/sql.js/dist/sql-wasm.wasm'),
}))

describe('isolated Mock SQLite configuration', () => {
  it('roundtrips bytes and counts, blocks broken references and keeps the base unchanged', async () => {
    const data = emptyDraftRows()
    data.device_types.push({ id: 'wind', name: '风机' })
    data.instances.push({ id: 'wtg-01', type_id: 'wind', model: 'mock', enabled: '1' })
    const base = await saveFarmDraft('draft-unit-test-base', data)
    expect(base.tables).toBe(9)
    expect(base.records).toBe(5)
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
