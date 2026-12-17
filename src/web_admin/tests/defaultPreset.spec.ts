import { createHash } from 'node:crypto'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { expect, it, vi } from 'vitest'
import {
  editConfig,
  getConfigCounts,
  getTable,
  newReleaseConfig,
  openConfig,
  validateForExport,
} from '../src/native-config/database'
import { serveReleaseFixture } from './releaseFixture'
import { loadStartupDatabase } from '../src/native-config/startupDatabase'
import metadata from '../release-baseline/default_db.manifest.json'

vi.mock('sql.js/dist/sql-wasm.wasm?url', () => ({
  default: resolve(process.cwd(), 'node_modules/sql.js/dist/sql-wasm.wasm'),
}))

it('ships a valid optional demo library and keeps the mandatory blank baseline separate', async () => {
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
  serveReleaseFixture()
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

it('opens the first available farm in the shipped preset on a clean start', async () => {
  const bytes = Uint8Array.from(readFileSync(resolve('release-baseline/default_db.sqlite3')))
  const fetcher = vi.fn(async () => new Response(bytes))
  vi.stubGlobal('fetch', fetcher)
  try {
    const initial = await loadStartupDatabase(() => false, true)
    expect(initial?.farms[0]?.id).toBe(metadata.farm_id)
    expect(fetcher).toHaveBeenCalledWith(
      expect.stringContaining('config-presets/working_db.sqlite3'),
    )
  } finally {
    vi.unstubAllGlobals()
  }
})

it('opens the original library with an empty farm list when the release has no preset', async () => {
  const fetcher = serveReleaseFixture()
  try {
    const initial = await loadStartupDatabase(() => false, false)
    expect(initial?.farms).toEqual([])
    expect(initial?.hash).toBe(metadata.base_sha256)
    expect(fetcher).toHaveBeenCalledTimes(1)
  } finally {
    vi.unstubAllGlobals()
  }
})

it('does not fetch or replace an already-open library, including an import during startup', async () => {
  const fetcher = serveReleaseFixture()
  try {
    expect(await loadStartupDatabase(() => true, false)).toBeUndefined()
    expect(fetcher).not.toHaveBeenCalled()
    const opened = vi.fn().mockReturnValueOnce(false).mockReturnValue(true)
    expect(await loadStartupDatabase(opened, false)).toBeUndefined()
    expect(fetcher).toHaveBeenCalledTimes(1)
  } finally {
    vi.unstubAllGlobals()
  }
})

it('reports a damaged included preset rather than silently creating a blank library', async () => {
  const fetcher = vi.fn(async () => new Response(new Uint8Array(10)))
  vi.stubGlobal('fetch', fetcher)
  try {
    await expect(loadStartupDatabase(() => false, true)).rejects.toThrow('工作 DB 校验失败')
    expect(fetcher).toHaveBeenCalledTimes(1)
  } finally {
    vi.unstubAllGlobals()
  }
})

it('edits only the initialized working copy while original_db remains immutable', async () => {
  serveReleaseFixture()
  try {
    const working = (await loadStartupDatabase(() => false, false))!
    const edited = await editConfig(working, {
      table: 'dev_farm',
      input: { id: 'qa_working', name: 'QA working database', enabled: '1' },
    })
    expect(edited.hash).not.toBe(working.hash)
    expect(edited.farms[0]?.id).toBe('qa_working')
    expect(await loadStartupDatabase(() => true, false)).toBeUndefined()
    const pristine = (await loadStartupDatabase(() => false, false))!
    expect(pristine.hash).toBe(metadata.base_sha256)
    expect(pristine.farms).toEqual([])
    expect(pristine.bytes).toEqual(working.bytes)
  } finally {
    vi.unstubAllGlobals()
  }
})
