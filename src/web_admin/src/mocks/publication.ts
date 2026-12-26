import { checkPublication } from './policies'
import { authorize, once, failure } from './authorization'
import { issueCheck, consumeCheck } from './confirmation'
import { projectImports, rollbackFiles } from './projectImports'
import { http, HttpResponse } from 'msw'
import { currentFile, write } from './adminResources'
import { deploymentSnapshot } from './overview'
import { definitions, isModuleRole, roleOf, repeatable } from '../domain/composeDeployment'
import { displayRuntime, getHostObservation, runtimeLabel } from '../domain/overview'
import {
  farmVersions,
  serviceVersion,
  moduleVersionStatus,
  notifyModules,
  pushCurrentDatabase,
  type DeploymentTarget,
} from './databaseVersions'
import { emptyDraftRows } from '../domain/configDraftSchema'
import { toBase64, type FarmDraft } from '../native-config/configDraft'
import type { Publication, DeploymentSnapshot } from '../api/deployment'
function configurationUnits(value: DeploymentSnapshot | undefined, id: string) {
  if (!value || !id) return []
  const defs = definitions(value.compose)
  return value.units.filter(
    (u) =>
      defs[u.hostname] &&
      roleOf(u.hostname, defs[u.hostname]) === 'configuration' &&
      u.runtime !== 'not-installed',
  )
}
function serviceState(value: DeploymentSnapshot | undefined, id: string) {
  if (!id || !value) return { ready: false, reason: '尚未确认服务状态' }
  const configs = configurationUnits(value, id)
  if (configs.length !== 1)
    return { ready: false, reason: configs.length ? '配置服务实例不唯一' : '未部署 Config Service' }
  const unit = configs[0]!
  const runtime = displayRuntime(unit.runtime, getHostObservation(value.hosts, unit.hostId))
  return runtime === 'running'
    ? { ready: true, reason: 'Config Service 运行中' }
    : {
        ready: false,
        reason: 'Config Service：' + (runtime === 'unreachable' ? '不可达' : runtimeLabel[runtime]),
      }
}
function targetsFor(value: DeploymentSnapshot | undefined, id: string): DeploymentTarget[] {
  if (!value || !id) return []
  const defs = definitions(value.compose)
  return value.units
    .filter((u) => {
      const def = defs[u.hostname]
      if (!def || u.runtime === 'not-installed') return false
      const role = roleOf(u.hostname, def)
      return isModuleRole(role) && role !== 'configuration' && !repeatable(role)
    })
    .map((u) => {
      const runtime = displayRuntime(u.runtime, getHostObservation(value.hosts, u.hostId))
      const address = value.hosts.find((host) => host.id === u.hostId)?.address ?? ''
      return {
        id: JSON.stringify([
          u.hostId,
          address,
          u.hostname,
          ...(u.mockInstallId ? [u.mockInstallId] : []),
        ]),
        module: u.title,
        host: u.hostId,
        ready: runtime === 'running',
        reason:
          runtime === 'running'
            ? '已确认加载'
            : runtime === 'unreachable'
              ? '不可达'
              : runtimeLabel[runtime],
        runtime: runtime === 'unreachable' ? '不可达' : runtimeLabel[runtime],
      }
    })
}

const url = '*/api/publications'
function status(request: Request) {
  const q = new URL(request.url).searchParams
  const id = q.get('farm_id') ?? ''
  const value = deploymentSnapshot(id)
  const service = serviceState(value, id)
  const targets = targetsFor(value, id)
  return { id, value, service, targets, hash: q.get('base_digest') ?? '' }
}
export const publicationHandlers = [
  ...projectImports(currentFile, write, (id) => serviceState(deploymentSnapshot(id), id).ready),
  http.get(url + '/:id', ({ request, params }) => {
    const denied = authorize(request, ['管理员'])
    if (denied) return denied
    const { id, value, service, targets, hash } = status(request)
    const state = farmVersions(id)
    const pushedId = serviceVersion(id)?.id
    if (params.id !== 'current' && params.id !== pushedId)
      return failure('发布版本已变化。', 409, 'CONFLICT')
    const configs = configurationUnits(value, id).map((unit) => {
      const runtime = displayRuntime(unit.runtime, getHostObservation(value.hosts, unit.hostId))
      return {
        id: unit.id,
        module: 'Config Service',
        host: unit.hostId,
        runtime: runtime === 'unreachable' ? '不可达' : runtimeLabel[runtime],
        loaded: pushedId ?? '—',
        status: !service.ready ? '未确认在线版本' : pushedId ? '已接收' : '无已确认版本',
      }
    })
    return HttpResponse.json({
      farm_id: id,
      base_digest: hash,
      publication_id: pushedId,
      rollback_digest:
        pushedId && pushedId === hash && rollbackFiles.get(id)?.current === pushedId
          ? rollbackFiles.get(id)?.hash
          : undefined,
      service,
      configs,
      pushedId,
      notifiedId: state.notifications?.versionId,
      targets: targets.map((t) => moduleVersionStatus(t, state, hash)),
    } satisfies Publication)
  }),
  http.post('*/api/confirmations', async ({ request }) => {
    const body = (await request.clone().json()) as { action: string }
    if (!['publications.create', 'publications.reload'].includes(body?.action)) return
    return change(request, body.action === 'publications.reload', true)
  }),
  http.post(url, ({ request }) => change(request, false, false)),
  http.post(url + '/:id/reload', ({ request, params }) =>
    change(request, true, false, String(params.id)),
  ),
]
function change(request: Request, reload: boolean, preview: boolean, publication?: string) {
  return once(request, async () => {
    try {
      const body = (await request.json()) as Record<string, unknown>
      const input = (preview ? body.payload : body) as {
        farm_id: string
        base_digest: string
        expected_digest: string | null
        target_ids: string[]
        confirmation_id: string
      }
      const id = input.farm_id,
        file = await currentFile()
      const value = deploymentSnapshot(id),
        service = serviceState(value, id),
        targets = targetsFor(value, id)
      if (!service.ready || !file.farms?.some((f) => f.id === id))
        return failure('请核对风场及配置服务状态。', 412)
      if (!reload && typeof file.bytes !== 'string')
        await checkPublication(file as import('../native-config/database').Snapshot)
      const hash = file.hash,
        expected = serviceVersion(id)?.id ?? null
      const ids = (reload ? targets : configurationUnits(value, id)).map((t) => t.id).sort()
      if (
        !ids.length ||
        JSON.stringify(ids) !== JSON.stringify(input.target_ids) ||
        hash !== input.base_digest ||
        expected !== input.expected_digest ||
        (reload && (expected !== hash || (!preview && publication !== expected)))
      )
        return failure('工作库、正式版本或目标已变化。', 409, 'CONFLICT')
      const payload = { farm_id: id, base_digest: hash, expected_digest: expected, target_ids: ids }
      const farm_ids = reload ? [id] : file.farms.map((f) => f.id).sort()
      const action = reload ? 'publications.reload' : 'publications.create'
      const scope = [payload, farm_ids]
      if (preview) return HttpResponse.json({ ...payload, farm_ids, ...issueCheck(action, scope) })
      if (!consumeCheck(input.confirmation_id, action, scope))
        return failure('核对单已失效。', 409, 'CONFLICT')
      if (reload)
        return HttpResponse.json({
          publication_id: hash,
          base_digest: hash,
          items: notifyModules(id, hash, true, targets),
        })
      const draft =
        typeof file.bytes === 'string'
          ? (file as FarmDraft)
          : { ...file, bytes: toBase64(file.bytes), rows: emptyDraftRows(), tables: 0, records: 0 }
      const previous = serviceVersion(id)
      pushCurrentDatabase(id, draft, true)
      if (previous && previous.id !== hash)
        rollbackFiles.set(id, {
          current: hash,
          hash: previous.database.hash,
          bytes: previous.database.bytes,
        })
      return HttpResponse.json({ publication_id: hash, base_digest: hash }, { status: 201 })
    } catch (e) {
      return failure(e instanceof Error ? e.message : '发布失败。', 409, 'CONFLICT')
    }
  }, ['管理员'])
}
