import { describe, expect, it } from 'vitest'
import {
  defaultPage,
  governancePages,
  legacyConfigurationTab,
  resolveLocation,
  workspaces,
} from '../src/domain/workspaces'

describe('device monitoring navigation', () => {
  it('opens the monitor directly from a top-level workspace', () => {
    const monitoring = workspaces.find(({ id }) => id === 'monitoring')!
    expect(monitoring.label).toBe('设备监控')
    expect(defaultPage(monitoring)).toBe('DeviceMonitor')
    expect(resolveLocation('#/monitoring/DeviceMonitor')).toEqual({
      workspace: monitoring,
      page: 'DeviceMonitor',
    })
  })

  it('keeps old bookmarks but removes the duplicate entry in tasks', () => {
    expect(resolveLocation('#/tasks/DeviceMonitor')).toEqual(
      resolveLocation('#/monitoring/DeviceMonitor'),
    )
    const { workspace, page } = resolveLocation('#/tasks')
    expect(page).toBe('Pipeline')
    expect(workspace.id).toBe('admin')
    expect(resolveLocation('#/tasks/Sinks')).toEqual(resolveLocation('#/admin/Sinks'))
    expect(resolveLocation('#/analysis').workspace.label).toBe('数据探索')
    expect(resolveLocation('#/benefits/BenefitRisk').page).toBe('BenefitRisk')
    expect(
      workspace.sections.some(({ pages }) => pages.some(([id]) => id === 'DeviceMonitor')),
    ).toBe(false)
  })
})

it('orders the six primary entries without changing the landing page or existing URLs', () => {
  expect(workspaces.map(({ label }) => label)).toEqual([
    '设备监控',
    '运营效益',
    '能量管理',
    '数据探索',
    '数字孪生',
    'Admin',
  ])
  expect(resolveLocation('').workspace.id).toBe('admin')
  expect(resolveLocation('').page).toBe('Overview')
  expect(resolveLocation('#/simulation/Simulation').workspace.label).toBe('数字孪生')
  expect(resolveLocation('#/benefits/BenefitRisk').workspace.label).toBe('运营效益')
})

it('keeps governance observational tabs and maps both old configuration bookmarks', () => {
  expect(governancePages.map(([id]) => id)).toEqual([
    'Storage',
    'Quality',
    'DataLineage',
    'DataAudit',
  ])
  expect(legacyConfigurationTab(resolveLocation('#/admin/Pipeline').page)).toBe('device-types')
  expect(legacyConfigurationTab(resolveLocation('#/admin/Points').page)).toBe('points')
  expect(legacyConfigurationTab(resolveLocation('#/admin/Storage').page)).toBeNull()
})
