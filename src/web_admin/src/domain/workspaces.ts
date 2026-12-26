import { analysisThemes, toolCategories } from './exploration'

export const taskPages = [
  ['Pipeline', '链路总览'],
  ['Devices', '接入设备'],
  ['Points', '测点配置'],
  ['Tasks', '采集任务'],
  ['Sinks', '分发任务'],
  ['Storage', '数据资产'],
  ['Quality', '数据质量'],
  ['DataAudit', '数据审计'],
] as const

export const governancePages = [
  ['Storage', '数据资产'],
  ['Quality', '数据质量'],
  ['DataLineage', '数据血缘'],
  ['DataAudit', '数据审计'],
] as const

export function configurationTabForPage(page: string) {
  switch (page) {
    case 'Pipeline':
      return 'device-types'
    case 'Points':
      return 'points'
    case 'Devices':
      return 'devices'
    default:
      return null
  }
}

export const adminPreviewMenu = [
  {
    label: '运行与运维',
    pages: [
      ['Overview', '系统监控'],
      ['Config', '基本配置'],
      ['TaskConfig', '任务管理'],
      ['Debug', '系统诊断'],
      ['Pipeline', '数据治理'],
      ['Users', '用户管理'],
      ['Audit', '操作审计'],
    ],
  },
] as const

export const taskConfigTabs = [
  ['collect', '采集任务'],
  ['delivery', '分发任务'],
  ['gateway', '网关任务'],
  ['commander', '指令任务'],
  ['generator', '数据生成任务'],
  ['evaluation', '评价任务'],
] as const

export type TaskConfigTab = (typeof taskConfigTabs)[number][0]

export function resolveAdminPreviewLocation(hash: string): ReturnType<typeof resolveLocation> & {
  configurationTab?: NonNullable<ReturnType<typeof configurationTabForPage>> | 'map'
  taskTab?: TaskConfigTab
  node?: string
  outputs?: boolean
} {
  const next = resolveLocation(hash)
  const [, , tab, node] = hash.replace(/^#\/?/, '').split('/')
  if (next.workspace.id === 'admin') {
    if (next.page === 'Settings') return { ...next, page: 'Config' as const }
    if (next.page === 'Logs' || next.page === 'SystemHealth')
      return { ...next, page: 'Overview' as const }
    if (next.page === 'TaskConfig' && tab === 'outputs') return { ...next, outputs: true }
    if (next.page === 'Config' && tab === 'map' && (node === 'groups' || node === 'pointGroups'))
      return { ...next, configurationTab: 'map', node }
    if (next.page === 'Tasks' || next.page === 'Sinks' || next.page === 'TaskConfig') {
      const taskTab =
        next.page === 'Tasks'
          ? 'collect'
          : next.page === 'Sinks'
            ? 'delivery'
            : tab
              ? (taskConfigTabs.find(([key]) => key === tab)?.[0] ?? 'collect')
              : undefined
      return { ...next, page: 'TaskConfig' as const, taskTab }
    }
    const configurationTab =
      next.page === 'Config' && tab === 'map' ? tab : configurationTabForPage(next.page)
    if (configurationTab) return { ...next, page: 'Config' as const, configurationTab }
  }
  return next
}

export const benefitPages = [
  ['BenefitOverview', '效益总览', '风场及设备 CRPV 综合评估'],
  ['BenefitCost', '成本分析', '投资成本、运营成本、维护成本'],
  ['BenefitRisk', '风险分析', '设备失效、疲劳损伤、寿命消耗'],
  ['BenefitPerformance', '绩效分析', '发电量、可利用率、运行效率'],
  ['BenefitValue', '价值分析', '净收益、剩余价值、全生命周期价值'],
  ['BenefitOptimization', '策略优化', 'CRPV 多目标权衡与运营策略优化'],
] as const

export const workspacePreviews = {
  DeviceFaults: ['故障信息', '查看当前风场的设备故障。', '尚未接入故障数据。'],
  ProductionReports: ['生产报表', '查看当前风场的生产统计。', '尚未接入生产报表。'],
  WindSolarResources: ['风光资源', '查看当前场站的风况与太阳辐照。', '尚未接入风光资源数据。'],
  MaintenanceOrders: ['运维工单', '查看设备巡检、检修和故障处理工单。', '尚未接入运维工单数据。'],
  ElectricalTopology: ['电气拓扑', '查看当前场站的电气连接关系。', '尚未接入电气拓扑数据。'],
  NetworkTopology: ['网络拓扑', '查看当前场站的设备和网络连接关系。', '尚未接入现场网络拓扑数据。'],
  DigitalFarm: ['数字风场', '查看当前风场的机位与场区。', '尚未接入机位和地形数据。'],
  Simulation: ['模型总览', '查看部件、整机和电场模型。', '尚未接入模型清单。'],
  ComponentModel: ['部件建模', '管理部件级模型。', '尚未接入部件模型。'],
  TurbineModel: ['整机建模', '管理风机整机模型。', '尚未接入整机模型。'],
  FarmModel: ['电场建模', '管理电场级模型。', '尚未接入电场模型。'],
  SimulationOptimization: ['仿真优化', '查看模型的仿真与优化任务。', '尚未接入仿真计算。'],
} as const

export function workspacePreview(page: PageId) {
  return Object.prototype.hasOwnProperty.call(workspacePreviews, page)
    ? workspacePreviews[page as keyof typeof workspacePreviews]
    : undefined
}

const adminWorkspace = {
  id: 'admin',
  label: 'Admin',
  sections: [
    {
      label: '运行与运维',
      pages: [
        ['Overview', '系统监控'],
        ['Modules', '模块状态与启停'],
        ['Deployment', '系统部署'],
        ['Debug', '系统诊断'],
        ['Pipeline', '数据治理'],
        ...taskPages.slice(1),
        ['DataLineage', '数据血缘'],
        ['Users', '用户管理'],
        ['Audit', '操作审计'],
        ['SystemHealth', '系统健康'],
        ['Logs', '运行日志'],
      ],
    },
    {
      label: '系统配置',
      pages: [
        ['Reload', '配置更新'],
        ['Settings', '系统设置'],
        ['Config', '系统配置'],
      ],
    },
  ],
} as const

export const workspaces = [
  {
    id: 'monitoring',
    label: '设备监控',
    sections: [
      {
        label: '设备监控',
        pages: [
          ['DeviceMonitor', '设备总览'],
          ['DeviceFaults', workspacePreviews.DeviceFaults[0]],
          ['ProductionReports', workspacePreviews.ProductionReports[0]],
          ['WindSolarResources', workspacePreviews.WindSolarResources[0]],
          ['MaintenanceOrders', workspacePreviews.MaintenanceOrders[0]],
          ['ElectricalTopology', workspacePreviews.ElectricalTopology[0]],
          ['NetworkTopology', workspacePreviews.NetworkTopology[0]],
        ],
      },
    ],
  },
  {
    id: 'benefits',
    label: '运营效益',
    sections: [
      {
        label: '运营效益',
        pages: benefitPages.map(([id, label]) => [id, label] as const),
      },
    ],
  },
  {
    id: 'energy',
    label: '能量管理',
    sections: [
      {
        label: 'EnergyManager',
        pages: [
          ['EnergyControl', '控制台'],
          ['EnergyParameters', '控制参数'],
          ['EnergyDebug', '运行调试'],
          ['EnergyResults', '运行评价'],
        ],
      },
    ],
  },
  {
    id: 'analysis',
    label: '数据探索',
    sections: [
      {
        label: '交互式分析',
        pages: [
          ['Explore', '数据工作台'],
          ['AnalysisMethods', '分析工具'],
          ...analysisThemes.map(([id, label]) => [id, label] as const),
        ],
      },
    ],
  },
  {
    id: 'simulation',
    label: '数字孪生',
    sections: [
      {
        label: '数字孪生',
        pages: [
          ['DigitalFarm', workspacePreviews.DigitalFarm[0]],
          ['Simulation', workspacePreviews.Simulation[0]],
          ['ComponentModel', workspacePreviews.ComponentModel[0]],
          ['TurbineModel', workspacePreviews.TurbineModel[0]],
          ['FarmModel', workspacePreviews.FarmModel[0]],
          ['SimulationOptimization', workspacePreviews.SimulationOptimization[0]],
        ],
      },
    ],
  },
  adminWorkspace,
] as const

export type Workspace = (typeof workspaces)[number]
export type WorkspaceId = Workspace['id']
export type PageId =
  | Workspace['sections'][number]['pages'][number][0]
  | (typeof toolCategories)[number]['id']
  | 'TaskConfig'

const workspaceBeforeFarm = new Set<PageId>(['Config', 'Debug', 'Users', 'Audit'])
export function previewPageAvailable(workspace: WorkspaceId, page: PageId, hasFarm: boolean) {
  return hasFarm || (workspace === 'admin' && workspaceBeforeFarm.has(page))
}
export function previewRoute(hash: string, hasFarm: boolean) {
  const next = resolveAdminPreviewLocation(hash)
  const retiredResources = /^#\/?admin\/Config\/resources(?:\/|$)/.test(hash)
  if (retiredResources || !previewPageAvailable(next.workspace.id, next.page, hasFarm))
    return { target: resolveAdminPreviewLocation('#/admin/Config'), redirect: true }
  return { target: next, redirect: false }
}

export function defaultPage(workspace: Workspace): PageId {
  return workspace.sections[0].pages[0][0]
}

export function resolveLocation(hash: string): { workspace: Workspace; page: PageId } {
  const [id, page] = hash.replace(/^#\/?/, '').split('/')
  const workspaceId =
    id === 'tasks'
      ? ['DeviceMonitor', 'DeviceControl'].includes(page ?? '')
        ? 'monitoring'
        : 'admin'
      : id
  const targetPage =
    id === 'tasks' && !page
      ? 'Pipeline'
      : id === 'analysis' && page === 'AnalysisLoad'
        ? 'AnalysisRegime'
        : page
  const workspace = workspaces.find((item) => item.id === workspaceId) ?? adminWorkspace
  if (workspace.id === 'analysis') {
    const tool = toolCategories.find(({ id }) => id === targetPage)
    if (tool || targetPage === 'AnalysisMethods' || targetPage === 'ToolSpecialty')
      return { workspace, page: (tool ?? toolCategories[0]).id }
  }

  if (workspace.id === 'admin' && targetPage === 'TaskConfig')
    return { workspace, page: targetPage }

  const match = workspace.sections
    .flatMap((group) => [...group.pages] as readonly (readonly [PageId, string])[])
    .find(([key]) => key === targetPage)
  return { workspace, page: match?.[0] ?? defaultPage(workspace) }
}
