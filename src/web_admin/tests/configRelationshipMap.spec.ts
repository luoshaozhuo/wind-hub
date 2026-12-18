import { afterEach, describe, expect, it, vi } from 'vitest'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import {
  entities,
  entityBadge,
  entityStatus,
  links,
  modelGroupName,
} from '../src/native-config/configMap'
import {
  editConfig,
  editPointBatch,
  getConfigCounts,
  getMembership,
  getPointGroups,
  getTableFacets,
  getUnitSymbols,
  getOptions,
  getTable,
  openConfig,
  type Edit,
} from '../src/native-config/database'

import { graphDictionaryFields } from '../src/native-config/catalog'
import { readGraphDictionary, related } from '../src/native-config/database'
import { releaseFixtureBytes, newConfig, newReleaseConfig } from './releaseFixture'

afterEach(() => vi.unstubAllGlobals())

vi.mock('sql.js/dist/sql-wasm.wasm?url', () => ({
  default: resolve(process.cwd(), 'node_modules/sql.js/dist/sql-wasm.wasm'),
}))

describe('configuration relationship map', () => {
  it('pages through the complete shared catalog from a copy of the deployment DB', async () => {
    const bytes = Uint8Array.from(
      readFileSync(resolve(process.cwd(), '../../deploy/windhub_configuration.sqlite3')),
    )
    const file = await openConfig(bytes)
    const expected = {
      meta_datatype: 13,
      meta_protocol: 3,
      meta_protocol_datatype: 23,
      meta_iec104_type: 21,
      meta_iec104_cot: 39,
      meta_quantity: 80,
      meta_unit: 269,
      pt_business_point: 449,
      pt_set: 11,
      pt_point: 288,
      pt_group: 13,
      pt_table: 10,
      pt_member: 542,
      pt_point_group: 515,
      pt_point_ext_ads: 123,
      pt_point_ext_modbus: 161,
      pt_point_ext_iec104: 4,
    }
    const tables = Object.keys(expected) as (keyof typeof expected)[]
    expect(entities.find((node) => node.id === 'standards')?.tables).toContain('meta_protocol')
    expect(await getConfigCounts(file, tables, 'farm-a')).toEqual(expected)
    for (const table of tables) {
      const seen = new Set<string>()
      for (let page = 1; page <= Math.ceil(expected[table] / 100); page++) {
        const result = await getTable(file, table, 'simulation', '', page, 100)
        expect(result.total).toBe(expected[table])
        for (const row of result.data) seen.add(JSON.stringify(row))
      }
      expect(seen.size).toBe(expected[table])
    }
  })

  it('covers every configuration table in the release dictionary with exact field names', async () => {
    const file = await newConfig('2.1.0')
    const graph = await readGraphDictionary(releaseFixtureBytes())
    for (const [table, fields] of Object.entries(graphDictionaryFields)) {
      const result = await getTable(file, table as keyof typeof graphDictionaryFields, '', '', 1)
      expect([...fields].sort()).toEqual(result.columns.map((c) => c.name).sort())
    }
    expect(graph.meta_protocol?.map((row) => row.protocol)).toEqual(['ads', 'iec104', 'modbus'])
    expect(graph.meta_datatype).toHaveLength(13)
    expect(graph.meta_protocol_datatype).toHaveLength(23)
    expect(graph.meta_iec104_type).toHaveLength(21)
    expect(graph.meta_iec104_cot).toHaveLength(39)
    expect(graph.meta_quantity).toHaveLength(80)
    expect(graph.meta_unit).toHaveLength(269)
    expect(graph.pt_business_point).toHaveLength(449)
    expect(graph.meta_iec104_type?.[0]).toMatchObject({ code: 1, name: 'M_SP_NA_1' })
    expect(graph.meta_iec104_cot?.[0]).toMatchObject({ code: 1, name: 'periodic' })
    expect(graph.meta_protocol_datatype?.[0]).toMatchObject({
      protocol: expect.any(String),
      raw_dtype: expect.any(String),
      size: expect.any(Number),
      description: expect.any(String),
    })
    const first = await getTable(file, 'meta_iec104_type', '', '', 1, 12)
    const second = await getTable(file, 'meta_iec104_type', '', '', 2, 12)
    expect(first.data).toHaveLength(12)
    expect(second.data).toHaveLength(9)
    expect(first.data.map((r) => r.code)).toEqual(
      graph.meta_iec104_type?.slice(0, 12).map((r) => r.code),
    )
    const bytes = releaseFixtureBytes()
    const saved = bytes.slice()
    await readGraphDictionary(bytes)
    expect(bytes).toEqual(saved)
    const child = await related(file, 'inst_sink', { target_type: 'gateway' }, false)
    expect(child?.columns.find((c) => c.name === 'gateway_id')?.reference).toEqual([
      'task_gateway',
      'id',
    ])
  })

  it('requires only key tables for dependency hints, not unrelated IEC dictionaries', () => {
    const status = (id: string, totals: Record<string, number>) =>
      entityStatus(
        entities.find((entry) => entry.id === id)!,
        totals,
      )
    expect(
      status('business', { meta_datatype: 1, meta_quantity: 1, meta_unit: 1 }).missing,
    ).toEqual([])
    expect(
      status('points', {
        meta_datatype: 1,
        meta_unit: 1,
        meta_quantity: 1,
        pt_group: 1,
        pt_business_point: 1,
        pt_set: 1,
      }).missing,
    ).toEqual(['standards'])
    expect(
      status('points', {
        meta_datatype: 1,
        meta_unit: 1,
        meta_quantity: 1,
        pt_business_point: 1,
        pt_set: 1,
        meta_protocol_datatype: 1,
        pt_group: 1,
      }).missing,
    ).toEqual([])
    expect(status('tables', {}).missing).toEqual(['points'])
    expect(status('pointGroups', {}).missing).toEqual([])
    expect(status('devices', { dev_model: 1 }).missing).toEqual(['models', 'groups'])
  })

  it('distinguishes available built-in dictionaries, writable empty nodes and compatibility read-only nodes', () => {
    const pick = (id: string) => entities.find((node) => node.id === id)!
    const normal = {
      native: true,
      loading: false,
      builtInReference: false,
      compatibleReadOnly: false,
    }
    const units = pick('units')
    const copied = entityStatus(units, { meta_quantity: 80, meta_unit: 269 })
    const blank = entityStatus(units, {})
    expect(entityBadge(units, copied, normal)).toBe('builtin')
    expect(entityBadge(units, blank, normal)).toBe('blocked')
    expect(
      entityBadge(
        pick('quantities'),
        entityStatus(pick('quantities'), { meta_quantity: 80 }),
        normal,
      ),
    ).toBe('builtin')
    expect(
      entityBadge(units, blank, {
        ...normal,
        native: false,
        builtInReference: true,
        compatibleReadOnly: true,
      }),
    ).toBe('builtin')
    expect(blank.count).toBe(0)
    expect(entityBadge(units, blank, { ...normal, native: false, compatibleReadOnly: true })).toBe(
      'readonly',
    )
    const standards = pick('standards')
    expect(entityBadge(standards, entityStatus(standards, { meta_datatype: 13 }), normal)).toBe(
      'builtin',
    )
    const model = pick('models')
    expect(entityBadge(model, entityStatus(model, {}), normal)).toBe('blocked')
  })

  it('gates the real release baseline and prevents existing downstream rows from bypassing prerequisites', async () => {
    const file = await newReleaseConfig()
    expect(file.version).toBe('2.1.0')
    expect(file.farms).toEqual([])
    expect((await getUnitSymbols(file)).kilowatt).toBe('kW')
    const totals = await getConfigCounts(
      file,
      entities.flatMap((node) => node.tables),
      '',
    )
    const status = (id: string) =>
      entityStatus(
        entities.find((node) => node.id === id)!,
        totals,
      )
    expect(status('units').count).toBe(269)
    expect(status('quantities').count).toBe(80)
    expect(status('business').count).toBe(449)
    expect(status('sets').state).toBe('empty')
    expect(status('points')).toMatchObject({ state: 'blocked', missing: ['sets', 'pointGroups'] })
    expect(status('tables')).toMatchObject({ state: 'blocked', missing: ['points'] })
    totals.pt_table = 1
    totals.dev_model = 1
    totals.dev_group = 1
    expect(status('tables')).toMatchObject({ state: 'blocked', count: 1 })
    expect(status('models')).toMatchObject({ state: 'blocked', missing: ['tables'] })
    expect(status('devices')).toMatchObject({ state: 'blocked', missing: ['models'] })
    expect(status('servers')).toMatchObject({ state: 'empty', missing: [] })
    totals.pt_set = 1
    expect(status('points').state).toBe('blocked')
    totals.pt_group = 1
    expect(status('points').state).toBe('empty')
    expect(status('tables').state).toBe('blocked')
    totals.pt_point = 1
    expect(status('points').state).toBe('ready')
    expect(status('tables').state).toBe('ready')
    expect(status('models').state).toBe('ready')
    expect(status('devices').state).toBe('empty')
    expect(status('pointGroups').state).toBe('ready')
  })

  it('requires servers before infrastructure and makes groups upstream of points', () => {
    expect(entities).toHaveLength(13)
    const infra = entities.find((e) => e.id === 'infrastructure')!
    expect(entityStatus(infra, {}).missing).toEqual(['servers'])
    expect(entityStatus(infra, { deploymentServers: 1, infrastructureCount: 2 }).count).toBe(2)
    expect(entities.some((node) => ['brokers', 'outputs'].includes(node.id))).toBe(false)
    const servers = entities.find((node) => node.id === 'servers')!
    expect(servers.tables).toEqual([])
    expect(entityStatus(servers, { deploymentServers: 2 })).toEqual({
      count: 2,
      state: 'ready',
      missing: [],
    })
    expect(links).toContainEqual({ from: 'pointGroups', to: 'points' })
    expect(links).toContainEqual({ from: 'quantities', to: 'units' })
    expect(links).not.toContainEqual({ from: 'units', to: 'quantities' })
    const index = new Map(entities.map((node) => [node.id, node]))
    const connected = new Set(links.flatMap(({ from, to }) => [from, to]))
    expect([...connected].sort()).toEqual(entities.map((node) => node.id).sort())
    for (const edge of links)
      expect(index.get(edge.to)?.needs?.[edge.from]?.length).toBeGreaterThan(0)
  })

  it('filters and numerically sorts across the entire protocol table before paginating', async () => {
    const file = await newReleaseConfig()
    const facets = await getTableFacets(file, 'meta_protocol_datatype', '', ['protocol'])
    expect(facets.protocol).toContain('modbus')
    const args = {
      filters: { protocol: ['ads'] },
      sort: { prop: 'size', order: 'descending' as const },
    }
    const first = await getTable(file, 'meta_protocol_datatype', '', '', 1, 2, args)
    const second = await getTable(file, 'meta_protocol_datatype', '', '', 2, 2, args)
    expect(first.total).toBe(15)
    expect(second.total).toBe(first.total)
    expect([...first.data, ...second.data].map((row) => row.protocol)).toEqual(Array(4).fill('ads'))
    expect([...first.data, ...second.data].map((row) => row.size)).toEqual([8, 8, 8, 8])
  })

  it.each(['1.0.0', '2.1.0'] as const)(
    'builds relationships in valid native %s SQLite',
    async (version) => {
      let file = await newConfig(version)
      const write = async (edit: Edit) => {
        file = await editConfig(file, edit)
      }
      await write({
        table: 'dev_farm',
        input: { id: 'wind_farm_a', name: 'New same-ID site', enabled: '1' },
      })
      await write({ table: 'dev_farm', input: { id: 'other', name: 'Other', enabled: '1' } })
      const status = async (id: string, farm = 'wind_farm_a') =>
        entityStatus(
          entities.find((e) => e.id === id)!,
          await getConfigCounts(
            file,
            entities.flatMap((n) => n.tables),
            farm,
          ),
        )
      expect((await status('standards')).state).toBe('ready')
      expect((await status('models')).missing).toEqual(['tables'])
      expect((await status('devices')).count).toBe(0)

      const input = { name: 'named_table', protocol: 'modbus', description: '' }
      await write({ table: 'pt_table', input, members: [] })
      expect((await status('models')).state).toBe('blocked')

      await write({
        table: 'dev_group',
        input: { group: modelGroupName('same'), farm_id: 'other', description: 'keep other' },
      })
      await write({
        table: 'dev_group',
        input: {
          group: modelGroupName('same'),
          farm_id: 'wind_farm_a',
          description: 'keep current',
        },
      })
      await write({
        table: 'dev_model',
        input: { id: 'same', name: 'Model Same', device_type: 'pv', point_table_name: input.name },
        modelFarm: 'wind_farm_a',
      })
      await write({
        table: 'dev_model',
        input: { id: 'battery', name: 'Battery', device_type: 'pcs', point_table_name: input.name },
        modelFarm: 'wind_farm_a',
      })
      expect((await status('models')).count).toBe(2)
      expect((await status('groups')).count).toBe(2)
      expect((await status('groups', 'other')).count).toBe(1)
      expect(
        (await getTable(file, 'dev_group', 'wind_farm_a', 'same', 1)).data[0]?.description,
      ).toBe('keep current')
      expect(
        (await getOptions(file, [['dev_group', 'group']], 'other'))['dev_group.group'],
      ).not.toContain(modelGroupName('battery'))

      const unit = String((await getTable(file, 'meta_unit', '', '', 1)).data[0]?.unit)
      await write({
        table: 'pt_business_point',
        input: { name: 'reading_a', unit, dtype: 'float32' },
      })
      await write({
        table: 'pt_business_point',
        input: { name: 'reading_b', unit, dtype: 'float32' },
      })
      const child = { register_type: 'input', address: '0', count: '2', slave_id: '1' }
      const point = {
        name: 'same_identifier',
        set_id: 'set_a',
        protocol: 'modbus',
        raw_dtype: 'float32',
        business_point_name: 'reading_a',
        raw_unit: unit,
        scale: '1',
        offset: '0',
      }
      await write({ table: 'pt_set', input: { id: 'set_a', name: 'A' } })
      await write({ table: 'pt_set', input: { id: 'set_b', name: 'B' } })
      await write({ table: 'pt_group', input: { group: 'qa_primary' } })
      await write({ table: 'pt_group', input: { group: 'qa_other' } })
      await write({
        table: 'pt_point',
        input: point,
        child,
        pointGroups: ['qa_primary', 'qa_other'],
      })
      expect((await getPointGroups(file, point)).selected).toEqual(['qa_other', 'qa_primary'])
      await write({
        table: 'pt_point',
        input: point,
        current: point,
        child,
        pointGroups: ['qa_primary'],
      })
      expect((await getPointGroups(file, point)).selected).toEqual(['qa_primary'])

      await write({
        table: 'pt_point',
        input: { ...point, set_id: 'set_b', business_point_name: 'reading_b' },
        child: { ...child, address: '4' },
      })
      expect(
        (await getMembership(file, 'pt_table', input, true)).options.map((x) => x.label),
      ).toEqual(['same_identifier · A (set_a)', 'same_identifier · B (set_b)'])
      const original = file
      await write({ table: 'pt_point', input: point, current: point, child })
      expect(file).toBe(original)
      await write({
        table: 'pt_point',
        input: point,
        current: point,
        child: { ...child, address: '8' },
      })
      expect(file.hash).not.toBe(original.hash)
      await write({
        table: 'pt_table',
        input,
        current: input,
        members: [['same_identifier', 'set_a']],
      })
      expect((await getMembership(file, 'pt_table', input, true)).selected).toEqual([
        '["same_identifier","set_a"]',
      ])
      await write({
        table: 'pt_point',
        input: point,
        current: point,
        child: { ...child, address: '10' },
      })
      expect((await related(file, 'pt_point', point, true))?.previous?.address).toBe(10)
      expect((await getMembership(file, 'pt_table', input, true)).selected).toEqual([
        '["same_identifier","set_a"]',
      ])
      await write({
        table: 'pt_group',
        input: { group: 'collection' },
        members: [['same_identifier', 'set_b']],
      })
      const saved = await openConfig(file.bytes)
      expect(
        (await getMembership(saved, 'pt_group', { group: 'collection' }, true)).selected,
      ).toEqual(['["same_identifier","set_b"]'])

      await write({ table: 'pt_set', input: { id: 'set_c', name: 'C' } })
      const second = { ...point, name: 'second_point', business_point_name: 'reading_b' }
      await write({
        table: 'pt_point',
        input: second,
        child: { ...child, address: '20' },
        pointGroups: ['qa_other'],
      })
      const prior = file
      const keyA: [string, string] = ['same_identifier', 'set_a']
      const keyB: [string, string] = ['second_point', 'set_a']
      const firstBytes = prior.bytes.slice()
      await expect(editPointBatch(prior, [keyB, keyA], { set: 'set_b' })).rejects.toThrow(
        '目标测点集已有同名测点',
      )
      expect(prior.bytes).toEqual(firstBytes)
      expect((await related(prior, 'pt_point', second, true))?.previous?.address).toBe(20)
      await expect(editPointBatch(prior, [keyA], { set: 'absent' })).rejects.toThrow(
        '目标测点集不存在',
      )
      await expect(
        editPointBatch(prior, [keyA], { groups: { mode: 'add', values: ['absent'] } }),
      ).rejects.toThrow('测点分组不存在')
      file = await editPointBatch(prior, [keyA, keyB, keyA], {
        set: 'set_c',
        groups: { mode: 'add', values: ['collection'] },
      })
      expect(
        (await related(file, 'pt_point', { ...point, set_id: 'set_c' }, true))?.previous?.address,
      ).toBe(10)
      expect(
        (await related(file, 'pt_point', { ...second, set_id: 'set_c' }, true))?.previous?.address,
      ).toBe(20)
      expect((await getMembership(file, 'pt_table', input, true)).selected).toEqual([
        '["same_identifier","set_c"]',
      ])
      expect((await getPointGroups(file, { ...point, set_id: 'set_c' })).selected).toEqual([
        'collection',
        'qa_primary',
      ])
      expect((await getPointGroups(file, { ...second, set_id: 'set_c' })).selected).toEqual([
        'collection',
        'qa_other',
      ])
      const moved: [string, string][] = [
        ['same_identifier', 'set_c'],
        ['second_point', 'set_c'],
      ]
      expect(
        await editPointBatch(file, moved, {
          set: 'set_c',
          groups: { mode: 'add', values: ['collection'] },
        }),
      ).toBe(file)
      file = await editPointBatch(file, moved, {
        groups: { mode: 'remove', values: ['collection'] },
      })
      expect((await getPointGroups(file, { ...point, set_id: 'set_c' })).selected).toEqual([
        'qa_primary',
      ])
      file = await editPointBatch(file, moved, {
        groups: { mode: 'replace', values: ['collection'] },
      })
      expect((await getPointGroups(file, { ...second, set_id: 'set_c' })).selected).toEqual([
        'collection',
      ])
      file = await editPointBatch(file, moved, { groups: { mode: 'replace', values: [] } })
      expect((await getPointGroups(file, { ...point, set_id: 'set_c' })).selected).toEqual([])
      expect((await getMembership(file, 'pt_table', input, true)).selected).toEqual([
        '["same_identifier","set_c"]',
      ])
      await openConfig(file.bytes)
    },
  )
})
