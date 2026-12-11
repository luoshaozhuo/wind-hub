export type PortGroup = 'application' | 'industrial'
export type HostObservation = { ip: string; hostname: string | null }
export type PortObservation = HostObservation & {
  port: number
  service: string
  state: 'open' | 'closed' | 'not-checked'
}
export type DiagnosticCatalog = {
  networks: string[]
  writable: Record<string, string[]>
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
export const portGroups = [
  { value: 'application', label: '常用应用', ports: '22、80、443、1883、6379、9092' },
  { value: 'industrial', label: '工业协议', ports: '502、2404、4840、44818、48898' },
] as const
