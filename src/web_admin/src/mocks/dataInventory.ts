import { devicesSeed, deviceTypesSeed, modelOf, pointsOfTable } from './data'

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

const layers = [
  { id: 'raw', name: '原始层', bytes: 158, coverage: 100 },
  { id: 'protocol', name: '协议层', bytes: 116, coverage: 90 },
  { id: 'business', name: '业务层', bytes: 92, coverage: 78 },
] as const
type Layer = (typeof layers)[number]['id']
type Amount = { records: number; bytes: number }
type DailyAsset = Amount & { date: string; layer: Layer }
type InventoryDevice = {
  id: string
  type: string
  typeName: string
  fields: number
  assets: DailyAsset[]
}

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

const zero = (): Amount => ({ records: 0, bytes: 0 })
function add(target: Amount, source: Amount) {
  target.records += source.records
  target.bytes += source.bytes
}

export function summarizeInventory(devices: readonly InventoryDevice[]) {
  const totals = zero()
  const days = new Map<string, Amount>()
  const dataTypes = new Map<Layer, Amount>()
  const deviceTypes = new Map<string, { label: string; count: number }>()
  let assetDevices = 0
  const inventory = devices.map(({ assets, ...device }) => {
    const amount = zero()
    let start: string | null = null
    let end: string | null = null
    for (const row of assets) {
      if (row.records <= 0) continue
      add(amount, row)
      add(totals, row)
      const day = days.get(row.date) ?? zero()
      add(day, row)
      days.set(row.date, day)
      const layer = dataTypes.get(row.layer) ?? zero()
      add(layer, row)
      dataTypes.set(row.layer, layer)
      if (!start || row.date < start) start = row.date
      if (!end || row.date > end) end = row.date
    }
    if (amount.records) {
      assetDevices++
      const type = deviceTypes.get(device.type) ?? { label: device.typeName, count: 0 }
      type.count++
      deviceTypes.set(device.type, type)
    }
    return { ...device, ...amount, start, end }
  })
  const dates = [...days.keys()].sort()
  const end = dates[dates.length - 1] ?? null
  return {
    totals,
    start: dates[0] ?? null,
    end,
    assetDevices,
    inventory,
    daily: inventoryDays.map((date) => ({ date, ...(days.get(date) ?? zero()) })),
    latest: end ? days.get(end)! : zero(),
    dataTypes: layers.map(({ id, name }) => ({ label: name, ...(dataTypes.get(id) ?? zero()) })),
    deviceTypes: [...deviceTypes.values()],
  }
}
