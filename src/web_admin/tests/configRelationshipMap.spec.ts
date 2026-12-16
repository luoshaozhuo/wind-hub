import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { resolve } from 'node:path'
import { entities, entityStatus, modelGroupName } from '../src/native-config/configMap'
import {
  editConfig,
  getConfigCounts,
  getMembership,
  getOptions,
  getTable,
  newConfig,
  openConfig,
  type Edit,
} from '../src/native-config/database'

import { serveReleaseFixture } from './releaseFixture'

beforeEach(() => {
  serveReleaseFixture()
})
afterEach(() => vi.unstubAllGlobals())

vi.mock('sql.js/dist/sql-wasm.wasm?url', () => ({
  default: resolve(process.cwd(), 'node_modules/sql.js/dist/sql-wasm.wasm'),
}))

describe('configuration relationship map', () => {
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
      expect((await status('models')).state).toBe('empty')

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
      await write({ table: 'pt_point', input: point, child })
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
      await expect(
        editConfig(file, {
          table: 'pt_point',
          input: point,
          current: point,
          child: { ...child, address: '10' },
        }),
      ).rejects.toThrow()
      await write({
        table: 'pt_group',
        input: { group: 'collection' },
        members: [['same_identifier', 'set_b']],
      })
      const saved = await openConfig(file.bytes)
      expect(
        (await getMembership(saved, 'pt_group', { group: 'collection' }, true)).selected,
      ).toEqual(['["same_identifier","set_b"]'])
    },
  )
})
