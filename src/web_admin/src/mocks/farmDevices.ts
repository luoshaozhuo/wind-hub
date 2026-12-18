import { nativeDraft } from '../native-config/store'
import { openDatabase } from '../native-config/configDraft'
import type { MockDevice } from './data'
import { addedPreviewDevices, previewFarmExists } from './farmCatalog'
import { mockState } from './state'

export function configuredMockFarm(siteId: unknown): siteId is string {
  return (
    typeof siteId === 'string' &&
    (nativeDraft.value?.farms.some((f) => f.id === siteId) ||
      openDatabase()?.farms?.some((f) => f.id === siteId) ||
      previewFarmExists(siteId, mockState.settings.site_id))
  )
}

export function farmDeviceEntries(siteId: string) {
  if (!configuredMockFarm(siteId)) return []
  return [
    ...(siteId === mockState.settings.site_id
      ? mockState.devices.map((device) => ({ id: device.device_id, device }))
      : []),
    ...addedPreviewDevices(siteId).map(({ device_id, port, ...device }) => ({
      id: device_id,
      // Isolate simulation samples/command overrides even if two farms share a device ID.
      device: { ...device, device_id: `farm:${siteId}:${device_id}`, port: port ?? null },
    })),
  ]
}

export function findFarmDevice(siteId: string, deviceId: string): MockDevice | undefined {
  return farmDeviceEntries(siteId).find(({ id }) => id === deviceId)?.device
}
