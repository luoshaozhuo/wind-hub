import { configTables, type Table } from '../native-config/catalog'
import type { TaskConfigTab } from './workspaces'

export const destinations = {
  project: ['基本配置 → 项目设定', 'Config'],
  devices: ['基本配置 → 配置关系图 → 设备实例', 'Devices'],
  groups: ['基本配置 → 配置关系图 → 设备分组', 'Config/map/groups'],
  pointGroups: ['基本配置 → 配置关系图 → 测点分组', 'Config/map/pointGroups'],
  points: ['基本配置 → 配置关系图 → 点表', 'Points'],
  services: ['系统监控 → 服务配置', 'Overview/services'],
  deployment: ['系统监控 → 应用部署', 'Overview/deployment'],
  collection: ['任务管理 → 采集任务', 'TaskConfig/collect'],
  gateway: ['任务管理 → 网关任务', 'TaskConfig/gateway'],
  outputs: ['任务管理 → 输出目标', 'TaskConfig/outputs'],
} as const
export type Destination = keyof typeof destinations
type Dependency = [Table, Destination]
const requirements: Record<Exclude<TaskConfigTab, 'evaluation'>, Dependency[]> = {
  collect: [
    ['serv_collector', 'services'],
    ['dev_group', 'groups'],
    ['pt_group', 'pointGroups'],
  ],
  delivery: [
    ['serv_sink', 'services'],
    ['task_collector', 'collection'],
    ['inst_sink', 'outputs'],
  ],
  gateway: [
    ['serv_gateway', 'services'],
    ['inst_device', 'devices'],
  ],
  commander: [
    ['serv_commander', 'services'],
    ['inst_device', 'devices'],
    ['task_gateway', 'gateway'],
  ],
  generator: [['serv_data_generator', 'services']],
}
export const taskDependencies = [
  ...new Set(
    Object.values(requirements)
      .flat()
      .map(([table]) => table),
  ),
]
export function missingDependencies(
  task: keyof typeof requirements,
  counts: Partial<Record<Table, number>>,
) {
  return requirements[task]
    .filter(([key]) => counts[key] === 0)
    .map(([key, to]) => ({ key, to, name: configTables[key] }))
}
