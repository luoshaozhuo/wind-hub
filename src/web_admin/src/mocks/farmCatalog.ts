import { shallowRef } from 'vue'
import type { WindFarmOption } from '../domain/projectConfig'
import type { DeviceInst } from '../domain/types'

const key = 'wind-hub.mock.farm-catalog.v1'
type AddedDevice = Omit<DeviceInst, 'online'>
type Catalog = {
  farms: WindFarmOption[]
  activeId: string
  devices: Record<string, AddedDevice[]>
  edits?: Record<string, Record<string, AddedDevice | null>>
}
function load(): Catalog {
  try {
    const saved = JSON.parse(localStorage.getItem(key) ?? 'null') as Catalog | null
    if (saved && Array.isArray(saved.farms) && typeof saved.activeId === 'string' && saved.devices)
      return saved
  } catch {
    // Browser storage can be disabled.
  }
  return { farms: [], activeId: '', devices: {} }
}
const catalog = shallowRef(load())
function update(next: Catalog) {
  catalog.value = next
  try {
    localStorage.setItem(key, JSON.stringify(next))
  } catch {
    // The preview remains usable without persistence.
  }
}

export const normalizePreviewId = (input: string) => input.trim().toLowerCase()
export const validPreviewId = (id: string) => /^[a-z0-9][a-z0-9._-]{0,63}$/.test(id)

export function previewFarms(base: WindFarmOption | null): WindFarmOption[] {
  return [...(base ? [base] : []), ...catalog.value.farms.filter((farm) => farm.id !== base?.id)]
}
export function previewFarmExists(id: unknown, baseId: unknown): id is string {
  return (
    typeof id === 'string' &&
    Boolean(id) &&
    (id === baseId || catalog.value.farms.some((farm) => farm.id === id))
  )
}
export function selectedPreviewFarm() {
  return catalog.value.activeId
}
export function selectPreviewFarm(id: string) {
  if (id !== catalog.value.activeId) update({ ...catalog.value, activeId: id })
}
export function addPreviewFarm(farm: WindFarmOption, baseId: string) {
  if (!validPreviewId(farm.id) || !farm.name.trim()) throw new Error('请填写有效的风场 ID 和名称。')
  if (previewFarmExists(farm.id, baseId)) throw new Error('风场 ID 已存在。')
  update({ ...catalog.value, farms: [...catalog.value.farms, farm], activeId: farm.id })
}
export function addedPreviewDevices(siteId: string): AddedDevice[] {
  return Object.prototype.hasOwnProperty.call(catalog.value.devices, siteId)
    ? catalog.value.devices[siteId]
    : []
}
export function addPreviewDevice(siteId: string, device: AddedDevice, baseDevices: DeviceInst[]) {
  if (!validPreviewId(device.device_id)) throw new Error('请填写有效的设备编号。')
  if (
    [...baseDevices, ...addedPreviewDevices(siteId)].some(
      (existing) => normalizePreviewId(existing.device_id) === device.device_id,
    )
  )
    throw new Error('当前风场已有相同设备编号。')
  update({
    ...catalog.value,
    devices: { ...catalog.value.devices, [siteId]: [...addedPreviewDevices(siteId), device] },
  })
}
export function previewDevices(siteId: string, baseId: string, base: DeviceInst[]): DeviceInst[] {
  if (!previewFarmExists(siteId, baseId)) return []
  const edits = catalog.value.edits?.[siteId] ?? {}
  return [
    ...(siteId === baseId ? base : []),
    ...addedPreviewDevices(siteId).map((device) => ({ ...device, online: false })),
  ].flatMap((device) => {
    if (!Object.prototype.hasOwnProperty.call(edits, device.device_id)) return [device]
    const next = edits[device.device_id]
    return next ? [{ ...next, online: false }] : []
  })
}

export function changePreviewDevice(
  siteId: string,
  baseId: string,
  base: DeviceInst[],
  id: string,
  value: AddedDevice | null,
) {
  if (!previewDevices(siteId, baseId, base).some((d) => d.device_id === id))
    throw Error('实例不存在。')
  if (value && value.device_id !== id) throw Error('实例编号不能修改。')
  const edits = catalog.value.edits ?? {}
  update({ ...catalog.value, edits: { ...edits, [siteId]: { ...edits[siteId], [id]: value } } })
}
