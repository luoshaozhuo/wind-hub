import { resource } from './resource'
export const kinds = {
  parameter: '工程参数',
  curve: '特性曲线',
  signal: '测点角色',
  state: '状态映射',
  quality: '质量判据',
  alarm: '告警与故障',
  operation: '操作与互锁',
  recording: '录波',
  resource: '逻辑资源',
  binding: '服务授权',
  basis: '评价依据',
  rule: '评价规则',
  evaluator: '评价服务',
  evaluation: '评价任务',
}
export type Kind = keyof typeof kinds
export type Policy = {
  id: string
  farm_id: string
  scope: 'farm' | 'model' | 'device'
  object_id: string
  kind: Kind
  name: string
  revision: number
  from_ms: number
  to_ms?: number
  enabled: boolean
  inputs: string[]
  spec: Record<string, unknown>
}
export type Evidence = {
  model: string
  table: string
  point: string
  direction: string
  unit: string
  purpose: string
  digest: string
  approved: boolean
}
export type Catalog = {
  base_digest: string
  farm_id: string
  items: Policy[]
  evidence: Record<string, Evidence>
  models: string[]
  devices: { id: string; model_id: string }[]
  points: string[]
  units: string[]
  infrastructure: string[]
}
export const identifiers = {
  basis: 'serv_evaluation_basis',
  rule: 'serv_evaluation_rule',
  evaluator: 'serv_energy_evaluator',
  evaluation: 'task_evaluation',
}
export function resourceKind(kind: Kind) {
  return Object.hasOwnProperty.call(identifiers, kind)
    ? identifiers[kind as keyof typeof identifiers]
    : 'serv_domain_policy'
}
export async function readPolicies(farm_id: string, base_digest: string, signal: AbortSignal) {
  const data = await resource<Catalog>(
    'project/resources/serv_domain_policy?' + new URLSearchParams({ farm_id, base_digest }),
    undefined,
    signal,
  )
  if (
    data.farm_id !== farm_id ||
    data.base_digest !== base_digest ||
    !Array.isArray(data.items) ||
    data.items.some((p) => p.farm_id !== farm_id || !Object.hasOwnProperty.call(kinds, p.kind))
  )
    throw Error('策略范围已变化。')
  return data
}
export async function prepareApproval(catalog: Catalog, policy_ids: string[]) {
  const { farm_id, base_digest } = catalog
  const payload = { farm_id, base_digest, policy_ids: [...policy_ids].sort() }
  const check = await resource<
    typeof payload & { confirmation_id: string; expires_at: string; digests: string[] }
  >('confirmations', { action: 'project.approve', payload })
  if (
    !check.confirmation_id ||
    check.base_digest !== base_digest ||
    check.farm_id !== farm_id ||
    JSON.stringify(check.policy_ids) !== JSON.stringify(payload.policy_ids) ||
    JSON.stringify(check.digests) !==
      JSON.stringify(payload.policy_ids.map((id) => catalog.evidence[id]?.digest)) ||
    !(Date.parse(check.expires_at) > Date.now())
  )
    throw Error('审核范围或绑定已变化。')
  return async () => {
    if (!(Date.parse(check.expires_at) > Date.now())) throw Error('审核核对单已过期。')
    const result = await resource<{ base_digest: string; policy_ids: string[] }>(
      'project/approvals',
      { ...payload, confirmation_id: check.confirmation_id },
    )
    if (
      !result.base_digest ||
      JSON.stringify(result.policy_ids) !== JSON.stringify(payload.policy_ids)
    )
      throw Error('审核回执不一致，请重新读取。')
    return result.base_digest
  }
}
