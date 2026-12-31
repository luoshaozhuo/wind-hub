import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { it, expect, vi } from 'vitest'
import {
  applyProjectChanges,
  projectChanges,
  editConfig,
  getTable,
  editPointBatch,
  openConfig,
  previewDatabase,
  validateForExport,
  appendFarm,
} from '../src/native-config/database'
import ddl from '../src/native-config/configuration.sql?raw'
vi.mock('sql.js/dist/sql-wasm.wasm?url', () => ({
  default: resolve('node_modules/sql.js/dist/sql-wasm.wasm'),
}))
it('原生配置库 预览模板和正式设计的全部 SQL 一致', () => {
  const design = readFileSync(
    resolve('../../docs/design/Configuration_Service_软件设计.md'),
    'utf8',
  )
  expect(ddl.trim()).toBe(
    [...design.matchAll(/^```sql\n([\s\S]*?)^```/gm)]
      .map((m) => m[1])
      .join('\n')
      .replace(/[ \t]+$/gm, '')
      .trim(),
  )
  expect(ddl).not.toContain('serv_commander_nats_urls_')
  expect(ddl).toContain('CREATE TRIGGER delivery_catalog_immutable')
  expect(ddl).toContain('CREATE TRIGGER delivery_catalog_retain')
  for (const [kind, count] of [
    ['TABLE', 61],
    ['VIEW', 30],
    ['TRIGGER', 64],
  ] as const)
    expect(ddl.match(new RegExp('CREATE ' + kind + ' ', 'gi'))).toHaveLength(count)
})
it('从只读部署副本构造 原生配置库 并重新打开、检查引用和复制风场', async () => {
  const path = resolve('../../deploy/windhub_configuration.sqlite3')
  const seed = await openConfig(Uint8Array.from(readFileSync(path)))
  const db = await previewDatabase(seed)
  expect(db.version).toBe('wind-hub')
  expect(db.farms).toEqual(seed.farms)
  await validateForExport(db)
  const copy = await appendFarm(db, 'simulation', 'copy', '测试场', 'current')
  expect(copy.farms).toHaveLength(2)
  await validateForExport(copy)
  expect(Buffer.from(seed.bytes).equals(readFileSync(path))).toBe(true)
}, 20000)
it('工作库变更按复合业务键回放，字段篡改或批次中任一错误均不改变旧库', async () => {
  const db = await previewDatabase(
    await openConfig(
      Uint8Array.from(readFileSync(resolve('../../deploy/windhub_configuration.sqlite3'))),
    ),
  )
  const added = await editConfig(db, {
    table: 'pt_group',
    input: { group: 'qa_new', description: '试验' },
  })
  const points = (await getTable(added, 'pt_point', '', '', 1, 2)).data
  const local = await editPointBatch(
    added,
    points.map((p) => [String(p.name), String(p.set_id)]),
    { groups: { mode: 'add', values: ['qa_new'] } },
  )
  const changes = await projectChanges(db, local)
  expect(changes.map((c) => c.kind)).toEqual(['pt_group', 'pt_point_group', 'pt_point_group'])
  const next = await applyProjectChanges(db, changes)
  expect(await projectChanges(local, next)).toEqual([])
  const patch = await applyProjectChanges(next, [
    {
      action: 'update',
      kind: 'pt_group',
      key: { group: 'qa_new' },
      values: { description: '新描述' },
    },
  ])
  expect((await projectChanges(next, patch))[0]?.values).toEqual({ description: '新描述' })
  const rollback = await projectChanges(next, db)
  expect(await projectChanges(db, await applyProjectChanges(next, rollback))).toEqual([])
  await expect(
    applyProjectChanges(db, [
      ...changes,
      { action: 'update', kind: 'pt_group', key: { group: 'qa_new' }, values: { unknown: 42 } },
    ]),
  ).rejects.toThrow('第 4 项')
  await expect(
    applyProjectChanges(db, [
      { action: 'create', kind: 'dev_farm', key: { id: 'bad' }, values: { name: 'bad' } },
    ]),
  ).rejects.toThrow('专用入口')
  await expect(
    applyProjectChanges(db, [{ action: 'delete', kind: 'pt_point', key: { name: 'a' } }]),
  ).rejects.toThrow('完整业务键')
  expect(await projectChanges(db, local)).toEqual(changes)
}, 20000)

it('字典和资源按版本与范围分页，跨类别和跨过滤游标失效', async () => {
  const { getResponse } = await import('msw')
  const { createPinia, setActivePinia } = await import('pinia')
  setActivePinia(createPinia())
  const { rowHandlers } = await import('../src/mocks/projectRows')
  const db = await previewDatabase(
    await openConfig(
      Uint8Array.from(readFileSync(resolve('../../deploy/windhub_configuration.sqlite3'))),
    ),
  )
  const handlers = rowHandlers(async () => db)
  const read = async (path: string, extra = '') =>
    (await getResponse(
      handlers,
      new Request(
        'http://mock/api/project/' +
          path +
          '?farm_id=simulation&page_size=2&base_digest=' +
          db.hash +
          extra,
      ),
    ))!
  const path = 'resources/pt_point'
  const page = await (await read(path)).json()
  expect(page.items).toHaveLength(2)
  const cursor = '&cursor=' + page.next_cursor
  const next = await (await read(path, cursor)).json()
  expect(next.items).toHaveLength(2)
  expect(next.items).not.toEqual(page.items)
  expect((await read(path, cursor + '&search=xxx')).status).toBe(409)
  expect((await read('dictionary/meta_unit', cursor)).status).toBe(409)
  expect((await read('dictionary/meta_unit')).status).toBe(200)
  expect((await read('resources/meta_unit')).status).toBe(400)
})
