import { expect, it } from 'vitest'
import { linkPath, linkPlacements, linkSides } from '../src/domain/linkViewLayout'

it('places the data backbone in reading order and routes control back along the outside', () => {
  const ordered = ['devices', 'collector-reliable', 'nats', 'sink', 'kafka', 'storage', 'tdengine']
  const x = ordered.map((role) => linkPlacements[role]![0])
  expect(x).toEqual([...x].sort((a, b) => a - b))
  expect(linkSides('g1-dcems')).toEqual(['right', 'left'])
  expect(linkSides('dcems-g1')).toEqual(['bottom', 'bottom'])
  expect(linkPath('dcems-g1', { x: 1090, y: 301 }, { x: 900, y: 301 })).toBe(
    'M1090,301 L1090,326 L900,326 L900,301',
  )
  expect(linkSides('g2-field')).not.toEqual(linkSides('g2-devices'))
})

it('gives acquisition and delivery branches their own handles and corridors', () => {
  expect(linkSides('device-rt')).not.toEqual(linkSides('device-rel'))
  expect(linkSides('device-rt')[1]).not.toBe(linkSides('g2-collector')[1])
  expect(linkSides('sink-kafka')[0]).not.toBe(linkSides('sink-g1')[0])
  const [x] = linkPlacements.nats!
  expect(linkPlacements.sink![0] - x).toBeGreaterThan(200)
  expect(linkPath('device-rt', { x: 174, y: 278 }, { x: 230, y: 275 })).toContain('L213,278')
  expect(linkPath('g2-collector', { x: 174, y: 470 }, { x: 230, y: 325 })).toContain('L196,470')
})
