import type { Compose } from './composeDeployment'
import { currentPlanLinks, peerName } from './deploymentPlan'
import { addressText, pointOrigin, pointsOfTable } from './points'
import { routeKind, servicePlan } from './serviceLinks'
import type {
  DeviceInst,
  DeviceModelDef,
  PointDef,
  PointTableDef,
  SinkDef,
  TaskDef,
  UnitDef,
} from './types'

export type LineageData = LineageSnapshot & {
  devices: DeviceInst[]
  links: ReturnType<typeof plannedDataLinks>
}
interface LineageSnapshot {
  deviceModels: DeviceModelDef[]
  pointTables: PointTableDef[]
  points: Record<string, PointDef[]>
  units: Record<string, UnitDef>
  tasks: TaskDef[]
  sinks: SinkDef[]
}

const numericalTypes = /^(float(32|64)|u?int(8|16|32|64))$/

export function pointMethod(point: PointDef) {
  if (point.data_type === 'bool')
    return { name: '布尔值直通', description: '解码后的状态直接映射到业务点，不应用比例或偏移。' }
  if (numericalTypes.test(point.data_type))
    return {
      name: '线性换算',
      description: '业务值 = 解码值 × ' + point.scale + ' + (' + point.offset + ')',
    }
  return { name: '未确认', description: '配置未注明适用于此类型的数值换算规则。' }
}

export function tracePoint(config: LineageSnapshot, device: DeviceInst, pointId: string) {
  const model = config.deviceModels.find(({ id }) => id === device.model)
  const table = model && config.pointTables.find(({ id }) => id === model.point_table)
  if (!model || !table) return
  const point = pointsOfTable(config, table.id).find((p) => p.point_id === pointId)
  if (!point) return

  const address = point.address as Record<string, unknown>
  const route =
    model.protocol === 'iec104'
      ? [
          address.ca == null ? '' : 'CA ' + address.ca,
          address.ioa == null ? '' : 'IOA ' + address.ioa,
          address.type_id == null ? '' : String(address.type_id),
        ]
          .filter(Boolean)
          .join(' · ')
      : addressText(model.protocol, point)
  const tasks = config.tasks
    .filter(
      (task) =>
        (task.device
          ? task.device === device.device_id
          : Boolean(task.device_group && task.device_group === device.device_group)) &&
        point.point_groups.includes(task.point_group),
    )
    .map((task) => ({
      id: task.task_id,
      group: task.point_group,
      interval: task.interval,
      status: !device.enabled
        ? '设备停用'
        : !task.enabled
          ? '任务停用'
          : task.valid === false
            ? '配置未通过'
            : '任务启用',
      destinations: [...new Set(task.sinks)].map((id) => {
        const target = config.sinks.find((sink) => sink.name === id)
        return {
          id,
          type: target?.type ?? '',
          status: !target ? '未登记' : target.enabled ? '已配置' : '已停用',
        }
      }),
    }))

  return {
    model,
    table,
    point,
    route: route.trim() || '未配置',
    origin: pointOrigin(config, table.id, point.point_id),
    method: pointMethod(point),
    unit: config.units[point.unit]?.symbol || (point.unit === 'none' ? '无量纲' : point.unit),
    tasks,
  }
}

export function plannedDataLinks(compose: Compose, seeded: boolean) {
  return currentPlanLinks(servicePlan(compose, seeded))
    .filter((link) => link.from !== 'configuration' && routeKind(link) === 'data')
    .map((link) => ({ from: peerName(link.from), to: peerName(link.to), relation: link.label }))
}
