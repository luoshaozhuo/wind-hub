import { expect, it } from 'vitest'
import { failureSample, mockHostRegistration } from '../src/domain/hostRegistration'

const host = (address: string) => ({ hostname: 'host-11', address, services: [] })
it('only permits adding a host when all checks pass', () => {
  const checks = (address: string) =>
    mockHostRegistration(host(address), []).map(({ state }) => state)
  expect(checks('192.0.2.11')).toEqual(['pass', 'pass', 'pass', 'pass'])
  expect(checks(failureSample)).toEqual(['pass', 'fail', 'skip', 'skip'])
  expect(checks('192.168.10.23')).toEqual(['pass', 'pass', 'fail', 'skip'])
  expect(checks('192.0.2.249')).toEqual(['pass', 'pass', 'pass', 'fail'])
})
it('reports input errors before simulating any network checks', () => {
  const item = host('192.0.2.11')
  expect(mockHostRegistration(item, [item]).map(({ state }) => state)).toEqual([
    'fail',
    'skip',
    'skip',
    'skip',
  ])
})
