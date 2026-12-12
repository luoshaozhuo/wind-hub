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

export function legacyConfigurationTab(page: string) {
  switch (page) {
    case 'Pipeline':
      return 'device-types'
    case 'Points':
      return 'points'
    case 'Devices':
      return 'devices'
    case 'Tasks':
      return 'collect'
    case 'Sinks':
      return 'delivery'
    default:
      return null
  }
}

export const benefitPages = [
  ['BenefitOverview', '效益总览', '风场及设备 CRPV 综合评估'],
  ['BenefitCost', '成本分析', '投资成本、运营成本、维护成本'],
  ['BenefitRisk', '风险分析', '设备失效、疲劳损伤、寿命消耗'],
  ['BenefitPerformance', '绩效分析', '发电量、可利用率、运行效率'],
  ['BenefitValue', '价值分析', '净收益、剩余价值、全生命周期价值'],
  ['BenefitOptimization', '策略优化', 'CRPV 多目标权衡与运营策略优化'],
] as const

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
    sections: [{ label: '设备监控', pages: [['DeviceMonitor', '设备监控']] }],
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
          ['EnergyDebug', '运行调试'],
          ['EnergyControl', '控制台'],
          ['EnergyResults', '效果分析'],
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
    sections: [{ label: '数字孪生', pages: [['Simulation', '工作区总览']] }],
  },
  adminWorkspace,
] as const

export type Workspace = (typeof workspaces)[number]
export type WorkspaceId = Workspace['id']
export type PageId =
  Workspace['sections'][number]['pages'][number][0] | (typeof toolCategories)[number]['id']

export function defaultPage(workspace: Workspace): PageId {
  return workspace.sections[0].pages[0][0]
}

export function resolveLocation(hash: string) {
  const [id, page] = hash.replace(/^#\/?/, '').split('/')
  const workspaceId = id === 'tasks' ? (page === 'DeviceMonitor' ? 'monitoring' : 'admin') : id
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

  const match = workspace.sections
    .flatMap((group) => [...group.pages] as readonly (readonly [PageId, string])[])
    .find(([key]) => key === targetPage)
  return { workspace, page: match?.[0] ?? defaultPage(workspace) }
}
