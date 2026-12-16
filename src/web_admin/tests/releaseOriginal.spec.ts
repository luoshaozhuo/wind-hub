import initSqlJs from 'sql.js'
import previous21 from '../src/native-config/template-2.1.0.sql?raw'
import { resolve } from 'node:path'
import { afterEach, describe, expect, it, vi } from 'vitest'
import {
  editConfig,
  getConfigCounts,
  getTable,
  newConfig,
  openConfig,
  validateForExport,
} from '../src/native-config/database'
import { releasePreset } from '../src/native-config/releaseOriginal'
import { releaseFixtureBytes, serveReleaseFixture } from './releaseFixture'

vi.mock('sql.js/dist/sql-wasm.wasm?url', () => ({
  default: resolve(process.cwd(), 'node_modules/sql.js/dist/sql-wasm.wasm'),
}))
afterEach(() => vi.unstubAllGlobals())

describe('release baseline for 2.1.0', () => {
  it('uses the exact release bytes, and leaves them unchanged when a farm is created in a copy', async () => {
    const fetcher = serveReleaseFixture()
    const original = await newConfig('2.1.0')
    expect(original.hash).toBe(releasePreset.original_db_sha256)
    expect(original.farms).toEqual([])
    const tables = [
      'meta_protocol',
      'meta_quantity',
      'meta_unit',
      'meta_iec104_type',
      'meta_iec104_cot',
      'pt_business_point',
      'inst_device',
      'inst_broker',
      'task_delivery',
    ] as const
    expect(await getConfigCounts(original, tables, '')).toEqual({
      meta_protocol: 3,
      meta_quantity: 80,
      meta_unit: 269,
      meta_iec104_type: 21,
      meta_iec104_cot: 39,
      pt_business_point: 449,
      inst_device: 0,
      inst_broker: 0,
      task_delivery: 0,
    })
    const working = await editConfig(original, {
      table: 'dev_farm',
      input: { id: 'release_qa', name: 'Release QA', enabled: '1' },
    })
    expect(working.hash).not.toEqual(original.hash)
    const reopened = await openConfig(working.bytes)
    expect(reopened.farms).toEqual([{ id: 'release_qa', name: 'Release QA' }])
    await validateForExport(reopened)
    expect(original.bytes).toEqual(releaseFixtureBytes())
    expect(fetcher).toHaveBeenCalledTimes(1)
  })

  it('preserves both released 2.1.0 schema shapes and their original bytes', async () => {
    const sql = await initSqlJs({
      locateFile: () => resolve('node_modules/sql.js/dist/sql-wasm.wasm'),
    })
    const db = new sql.Database()
    try {
      db.run(previous21)
      const bytes = db.export()
      const previous = await openConfig(bytes)
      const current = await openConfig(releaseFixtureBytes())
      const readColumns = async (snapshot: typeof previous) =>
        (await getTable(snapshot, 'serv_sink', '', '', 1)).columns.map((c) => c.name)
      expect((await readColumns(previous)).some((name) => name.startsWith('pull_max_'))).toBe(false)
      expect((await readColumns(current)).slice(-3)).toEqual([
        'pull_max_messages',
        'pull_max_bytes',
        'pull_max_wait_ms',
      ])
      expect(previous.bytes).toBe(bytes)
      for (const snapshot of [previous, current]) {
        const copy = await editConfig(snapshot, {
          table: 'dev_farm',
          input: { id: 'shape_qa', name: 'Shape QA', enabled: '1' },
        })
        const reopened = await openConfig(copy.bytes)
        expect(await readColumns(reopened)).toEqual(await readColumns(snapshot))
        await validateForExport(reopened)
      }
      db.run('ALTER TABLE serv_sink ADD COLUMN unsupported_shape TEXT')
      await expect(openConfig(db.export())).rejects.toThrow('结构与当前版本模板不一致')
    } finally {
      db.close()
    }
  })

  it('fails closed for transport errors or a same-size corrupted baseline; older creation and existing import do not fetch', async () => {
    const fetcher = vi.fn(async () => new Response(null, { status: 404 }))
    vi.stubGlobal('fetch', fetcher)
    await expect(newConfig('2.1.0')).rejects.toThrow('无法读取内置发布基线')
    const altered = releaseFixtureBytes()
    altered[altered.length - 1] = (altered[altered.length - 1] ?? 0) ^ 1
    fetcher.mockResolvedValueOnce(new Response(altered))
    await expect(newConfig('2.1.0')).rejects.toThrow('校验失败')
    expect((await newConfig('1.0.0')).version).toBe('1.0.0')
    expect((await openConfig(releaseFixtureBytes())).hash).toBe(releasePreset.original_db_sha256)
    expect(fetcher).toHaveBeenCalledTimes(2)
  })
})
