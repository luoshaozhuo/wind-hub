import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { it, expect, vi } from 'vitest'
import {
  openConfig,
  previewDatabase,
  validateForExport,
  appendFarm,
} from '../src/native-config/database'
import ddl from '../src/native-config/template-2.3.0.sql?raw'
vi.mock('sql.js/dist/sql-wasm.wasm?url', () => ({
  default: resolve('node_modules/sql.js/dist/sql-wasm.wasm'),
}))
it('2.3.0 预览模板和正式设计的全部 SQL 一致', () => {
  const design = readFileSync(
    resolve('../../docs/design/Configuration_Service_软件设计_v2_22.md'),
    'utf8',
  )
  expect(ddl.trim()).toBe(
    [...design.matchAll(/^```sql\n([\s\S]*?)^```/gm)]
      .map((m) => m[1])
      .join('\n')
      .replace(/[ \t]+$/gm, '')
      .trim(),
  )
  for (const [kind, count] of [
    ['TABLE', 59],
    ['VIEW', 30],
    ['TRIGGER', 60],
  ] as const)
    expect(ddl.match(new RegExp('CREATE ' + kind + ' ', 'gi'))).toHaveLength(count)
})
it('从只读部署副本构造 2.3.0 并重新打开、检查引用和复制风场', async () => {
  const path = resolve('../../deploy/windhub_configuration.sqlite3')
  const seed = await openConfig(Uint8Array.from(readFileSync(path)))
  const db = await previewDatabase(seed)
  expect(db.version).toBe('2.3.0')
  expect(db.farms).toEqual(seed.farms)
  await validateForExport(db)
  const copy = await appendFarm(db, 'simulation', 'copy', '测试场', 'current')
  expect(copy.farms).toHaveLength(2)
  await validateForExport(copy)
  expect(Buffer.from(seed.bytes).equals(readFileSync(path))).toBe(true)
}, 20000)
