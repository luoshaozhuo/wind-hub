import type { Reachability } from './overview'

export type LinkView = {
  nodes: {
    id: string
    role: string
    title: string
    detail: string
    status: string
    endpoint: boolean
    hostname: string
    ips: string[]
    tone: 'success' | 'warning' | 'info' | 'danger'
  }[]
  links: { id: string; from: string; to: string; kind: 'data' | 'control'; state: Reachability }[]
}

const key = (farm: string) => 'wind-hub:link-view:v2:' + JSON.stringify(farm)

export function readLinkView(farm: string): LinkView | undefined {
  try {
    const raw = sessionStorage.getItem(key(farm))
    if (!raw) return
    const view = JSON.parse(raw) as LinkView
    if (
      !Array.isArray(view.nodes) ||
      !Array.isArray(view.links) ||
      !view.nodes.every(
        (node) =>
          node &&
          [node.id, node.role, node.title, node.detail, node.status, node.hostname].every(
            (value) => typeof value === 'string',
          ) &&
          typeof node.endpoint === 'boolean' &&
          ['success', 'warning', 'info', 'danger'].includes(node.tone) &&
          Array.isArray(node.ips) &&
          node.ips.every((ip) => typeof ip === 'string'),
      )
    )
      return
    const peers = new Set(view.nodes.map((node) => node.id))
    if (
      peers.size !== view.nodes.length ||
      !view.links.every(
        (link) =>
          link &&
          typeof link.id === 'string' &&
          peers.has(link.from) &&
          peers.has(link.to) &&
          ['data', 'control'].includes(link.kind) &&
          ['reachable', 'unreachable', 'not-checked'].includes(link.state),
      )
    )
      return
    return view
  } catch {
    return undefined
  }
}

export function writeLinkView(farm: string, view: LinkView) {
  try {
    const id = key(farm)
    const raw = JSON.stringify(view)
    if (sessionStorage.getItem(id) !== raw) sessionStorage.setItem(id, raw)
  } catch {
    // Cache is optional; the latest live projection remains usable.
  }
}
