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
  plan_digest?: string
  servers?: ServerObservation[]
  suggestion?: { hostname: string; address: string }
  plan: import('../domain/deploymentPlan').DeploymentPlan
  compose: Compose
  images: string[]
  checks: Record<
    string,
    {
      ping: boolean | null
      ssh: boolean | null
      engine: 'ready' | 'missing' | 'unavailable' | 'unchecked'
      status: HostStatus
    }
  >
}
export const deployment = (farm: string, signal?: AbortSignal) =>
  resource<DeploymentSnapshot>(`deployment?farm_id=${encodeURIComponent(farm)}`, undefined, signal)
function requireDigest(snapshot?: DeploymentSnapshot) {
  if (!snapshot?.plan_digest) throw Error('缺少部署计划版本，请刷新。')
  return snapshot.plan_digest
}
export const updateDeployment = (
  farm_id: string,
  expected: DeploymentSnapshot | undefined,
  plan: Compose,
) =>
  resource<DeploymentSnapshot>('deployment/plans', {
    farm_id,
    plan_digest: requireDigest(expected),
    plan,
  })
type Target =
  | { address: string; id: string }
  | { hostname: string; address: string; role: string; instance?: string }
export async function deploymentAction(
  farm_id: string,
  expected: DeploymentSnapshot | undefined,
  action: import('../domain/overview').Lifecycle,
  target: Target,
) {
  const plan_digest = requireDigest(expected)
  const result = await resource<{
    farm_id: string
    action: string
    items: { state: string; id: string }[]
  }>('deployment/actions', { farm_id, plan_digest, action, targets: [target] })
  if (
    result.farm_id !== farm_id ||
    result.action !== action ||
    result.items?.length !== 1 ||
    result.items[0]?.state !== 'completed' ||
    result.items[0].id !== ('id' in target ? target.id : (target.instance ?? target.role))
  )
    throw Error('部署回执未确认，请刷新实际状态。')
}

type ModuleStatus = {
  id: string
  module: string
  host: string
  runtime?: string
  loaded: string
  status: string
}
export type Publication = {
  farm_id: string
  base_digest: string
  publication_id?: string
  rollback_digest?: string
  service: { ready: boolean; reason: string }
  pushedId?: string
  notifiedId?: string
  configs: ModuleStatus[]
  targets: (ModuleStatus & { ready: boolean; matches: boolean })[]
}
