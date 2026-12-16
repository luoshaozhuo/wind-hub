import { resolve } from 'node:path'
import { afterEach, describe, expect, it, vi } from 'vitest'
import {
  editConfig,
  getConfigCounts,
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
      'pt_business_point',
      'inst_device',
      'inst_broker',
      'task_delivery',
    ] as const
    expect(await getConfigCounts(original, tables, '')).toEqual({
      meta_protocol: 3,
      meta_quantity: 80,
      meta_unit: 269,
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
