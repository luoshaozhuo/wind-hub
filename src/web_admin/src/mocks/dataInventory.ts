import { devicesSeed, deviceTypesSeed, modelOf, pointsOfTable } from './data'
import {
  layers,
  summarizeInventory as summarize,
  type InventoryDevice,
} from '../domain/dataInventory'

export const inventoryDays = [
  '2026-11-29',
  '2026-11-30',
  '2026-12-01',
  '2026-12-02',
  '2026-12-03',
  '2026-12-04',
  '2026-12-05',
  '2026-12-06',
  '2026-12-07',
  '2026-12-08',
  '2026-12-09',
  '2026-12-10',
  '2026-12-11',
  '2026-12-12',
] as const

const sample: InventoryDevice[] = devicesSeed.flatMap((device, index) => {
  const model = modelOf(device)
  if (!model) return []
  const fields = new Set(pointsOfTable(model.point_table).map(({ point_id }) => point_id)).size
  const first = index % 5 === 0 ? 4 : 0
  // Retired devices can retain historical records. A configured but never sampled device is not an asset.
  const last = device.device_id === 'pcs-08' ? -1 : index % 17 === 16 ? 10 : 13
  const assets = inventoryDays.flatMap((date, day) => {
    if (day < first || day > last) return []
    const total = (345 + 14 * day + ((index * 23 + day * 59) % 168)) * Math.max(1, fields)
    return layers.map(({ id: layer, bytes, coverage }) => {
      const records = Math.round((total * coverage) / 100)
      return { date, layer, records, bytes: records * bytes }
    })
  })
  return [
    {
      id: device.device_id,
      type: model.device_type,
      typeName: deviceTypesSeed[model.device_type]?.name ?? model.device_type,
      fields: assets.length ? fields : 0,
      assets,
    },
  ]
})

export function inventoryForSite(site: string, seeded: boolean) {
  return site && seeded ? sample : []
}

export function summarizeInventory(devices: readonly InventoryDevice[]) {
  return summarize(devices, inventoryDays)
}
