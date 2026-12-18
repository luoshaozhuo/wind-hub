export type DiagnosticInstance = { id: string; address: string }
export type HostProbeTarget = { kind: 'instance'; instanceId: string } | { kind: 'ip'; ip: string }
export type PortObservation = {
  port: number
  description: string
  state: 'open' | 'closed' | 'not-checked'
}
export type HostProbeResult = {
  ip: string
  hostname: string | null
  instanceId: string | null
  state: 'responded' | 'no-response' | 'not-checked'
  ports: PortObservation[]
}
export type SubnetProbeResult = {
  network: string
  hasSamples: boolean
  hosts: { ip: string; hostname: string | null }[]
}
export type DiagnosticCatalog = {
  devices: import('./types').DeviceInst[]
  networks: string[]
  instances: DiagnosticInstance[]
  writable: Record<string, string[]>
}

export function normalizeProbeIp(input: string): string | null {
  const ip = input.trim()
  if (/^(?:0|[1-9]\d{0,2})(?:\.(?:0|[1-9]\d{0,2})){3}$/.test(ip))
    return ip.split('.').every((part) => Number(part) <= 255) ? ip : null
  if (!ip.includes(':') || !/^[0-9a-f:.]+$/i.test(ip)) return null
  try {
    // Parse literal IPv6 only. No DNS lookup or network activity.
    return new URL('http://[' + ip + ']/').hostname.slice(1, -1)
  } catch {
    return null
  }
}

function ipv4Number(ip: string): number | null {
  const normalized = normalizeProbeIp(ip)
  return normalized && !normalized.includes(':')
    ? normalized.split('.').reduce((value, part) => value * 256 + Number(part), 0)
    : null
}

export function subnetOf(cidr: string) {
  const [ip, prefixText, extra] = cidr.trim().split('/')
  const value = ipv4Number(ip)
  if (
    extra !== undefined ||
    !/^(?:0|[1-9]|[12]\d|3[012])$/.test(prefixText ?? '') ||
    value === null
  )
    return null
  const prefix = Number(prefixText)
  const span = 2 ** (32 - prefix)
  const lower = Math.floor(value / span) * span
  const network = [24, 16, 8, 0].map((shift) => (lower >>> shift) & 255).join('.') + '/' + prefix
  return {
    network,
    contains(address: string) {
      const candidate = ipv4Number(address)
      return candidate !== null && candidate >= lower && candidate < lower + span
    },
  }
}

export type PointObservation = {
  point: string
  dataType: string
  raw: string | null
  decoded: number | boolean | null
  business: number | boolean | null
  unit: string
  error?: string
}
export type WriteObservation = {
  encoded: string | null
  outcome: 'confirmed_success' | 'confirmed_failure' | 'unknown'
  message: string | null
  readback: PointObservation | null
}

/** Isolated preview scope for manual IP-only diagnostics before any farm is selected. */
export const manualProbeScope = '~manual'
