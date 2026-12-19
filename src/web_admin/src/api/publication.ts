import { resource } from './resource'
import type { Publication } from './deployment'

export async function publicationStatus(farm_id: string, base_digest: string, id = 'current') {
  const state = await resource<Publication>(
    `publications/${encodeURIComponent(id)}?${new URLSearchParams({ farm_id, base_digest })}`,
  )
  if (
    state.farm_id !== farm_id ||
    state.base_digest !== base_digest ||
    (id !== 'current' && state.publication_id !== id) ||
    !Array.isArray(state.targets) ||
    !Array.isArray(state.configs) ||
    typeof state.service?.ready !== 'boolean'
  )
    throw Error('配置发布范围或版本不一致。')
  return state
}
export async function preparePublication(state: Publication, reload: boolean) {
  const { farm_id, base_digest, publication_id } = state
  const target_ids = reload
    ? state.targets.map((t) => t.id).sort()
    : state.configs.map((t) => t.id).sort()
  if (
    !state.service.ready ||
    !target_ids.length ||
    new Set(target_ids).size !== target_ids.length ||
    (reload && (!publication_id || state.pushedId !== base_digest))
  )
    throw Error('配置服务、已发布版本或目标实例不可用。')
  const action = reload ? 'publications.reload' : 'publications.create'
  const payload = { farm_id, base_digest, expected_digest: state.pushedId ?? null, target_ids }
  const check = await resource<
    typeof payload & { confirmation_id: string; expires_at: string; farm_ids: string[] }
  >('confirmations', { action, payload })
  if (
    !check.confirmation_id ||
    check.farm_id !== farm_id ||
    check.base_digest !== base_digest ||
    check.expected_digest !== payload.expected_digest ||
    JSON.stringify(check.target_ids) !== JSON.stringify(target_ids) ||
    !Array.isArray(check.farm_ids) ||
    !check.farm_ids.includes(farm_id) ||
    !(Date.parse(check.expires_at) > Date.now())
  )
    throw Error('发布核对范围不一致。')
  return {
    farms: check.farm_ids,
    async submit() {
      if (!(Date.parse(check.expires_at) > Date.now())) throw Error('发布核对已过期。')
      const path = reload
        ? (`publications/${encodeURIComponent(publication_id!)}/reload` as const)
        : 'publications'
      const receipt = await resource<{
        publication_id: string
        base_digest: string
        items?: { id: string; state: string }[]
      }>(path, { ...payload, confirmation_id: check.confirmation_id })
      if (
        !receipt.publication_id ||
        receipt.base_digest !== base_digest ||
        (reload &&
          (receipt.publication_id !== publication_id ||
            JSON.stringify(receipt.items?.map((t) => t.id).sort()) !== JSON.stringify(target_ids)))
      )
        throw Error('发布回执不完整，请查询实际状态。')
      const result = await publicationStatus(farm_id, base_digest, receipt.publication_id)
      if (result.pushedId !== base_digest) throw Error('正式版本尚未确认，请查询实际状态。')
      return result
    },
  }
}
