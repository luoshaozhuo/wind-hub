import { describe, expect, it } from 'vitest'
import {
  adminPreviewMenu,
  defaultPage,
  governancePages,
  configurationTabForPage,
  resolveAdminPreviewLocation,
  resolveLocation,
  previewRoute,
  taskConfigTabs,
  workspacePreview,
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
  expect(configurationTabForPage(resolveLocation('#/admin/Pipeline').page)).toBe('device-types')
  expect(configurationTabForPage(resolveLocation('#/admin/Points').page)).toBe('points')
  expect(configurationTabForPage(resolveLocation('#/admin/Storage').page)).toBeNull()
})

it.each([
  [
    'monitoring',
    [
      ['DeviceMonitor', '设备总览'],
      ['DeviceFaults', '故障信息'],
      ['ProductionReports', '生产报表'],
      ['WindSolarResources', '风光资源'],
      ['MaintenanceOrders', '运维工单'],
      ['ElectricalTopology', '电气拓扑'],
      ['NetworkTopology', '网络拓扑'],
    ],
  ],
  [
    'energy',
    [
      ['EnergyControl', '控制台'],
      ['EnergyParameters', '控制参数'],
      ['EnergyDebug', '运行调试'],
      ['EnergyResults', '运行评价'],
    ],
  ],
  [
    'simulation',
    [
      ['DigitalFarm', '数字风场'],
      ['Simulation', '模型总览'],
      ['ComponentModel', '部件建模'],
      ['TurbineModel', '整机建模'],
      ['FarmModel', '电场建模'],
      ['SimulationOptimization', '仿真优化'],
    ],
  ],
] as const)('orders %s secondary navigation and resolves each direct link', (id, pages) => {
  const entry = resolveLocation('#/' + id)
  expect(entry.workspace.sections.flatMap((group) => [...group.pages])).toEqual(pages)
  expect(entry.page).toBe(pages[0][0])
  for (const [page, title] of pages) {
    const location = resolveLocation('#/' + id + '/' + page)
    expect(location.page).toBe(page)
    const preview = workspacePreview(location.page)
    if (preview) {
      expect(preview[0]).toBe(title)
      expect(preview[2]).toMatch(/未接入/)
    }
  }
})

it('splits basic and task configuration in the Admin preview without breaking bookmarks', () => {
  expect(adminPreviewMenu[0].pages.map(([, label]) => label)).toEqual([
    '系统监控',
    '基本配置',
    '任务管理',
    '系统诊断',
    '数据治理',
    '用户管理',
    '操作审计',
  ])
  expect(resolveAdminPreviewLocation('#/admin/Points')).toMatchObject({
    page: 'Config',
    configurationTab: 'points',
  })
  expect(resolveAdminPreviewLocation('#/admin/Tasks')).toMatchObject({
    page: 'TaskConfig',
    taskTab: 'collect',
  })
  expect(resolveAdminPreviewLocation('#/tasks/Sinks')).toMatchObject({
    page: 'TaskConfig',
    taskTab: 'delivery',
  })
  expect(resolveLocation('#/admin/Sinks').page).toBe('Sinks')
  for (const [id] of taskConfigTabs) {
    expect(resolveAdminPreviewLocation('#/admin/TaskConfig/' + id)).toMatchObject({
      page: 'TaskConfig',
      taskTab: id,
    })
  }
  expect(resolveAdminPreviewLocation('#/admin/TaskConfig/invalid')).toMatchObject({
    page: 'TaskConfig',
    taskTab: 'collect',
  })
})

it('allows only bootstrap and site-independent admin routes before a farm is chosen', () => {
  for (const page of ['Config', 'Debug', 'Users', 'Audit']) {
    const route = previewRoute('#/admin/' + page, false)
    expect(route.redirect).toBe(false)
    expect(route.target.page).toBe(page)
  }
  for (const hash of [
    '',
    '#/admin/Overview',
    '#/admin/Tasks',
    '#/admin/Storage',
    '#/monitoring/DeviceMonitor',
    '#/energy/EnergyControl',
    '#/analysis/Explore',
    '#/benefits/BenefitOverview',
    '#/simulation/DigitalFarm',
  ]) {
    expect(previewRoute(hash, false)).toMatchObject({ redirect: true, target: { page: 'Config' } })
    expect(previewRoute(hash, true).redirect).toBe(false)
  }
})
