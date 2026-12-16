import { createHash } from 'node:crypto'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { expect, it, vi } from 'vitest'
import {
  getConfigCounts,
  getTable,
  newReleaseConfig,
  openConfig,
  validateForExport,
} from '../src/native-config/database'
import { serveReleaseFixture } from './releaseFixture'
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
