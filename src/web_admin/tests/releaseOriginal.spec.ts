import { Buffer } from 'node:buffer'
import initSqlJs from 'sql.js'
import { resolve } from 'node:path'
import { afterEach, describe, expect, it, vi } from 'vitest'
import {
  editConfig,
  getConfigCounts,
  getTable,
  openConfig,
  validateForExport,
} from '../src/native-config/database'
import { releaseFixtureBytes, newReleaseConfig, releasePreset } from './releaseFixture'

vi.mock('sql.js/dist/sql-wasm.wasm?url', () => ({
  default: resolve(process.cwd(), 'node_modules/sql.js/dist/sql-wasm.wasm'),
}))
afterEach(() => vi.unstubAllGlobals())

describe('release baseline for native configuration', () => {
  it('uses the exact release bytes, and leaves them unchanged when a farm is created in a copy', async () => {
    const original = await newReleaseConfig()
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
    expect(Buffer.compare(original.bytes, releaseFixtureBytes())).toBe(0)
  })

  it('rejects unrelated schemas and preserves native fields', async () => {
    const sql = await initSqlJs({
      locateFile: () => resolve('node_modules/sql.js/dist/sql-wasm.wasm'),
    })
    const db = new sql.Database()
    try {
      const current = await newReleaseConfig()
      db.run(
        "CREATE TABLE meta_db_version(version TEXT); INSERT INTO meta_db_version VALUES ('foreign');",
      )
      const bytes = db.export()
      await expect(openConfig(bytes)).rejects.toThrow()
      const readColumns = async (snapshot: typeof current) =>
        (await getTable(snapshot, 'serv_sink', '', '', 1)).columns.map((c) => c.name)
      expect((await readColumns(current)).slice(-3)).toEqual([
        'pull_max_messages',
        'pull_max_bytes',
        'pull_max_wait_ms',
      ])
      for (const snapshot of [current]) {
        const copy = await editConfig(snapshot, {
          table: 'dev_farm',
          input: { id: 'shape_qa', name: 'Shape QA', enabled: '1' },
        })
        const reopened = await openConfig(copy.bytes)
        expect(await readColumns(reopened)).toEqual(await readColumns(snapshot))
        await validateForExport(reopened)
      }
      const altered = new sql.Database(current.bytes)
      altered.run('ALTER TABLE serv_sink ADD COLUMN unsupported_shape TEXT')
      await expect(openConfig(altered.export())).rejects.toThrow('结构与配置模板不一致')
      altered.close()
    } finally {
      db.close()
    }
  })

  it('opens native local files without fetching a preset', async () => {
    const fetcher = vi.fn()
    vi.stubGlobal('fetch', fetcher)
    expect((await newReleaseConfig()).version).toBe('wind-hub')
    expect((await openConfig(releaseFixtureBytes())).hash).toBe(releasePreset.original_db_sha256)
    expect(fetcher).not.toHaveBeenCalled()
  })
})
