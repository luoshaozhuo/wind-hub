type Point = { x: number; y: number }
type Side =
  | 'left'
  | 'right'
  | 'left-high'
  | 'left-low'
  | 'right-high'
  | 'right-low'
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
  'collector-reliable': [232, 90],
  'collector-realtime': [232, 244],
  nats: [440, 167],
  sink: [648, 167],
  kafka: [860, 28],
  storage: [1068, 28],
  tdengine: [1276, 28],
  redis: [860, 167],
  'energy-manager': [1068, 167],
  'gateway-g1': [860, 306],
  dcems: [1068, 306],
  commander: [648, 456],
}

const verticalRoutes: Record<string, [Side, Side]> = {
  'device-rt': ['right-low', 'left-high'],
  'device-rel': ['right-high', 'left-high'],
  'g2-collector': ['right-low', 'left-low'],
  'g2-collector-reliable': ['right-high', 'left-low'],
  'rt-nats': ['right', 'left-low'],
  'rel-nats': ['right', 'left-high'],
  'sink-kafka': ['right-high', 'left'],
  'sink-g1': ['right-low', 'left'],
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
    case 'device-rt':
    case 'device-rel':
    case 'g2-collector':
    case 'g2-collector-reliable': {
      const lanes = {
        'device-rt': 39,
        'device-rel': 45,
        'g2-collector': 22,
        'g2-collector-reliable': 12,
      }
      const lane = a.x + lanes[id]
      return path([a, xy(lane, a.y), xy(lane, b.y), b])
    }
    case 'sink-kafka':
    case 'sink-g1': {
      const lane = a.x + (id === 'sink-kafka' ? 24 : 36)
      return path([a, xy(lane, a.y), xy(lane, b.y), b])
    }
    default:
      return undefined
  }
}
