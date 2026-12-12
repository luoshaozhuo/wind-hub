type Point = { x: number; y: number }
type Side =
  | 'left'
  | 'right'
  | 'top'
  | 'bottom'
  | 'inner-top'
  | 'inner-bottom'
  | 'return-top'
  | 'return-bottom'

export const linkPlacements: Record<string, [number, number]> = {
  devices: [28, 145],
  'gateway-g2': [28, 315],
  'data-generator': [28, 430],
  'collector-reliable': [225, 61],
  'collector-realtime': [225, 177],
  nats: [420, 119],
  sink: [615, 119],
  kafka: [818, 22],
  storage: [1013, 22],
  tdengine: [1208, 22],
  redis: [818, 119],
  'energy-manager': [1013, 119],
  'gateway-g1': [818, 227],
  dcems: [1013, 227],
  commander: [615, 358],
}

const verticalRoutes: Record<string, [Side, Side]> = {
  'field-g2': ['bottom', 'top'],
  'g2-devices': ['inner-top', 'inner-bottom'],
  'g2-field': ['return-top', 'return-bottom'],
  'dg-g2': ['top', 'bottom'],
  'dcems-g1': ['bottom', 'bottom'],
  'g1-command': ['inner-bottom', 'right'],
  'command-g2': ['left', 'right'],
  'command-devices': ['bottom', 'left'],
  'energy-command': ['bottom', 'inner-bottom'],
}
export function linkSides(id: string): [Side, Side] {
  return verticalRoutes[id] ?? ['right', 'left']
}

const xy = (x: number, y: number) => ({ x, y })
const path = (points: Point[]) =>
  points.map(({ x, y }, i) => (i ? 'L' : 'M') + x + ',' + y).join(' ')

export function linkPath(id: string, a: Point, b: Point): string | undefined {
  switch (id) {
    case 'field-g2':
    case 'g2-devices':
    case 'g2-field':
    case 'dg-g2':
      return path([a, b])
    case 'g1-command':
      return path([a, xy(a.x, b.y), b])
    case 'dcems-g1': {
      const lane = Math.max(a.y, b.y) + 25
      return path([a, xy(a.x, lane), xy(b.x, lane), b])
    }
    case 'energy-command': {
      const bypass = a.x + 101
      const lane = b.y + 23
      return path([a, xy(a.x, a.y + 12), xy(bypass, a.y + 12), xy(bypass, lane), xy(b.x, lane), b])
    }
    case 'command-devices': {
      const lane = a.y + 38
      const bypass = b.x - 18
      return path([a, xy(a.x, lane), xy(bypass, lane), xy(bypass, b.y), b])
    }
    case 'command-g2':
      return path([a, xy(b.x + 28, a.y), xy(b.x + 28, b.y), b])
    case 'g2-collector':
    case 'g2-collector-reliable':
      return path([a, xy(a.x + 9, a.y), xy(a.x + 9, b.y), b])
    default:
      return undefined
  }
}
