export const workspaces = [
  {
    id: 'admin',
    label: 'Admin',
    sections: [
      {
        label: '运行与运维',
        pages: [
          ['Overview', '系统总览'],
          ['Modules', '模块状态与启停'],
          ['Deployment', '系统部署'],
          ['Debug', '系统诊断'],
          ['SystemHealth', '系统健康'],
          ['Logs', '运行日志'],
        ],
      },
      {
        label: '系统配置',
        pages: [
          ['Reload', '配置更新'],
          ['Settings', '系统设置'],
          ['Config', '配置文件'],
        ],
      },
    ],
  },
  {
    id: 'tasks',
    label: '任务管理',
    sections: [
      {
        label: '数据链路',
        pages: [
          ['Pipeline', '链路总览'],
          ['Devices', '接入设备'],
          ['Points', '测点配置'],
          ['Tasks', '采集任务'],
          ['Sinks', '分发任务'],
          ['Storage', '落库状态'],
          ['Quality', '数据质量'],
        ],
      },
    ],
  },
  {
    id: 'monitoring',
    label: '设备监控',
    sections: [{ label: '设备监控', pages: [['DeviceMonitor', '设备监控']] }],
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
    label: '数据分析',
    sections: [
      {
        label: '交互式分析',
        pages: [
          ['Explore', '数据查询与导出'],
          ['AnalysisMethods', '分析方法'],
        ],
      },
    ],
  },
  {
    id: 'simulation',
    label: '仿真与建模',
    sections: [{ label: '仿真与建模', pages: [['Simulation', '工作区总览']] }],
  },
] as const

export type Workspace = (typeof workspaces)[number]
export type WorkspaceId = Workspace['id']
export type PageId = Workspace['sections'][number]['pages'][number][0]

export function defaultPage(workspace: Workspace): PageId {
  return workspace.sections[0].pages[0][0]
}

export function resolveLocation(hash: string) {
  const [id, page] = hash.replace(/^#\/?/, '').split('/')
  const workspaceId = id === 'tasks' && page === 'DeviceMonitor' ? 'monitoring' : id
  const workspace = workspaces.find((item) => item.id === workspaceId) ?? workspaces[0]
  const match = workspace.sections
    .flatMap((group) => [...group.pages] as readonly (readonly [PageId, string])[])
    .find(([key]) => key === page)
  return { workspace, page: match?.[0] ?? defaultPage(workspace) }
}
