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
