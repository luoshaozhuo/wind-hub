import { canvasLinks, canvasPeers } from './serviceLinks'
import {
  displayRuntime,
  endpointCountLabel,
  getHostObservation,
  runtimeLabel,
  type Overview,
} from './overview'
import type { Compose } from './composeDeployment'
import type { DeploymentPlan } from './deploymentPlan'
import type { LinkView } from './linkViewCache'

export function buildLinkView(
  snapshot: Overview,
  compose: Compose,
  plan: DeploymentPlan,
): LinkView {
  return {
    nodes: canvasPeers(snapshot, compose, true).map(({ id, role, title, detail, endpoint }) => {
      const unit = snapshot.units.find((entry) => entry.id === id)
      const remote = snapshot.endpoints.find((entry) => entry.id === id)
      const observation = getHostObservation(snapshot.hosts, unit?.hostId)
      const runtime = unit ? displayRuntime(unit.runtime, observation) : undefined
      const status =
        runtime === 'unreachable'
          ? '主机通信异常'
          : runtime
            ? runtimeLabel[runtime]
            : remote
              ? endpointCountLabel(remote.peers)
              : ''
      const ips =
        unit && observation === 'reachable' && (runtime === 'running' || runtime === 'stopped')
          ? [...new Set(unit.networks.flatMap(({ address }) => (address ? [address] : [])))]
          : []
      return {
        id,
        role,
        title: role === 'devices' ? '现场设备' : title,
        detail,
        status,
        endpoint: !!endpoint,
        hostname: unit?.hostname ?? '',
        ips,
        tone:
          runtime === 'unreachable'
            ? 'danger'
            : runtime === 'running'
              ? 'success'
              : runtime === 'stopped'
                ? 'warning'
                : 'info',
      }
    }),
    links: canvasLinks(compose, plan, snapshot, true).map(({ id, from, to, kind, state }) => ({
      id,
      from,
      to,
      kind,
      state,
    })),
  }
}
