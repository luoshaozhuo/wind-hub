import { expect, it } from 'vitest'
import { inventoryDays, inventoryForSite, summarizeInventory } from '../src/mocks/dataInventory'

it('balances device inventory, daily additions and data-layer totals in one fixture', () => {
  const data = summarizeInventory(inventoryForSite('demo-wind-farm', true))
  expect(data.inventory).toHaveLength(56)
  expect(data.assetDevices).toBe(55)
  expect(data.deviceTypes.reduce((count, row) => count + row.count, 0)).toBe(data.assetDevices)
  for (const rows of [data.inventory, data.daily, data.dataTypes])
    for (const key of ['records', 'bytes'] as const)
      expect(rows.reduce((sum, row) => sum + row[key], 0)).toBe(data.totals[key])
  expect(data.latest).toEqual({
    records: data.daily[13]?.records,
    bytes: data.daily[13]?.bytes,
  })
  expect(data.start).toBe(inventoryDays[0])
  expect(data.end).toBe(inventoryDays[13])
  expect(data.inventory.find((row) => row.id === 'pcs-08')).toMatchObject({
    bytes: 0,
    records: 0,
    fields: 0,
    start: null,
    end: null,
  })
})

it('does not use the sample inventory for an empty or unseeded site', () => {
  expect(inventoryForSite('', true)).toEqual([])
  expect(inventoryForSite('new-farm', false)).toEqual([])
  expect(summarizeInventory([])).toMatchObject({
    totals: { records: 0, bytes: 0 },
    inventory: [],
    start: null,
    end: null,
  })
})
