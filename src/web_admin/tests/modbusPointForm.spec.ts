import { expect, it } from 'vitest'
import { emptyPointCatalog, validatePointEdit } from '../src/domain/pointCatalog'

const catalog = {
  ...emptyPointCatalog(),
  business: [{ id: 'power' }],
  units: [{ id: 'kw' }],
  rawTypes: [
    { protocol: 'modbus', id: 'float32' },
    { protocol: 'ads', id: 'float32' },
  ],
}
const row = {
  id: 'point',
  business: 'power',
  data_type: 'float32',
  unit: 'kw',
  scale: '0',
  offset: '0',
}
const register = { type: 'holding', address: '0' }

it('accepts zero values and keeps unknown untouched protocol data', () => {
  const oldAddress = '{"type":"holding","address":0,"unknown":true}'
  expect(validatePointEdit(row, undefined, 'modbus', catalog, register)).toBe(
    '{"type":"holding","address":0}',
  )
  expect(validatePointEdit(row, { ...row, address: oldAddress }, 'modbus', catalog, register)).toBe(
    oldAddress,
  )
})

it('rejects missing required Modbus fields on add and edit, including unchanged invalid addresses', () => {
  for (const field of ['business', 'data_type', 'unit', 'scale', 'offset']) {
    expect(() =>
      validatePointEdit({ ...row, [field]: ' ' }, undefined, 'modbus', catalog, register),
    ).toThrow()
  }
  const missingAddress = '{"type":"holding"}'
  expect(() =>
    validatePointEdit(row, { ...row, address: missingAddress }, 'modbus', catalog, {
      type: 'holding',
    }),
  ).toThrow('寄存器类型')
})

it('keeps unrelated protocol validation unchanged', () => {
  expect(
    validatePointEdit({ ...row, unit: '', scale: '', offset: '' }, undefined, 'ads', catalog, {
      symbol: 'MAIN.Power',
    }),
  ).toBe('{"symbol":"MAIN.Power"}')
})
