export const layers = [
  { id: 'raw', name: '原始层', bytes: 158, coverage: 100 },
  { id: 'protocol', name: '协议层', bytes: 116, coverage: 90 },
  { id: 'business', name: '业务层', bytes: 92, coverage: 78 },
] as const
type Layer = (typeof layers)[number]['id']
type Amount = { records: number; bytes: number }
export type DailyAsset = Amount & { date: string; layer: Layer }
export type InventoryDevice = {
  id: string
  type: string
  typeName: string
  fields: number
  assets: DailyAsset[]
}

const zero = (): Amount => ({ records: 0, bytes: 0 })
function add(target: Amount, source: Amount) {
  target.records += source.records
  target.bytes += source.bytes
}

export function summarizeInventory(
  devices: readonly InventoryDevice[],
  inventoryDays: readonly string[],
) {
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
