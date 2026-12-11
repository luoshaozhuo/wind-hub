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
export type DiagnosticCatalog = {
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
