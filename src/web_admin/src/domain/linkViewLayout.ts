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
  devices: [24, 208],
  'gateway-g2': [24, 394],
  'data-generator': [24, 538],
  'collector-reliable': [196, 90],
  'collector-realtime': [196, 244],
  nats: [368, 167],
  sink: [540, 167],
  kafka: [722, 28],
  storage: [894, 28],
  tdengine: [1066, 28],
  redis: [722, 167],
  'energy-manager': [894, 167],
  'gateway-g1': [722, 306],
  dcems: [894, 306],
  commander: [540, 456],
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
      const bypass = a.x + 84
      const lane = b.y + 23
      return path([a, xy(a.x, a.y + 12), xy(bypass, a.y + 12), xy(bypass, lane), xy(b.x, lane), b])
    }
    case 'command-devices': {
      const lower = a.y + 27
      const gap = a.y - 46
      const elbow = b.x + 164
      const outside = b.x - 17
      return path([
        a,
        xy(a.x, lower),
        xy(elbow, lower),
        xy(elbow, gap),
        xy(outside, gap),
        xy(outside, b.y),
        b,
      ])
    }
    case 'command-g2':
      return path([a, xy(b.x + 17, a.y), xy(b.x + 17, b.y), b])
    case 'g2-collector':
    case 'g2-collector-reliable':
      return path([a, xy(a.x + 5, a.y), xy(a.x + 5, b.y), b])
    default:
      return undefined
  }
}
