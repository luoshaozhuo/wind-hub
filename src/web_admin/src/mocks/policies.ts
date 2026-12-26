import { http, HttpResponse } from 'msw'
import type { Database } from 'sql.js'
import { identifiers, kinds, resourceKind, type Policy, type Catalog } from '../api/policies'
import { withDb, rows, snapshot, type Snapshot } from '../native-config/database'
import { authorize, once, failure } from './authorization'
import { issueCheck, consumeCheck } from './confirmation'
import { useAccountPreview } from '../stores/accountPreview'
import { readAll, toRow } from './policyCodec'
import { evidenceFor, type Reviews } from './policyReview'
import { validatePolicies } from './policyValidation'

type Draft = Snapshot & { reviews?: Reviews }
type Change = {
  action: 'create' | 'update' | 'delete'
  kind: string
  key: { id: string }
  values?: Partial<Policy>
}
export const policyTables = new Set(['serv_domain_policy', ...Object.values(identifiers)])
function requireFarm(file: Snapshot, farm: string) {
  if (file.version !== 'wind-hub' || !file.farms.some((f) => f.id === farm))
    throw Error('请核对风场及配置库版本。')
}
export async function policyCatalog(file: Draft, farm: string): Promise<Catalog> {
  requireFarm(file, farm)
  return withDb(file, async (db) => {
    const items = readAll(db, farm)
    const list = (sql: string) => rows(db, sql).map((r) => String(r.id))
    return {
      farm_id: farm,
      base_digest: file.hash,
      items,
      evidence: await evidenceFor(db, items, file.reviews ?? {}),
      models: list('SELECT id FROM dev_model'),
      devices: rows(db, 'SELECT id,model_id FROM inst_device WHERE farm_id=?', [farm]) as {
        id: string
        model_id: string
      }[],
      points: list('SELECT name id FROM pt_business_point'),
      units: list('SELECT unit id FROM meta_unit'),
      infrastructure: list('SELECT id FROM inst_infrastructure'),
    }
  })
}
function store(db: Database, p: Policy, create: boolean) {
  const table = resourceKind(p.kind)
  const row = toRow(p)
  const fields = Object.keys(row)
  if (create)
    db.run(
      'INSERT INTO ' +
        table +
        ' (' +
        fields.join(',') +
        ') VALUES (' +
        fields.map(() => '?').join(',') +
        ')',
      Object.values(row),
    )
  else
    db.run('UPDATE ' + table + ' SET ' + fields.map((k) => k + '=?').join(',') + ' WHERE id=?', [
      ...Object.values(row),
      p.id,
    ])
}
function locked(p?: Policy) {
  return ((p?.spec.parameters ?? []) as { locked: boolean }[]).filter((v) => v.locked)
}
export function changePolicies(file: Draft, farm: string, changes: Change[], reviewer?: string) {
  requireFarm(file, farm)
  return withDb(file, async (db) => {
    db.run('PRAGMA foreign_keys=ON;BEGIN;PRAGMA defer_foreign_keys=ON')
    const before = readAll(db, farm)
    const reviews: Reviews = Object.assign(Object.create(null), file.reviews)
    const seen = new Set<string>()
    const evidence = reviewer ? await evidenceFor(db, before, reviews) : undefined
    for (const c of changes) {
      const id = c.key.id
      if (!id || seen.has(id) || !policyTables.has(c.kind))
        throw Error('策略标识缺失、重复或类别无效。')
      seen.add(id)
      const old = before.find((x) => x.id === id && resourceKind(x.kind) === c.kind)
      if (reviewer) {
        const record = evidence?.[id]
        if (!record || !old || old.kind !== 'signal' || record.approved)
          throw Error('缺少可审核的直接点元数据。')
        const time = Date.now()
        reviews[id] = { digest: record.digest, reviewer, time }
        store(
          db,
          {
            ...old,
            spec: {
              ...old.spec,
              approved_digest: record.digest,
              reviewer_id: reviewer,
              reviewed_ms: time,
            },
          },
          false,
        )
        continue
      }
      if (c.action === 'delete') {
        if (!old || locked(old).length || c.values) throw Error('策略不存在或包含锁定参数。')
        db.run('DELETE FROM ' + c.kind + ' WHERE id=?', [id])
        delete reviews[id]
        continue
      }
      if (
        !c.values ||
        !Object.keys(c.values).length ||
        ('id' in c.values && c.values.id !== id) ||
        Object.keys(c.values).some(
          (k) =>
            ![
              'id',
              'farm_id',
              'kind',
              'name',
              'revision',
              'enabled',
              'inputs',
              'from_ms',
              'to_ms',
              'scope',
              'object_id',
              'spec',
            ].includes(k),
        )
      )
        throw Error('变更字段无效。')
      if (
        c.values.spec &&
        ['reviewed_ms', 'reviewer_id', 'approved_digest'].some((k) => k in c.values!.spec!)
      )
        throw Error('禁止直接写入审核字段。')
      const p = { ...old, ...c.values, id } as Policy
      if (p.to_ms == null) delete p.to_ms
      if (
        !p ||
        !Object.prototype.hasOwnProperty.call(kinds, p.kind) ||
        p.id !== id ||
        p.farm_id !== farm ||
        c.kind !== resourceKind(p.kind) ||
        (c.action === 'update' ? old?.kind !== p.kind : c.action !== 'create' || !!old)
      )
        throw Error('策略类型、范围或版本不匹配。')
      if (old && JSON.stringify(locked(old)) !== JSON.stringify(locked(p)))
        throw Error('禁止改变锁定参数。')
      if (old?.kind === 'signal' && old.spec.approved_digest) {
        const { approved_digest, reviewer_id, reviewed_ms } = old.spec
        p.spec = { ...p.spec, approved_digest, reviewer_id, reviewed_ms }
      }
      store(db, p, c.action === 'create')
    }
    const all = readAll(db, farm)
    const after = await evidenceFor(db, all, reviews)
    validatePolicies(db, all, after)
    db.run('COMMIT')
    return { ...(await snapshot(db, file.version)), reviews }
  })
}
export async function checkPublication(file: Draft) {
  if (file.version !== 'wind-hub') return
  await withDb(file, async (db) => {
    for (const { id } of rows(db, 'SELECT id FROM dev_farm')) {
      const all = readAll(db, String(id))
      validatePolicies(db, all, await evidenceFor(db, all, file.reviews ?? {}))
    }
  })
}
export function policyHandlers(
  current: () => Promise<Draft | { bytes: string }>,
  write: (f: Draft, expected: string) => Promise<void>,
) {
  const path = '*/api/'
  const admin = ['管理员']
  async function approve(request: Request, preview: boolean) {
    return once(
      request,
      async () => {
        try {
          const body = (await request.json()) as Record<string, unknown>
          const data = (preview ? body.payload : body) as {
            farm_id: string
            base_digest: string
            policy_ids: string[]
            confirmation_id: string
          }
          const { farm_id, base_digest, policy_ids } = data
          if (
            !Array.isArray(policy_ids) ||
            !policy_ids.length ||
            policy_ids.some((k) => typeof k !== 'string' || !k) ||
            new Set(policy_ids).size !== policy_ids.length ||
            Object.keys(data).some(
              (k) =>
                ![
                  'farm_id',
                  'base_digest',
                  'policy_ids',
                  ...(preview ? [] : ['confirmation_id']),
                ].includes(k),
            )
          )
            return failure('审核项无效。')
          const file = (await current()) as Draft
          if (file.hash !== base_digest) return failure('工作库已变化。', 409, 'CONFLICT')
          const { evidence } = await policyCatalog(file, farm_id)
          const digests = policy_ids.map((id) => evidence[id]?.digest)
          if (digests.some((d) => !d))
            return failure('缺少直接测点元数据。', 412, 'MISSING_METADATA')
          const scope = { farm_id, base_digest, policy_ids, digests }
          if (preview)
            return HttpResponse.json({ ...scope, ...issueCheck('project.approve', scope) })
          if (!consumeCheck(data.confirmation_id, 'project.approve', scope))
            return failure('审核核对单已失效。', 409, 'CONFLICT')
          const user = useAccountPreview().current!
          const next = await changePolicies(
            file,
            farm_id,
            policy_ids.map((id) => ({ kind: 'serv_domain_policy', action: 'update', key: { id } })),
            user.id,
          )
          const denied = authorize(request, admin)
          if (denied) return denied
          await write(next, file.hash)
          return HttpResponse.json({ base_digest: next.hash, policy_ids })
        } catch (e) {
          return failure(e instanceof Error ? e.message : '审核未完成。', 409, 'CONFLICT')
        }
      },
      admin,
    )
  }
  return [
    http.get(path + 'project/resources/serv_domain_policy', async ({ request }) => {
      const denied = authorize(request, admin)
      if (denied) return denied
      const q = new URL(request.url).searchParams
      const file = (await current()) as Draft
      if (file.hash !== q.get('base_digest')) return failure('配置库已变化。', 409, 'CONFLICT')
      try {
        return HttpResponse.json(await policyCatalog(file, q.get('farm_id') ?? ''))
      } catch (e) {
        return failure(e instanceof Error ? e.message : '读取策略失败。', 412)
      }
    }),
    http.post(path + 'confirmations', async ({ request }) => {
      if (((await request.clone().json()) as { action: string })?.action !== 'project.approve')
        return
      return approve(request, true)
    }),
    http.post(path + 'project/approvals', ({ request }) => approve(request, false)),
  ]
}
