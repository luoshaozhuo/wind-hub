import { http, HttpResponse } from 'msw'
import { currentFile } from './adminResources'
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

const url = '*/api/v1/admin/publication'
function status(request: Request) {
  const q = new URL(request.url).searchParams
  const id = q.get('farm') ?? ''
  const value = deploymentSnapshot(id)
  const service = serviceState(value, id)
  const targets = targetsFor(value, id)
  return { id, value, service, targets, hash: q.get('hash') ?? '' }
}
export const publicationHandlers = [
  http.get(url, ({ request }) => {
    const { id, value, service, targets, hash } = status(request)
    const state = farmVersions(id)
    const pushedId = serviceVersion(id)?.id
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
      service,
      configs,
      pushedId,
      notifiedId: state.notifications?.versionId,
      targets: targets.map((t) => moduleVersionStatus(t, state, hash)),
    } satisfies Publication)
  }),
  http.post(url, async ({ request }) => {
    try {
      const { action, hash } = (await request.json()) as { action: string; hash: string }
      const file = await currentFile()
      const { id, service, targets } = status(request)
      if (!service.ready || !file.farms?.some((f) => f.id === id))
        throw Error('请核对风场及配置服务状态。')
      const version = serviceVersion(id)
      if (action === 'pull' && version && version.id === hash)
        return HttpResponse.json({ id: hash, bytes: version.database.bytes })
      if (file.hash !== hash) throw Error('工作库已变化，请重新确认。')
      if (action === 'push') {
        const draft =
          typeof file.bytes === 'string'
            ? (file as FarmDraft)
            : {
                ...file,
                bytes: toBase64(file.bytes),
                rows: emptyDraftRows(),
                tables: 0,
                records: 0,
              }
        pushCurrentDatabase(id, draft, true)
        return HttpResponse.json({ hash })
      }
      if (action === 'notify') return HttpResponse.json(notifyModules(id, hash, true, targets))
      throw Error('请求或版本无效，请重新确认。')
    } catch (e) {
      return HttpResponse.json(
        { detail: e instanceof Error ? e.message : '发布失败。' },
        { status: 409 },
      )
    }
  }),
]
