import { expect, it } from 'vitest'
import { destinations, missingDependencies } from '../src/domain/configurationGuide'
import { previewRoute } from '../src/domain/workspaces'

it('guides only confirmed missing dependencies and separates the five task types', () => {
  expect(missingDependencies('collect', {})).toEqual([])
  const counts = {
    serv_collector: 1,
    dev_group: 0,
    pt_group: 1,
    serv_gateway: 0,
    serv_sink: 0,
    serv_commander: 0,
    serv_data_generator: 0,
    task_gateway: 0,
    inst_device: 0,
    task_collector: 0,
    inst_sink: 0,
  }
  expect(missingDependencies('collect', counts).map((i) => i.to)).toEqual(['groups'])
  expect(missingDependencies('gateway', counts).map((i) => i.to)).toEqual(['services', 'devices'])
  expect(missingDependencies('delivery', counts).map((i) => i.to)).toEqual([
    'services',
    'collection',
    'outputs',
  ])
  expect(missingDependencies('commander', counts).map((i) => i.to)).toEqual([
    'services',
    'devices',
    'gateway',
  ])
  expect(missingDependencies('generator', counts).map((i) => i.to)).toEqual(['services'])
})
it('opens the corresponding Admin editor and respects the no-farm guard', () => {
  const route = (key: keyof typeof destinations, ready = true) =>
    previewRoute('#/admin/' + destinations[key][1], ready)
  expect(route('outputs').target).toMatchObject({ page: 'TaskConfig', outputs: true })
  expect(route('groups').target).toMatchObject({ page: 'Config', node: 'groups' })
  expect(route('pointGroups').target).toMatchObject({ page: 'Config', node: 'pointGroups' })
  expect(route('devices').target).toMatchObject({ page: 'Config', configurationTab: 'devices' })
  expect(route('services', false).redirect).toBe(true)
})
