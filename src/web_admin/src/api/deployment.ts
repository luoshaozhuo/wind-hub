import { resource } from './resource'
import type { Overview } from '../domain/overview'
import type { Compose, HostStatus } from '../domain/composeDeployment'

export type ServerObservation = {
  id: string
  address: string
  managed: boolean
  ping: boolean | null
  services: {
    id: string
    kind: import('../native-config/inventory').Kind
    port: number
    managed: boolean
    host: string
    tcp: boolean | null
  }[]
}
export type DeploymentSnapshot = Overview & {
  servers?: ServerObservation[]
  suggestion?: { hostname: string; address: string }
  plan: import('../domain/deploymentPlan').DeploymentPlan
  compose: Compose
  images: string[]
  checks: Record<
    string,
    {
      ping: boolean
      ssh: boolean
      engine: 'ready' | 'missing' | 'unavailable' | 'unchecked'
      status: HostStatus
    }
  >
}
const endpoint = (farm: string) => 'admin/runtime/deployment?farm=' + encodeURIComponent(farm)
export const deployment = (farm: string, signal?: AbortSignal) =>
  resource<DeploymentSnapshot>(endpoint(farm), undefined, signal)
export const updateDeployment = (farm: string, expected: Compose, plan: Compose) =>
  resource<DeploymentSnapshot>(endpoint(farm), { expected, plan })

type ModuleStatus = {
  id: string
  module: string
  host: string
  runtime?: string
  loaded: string
  status: string
}
export type Publication = {
  service: { ready: boolean; reason: string }
  pushedId?: string
  notifiedId?: string
  configs: ModuleStatus[]
  targets: (ModuleStatus & { ready: boolean; matches: boolean })[]
}
