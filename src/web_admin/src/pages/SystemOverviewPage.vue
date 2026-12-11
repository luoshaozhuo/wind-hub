<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { useMutation, useQuery, useQueryClient } from '@tanstack/vue-query'
import { ElMessage, ElMessageBox } from 'element-plus'
import { ApiError } from '../api/client'
import { overviewApi } from '../api/workbench'
import {
  canOperateUnit,
  getHostReachability,
  OVERVIEW_REFRESH_MS,
  type Lifecycle,
  type Runtime,
  type Selection,
} from '../domain/overview'
import ComposeDeploymentGrid from '../components/overview/ComposeDeploymentGrid.vue'
import ComposeModuleLinks from '../components/overview/ComposeModuleLinks.vue'
import DeploymentPlanLinks from '../components/overview/DeploymentPlanLinks.vue'
import {
  definitions,
  hostStatus,
  projectOverview,
  readCompose,
  roleOf,
  saveCompose,
  type Compose,
} from '../domain/composeDeployment'
import {
  defaultDeployment,
  deploymentRoles,
  trimPlanLinks,
  type DeploymentPlan,
} from '../domain/deploymentPlan'
import { useAuditPreview } from '../stores/auditPreview'
import { useAccountPreview } from '../stores/accountPreview'
import CommunicationMap from '../components/overview/CommunicationMap.vue'
import OverviewInspector from '../components/overview/OverviewInspector.vue'

const key = ['workbench', 'overview'] as const
const cache = useQueryClient()
const activeOperation = ref<string | null>(null)
const refreshingForOperation = ref(false)
const confirming = ref(false)
const uncertain = ref<Record<string, { target: Runtime; label: string }>>({})
const resultRuntime: Record<Lifecycle, Runtime> = {
  install: 'stopped',
  start: 'running',
  stop: 'stopped',
  delete: 'not-installed',
}
const verb: Record<Lifecycle, string> = {
  install: '安装',
  start: '启动',
  stop: '停止',
  delete: '删除',
}
const {
  data: observations,
  dataUpdatedAt,
  isPending,
  error,
  refetch,
} = useQuery({
  queryKey: key,
  queryFn: ({ signal }) => overviewApi.snapshot(signal),
  retry: false,
  refetchInterval: computed(() =>
    activeOperation.value || refreshingForOperation.value ? false : OVERVIEW_REFRESH_MS,
  ),
  refetchIntervalInBackground: true,
})
const view = ref('deployment')
const compose = ref(readCompose())
const audit = useAuditPreview()
const account = useAccountPreview()
const data = computed(() =>
  observations.value
    ? projectOverview(
        observations.value,
        compose.value,
        new Date(dataUpdatedAt.value).toISOString(),
      )
    : undefined,
)
const plan = computed<DeploymentPlan>(() => {
  const defs = definitions(compose.value)
  const assigned = compose.value.nodes
    .flatMap((node) => node.services)
    .map((id) => roleOf(id, defs[id]!))
  const roles = deploymentRoles.map(([role]) => role).filter((role) => assigned.includes(role))
  const options = compose.value.doc['x-wind-hub-links']
  const links = Array.isArray(options)
    ? options.filter((row): row is string => typeof row === 'string')
    : defaultDeployment().plan.links
  return { roles, links: trimPlanLinks({ roles, links }) }
})
function storeCompose(value: Compose, action: string, target: string) {
  compose.value = value
  const stored = saveCompose(value)
  audit.record({
    actor: account.current?.name ?? '演示会话',
    category: '部署',
    action,
    target,
    result: stored ? '成功' : '部分完成',
  })
  if (!stored) ElMessage.warning('浏览器无法保留文件，本页中的更改仍可导出。')
}
const communicationRole = ref('')
function editPlan() {
  const current = unit.value
  if (!current) return
  const def = definitions(compose.value)[current.hostname]
  if (def) communicationRole.value = roleOf(current.hostname, def)
  close()
}
function updateLinks(links: string[]) {
  storeCompose(
    { ...compose.value, doc: { ...compose.value.doc, 'x-wind-hub-links': links } },
    '更新通信规划',
    communicationRole.value,
  )
  communicationRole.value = ''
}
const selected = ref<Selection | null>(null)
let selectionGeneration = 0
const host = computed(() =>
  selected.value?.kind === 'host'
    ? data.value?.hosts.find(({ id }) => id === selected.value?.id)
    : undefined,
)
const hostCheck = computed(() => {
  if (!host.value) return
  const state = hostStatus({ hostname: host.value.id, address: host.value.address })
  return {
    ping: state === 'offline' ? '未响应' : '通过',
    ssh: state === 'ready' ? '通过' : state === 'ssh' ? '不可用' : '未连接',
    docker: state === 'ready' ? '可访问' : '未核验',
  }
})
async function removeAssignment() {
  const item = unit.value
  if (!item || busy.value) return
  try {
    await ElMessageBox.confirm(
      '从 ' + item.hostId + ' 的 Compose 分配中移除 ' + item.title + '？不会停止或删除服务。',
      '移出部署清单',
      { type: 'warning', confirmButtonText: '移出清单', cancelButtonText: '取消' },
    )
  } catch {
    return
  }
  storeCompose(
    {
      ...compose.value,
      nodes: compose.value.nodes.map((node) =>
        node.hostname === item.hostId
          ? { ...node, services: node.services.filter((name) => name !== item.hostname) }
          : node,
      ),
    },
    '移出部署清单',
    item.hostId + ' / ' + item.hostname,
  )
  close()
}
const unit = computed(() =>
  selected.value?.kind === 'unit'
    ? data.value?.units.find(({ id }) => id === selected.value?.id)
    : undefined,
)
const unitHostReachability = computed(() =>
  getHostReachability(data.value?.hosts ?? [], unit.value?.hostId),
)
const unitHostReachable = computed(() => unitHostReachability.value === 'reachable')
const endpoint = computed(() =>
  selected.value?.kind === 'endpoint'
    ? data.value?.endpoints.find(({ id }) => id === selected.value?.id)
    : undefined,
)
const logsId = computed(() => unit.value?.id ?? '')
const logsKey = computed(() => ['workbench', 'overview-logs', logsId.value] as const)
const logs = useQuery({
  queryKey: logsKey,
  queryFn: ({ queryKey, signal }) => overviewApi.instanceLogs(queryKey[2], signal),
  enabled: computed(
    () => !!logsId.value && unitHostReachable.value && unit.value?.runtime !== 'unknown',
  ),
  refetchInterval: computed(() =>
    logsId.value && unitHostReachable.value ? OVERVIEW_REFRESH_MS : false,
  ),
  refetchIntervalInBackground: true,
  retry: false,
  staleTime: 0,
  gcTime: 0,
})
const operation = useMutation({
  mutationFn: ({
    id,
    address,
    action,
  }: {
    id: string
    address: string
    action: Lifecycle
    label: string
  }) => overviewApi.operateInstance(id, address, action),
  onMutate: async ({ id }) => {
    activeOperation.value = id
    await cache.cancelQueries({ queryKey: key })
  },
  onSuccess: (result, input) => {
    ElMessage.success('Mock ' + verb[input.action] + '完成')
    cache.setQueryData(key, result)
    void cache.invalidateQueries({ queryKey: ['workbench', 'admin'] })
    void cache.invalidateQueries({ queryKey: ['workbench', 'overview-logs', input.id] })
  },
  onError: (err, input) => {
    if (!(err instanceof ApiError) || err.status === 0 || err.status >= 500) {
      uncertain.value[input.id] = { target: resultRuntime[input.action], label: input.label }
      ElMessage.warning('操作结果待确认，不会自动重发。')
    } else {
      ElMessage.error(err.message)
    }
    void refetch()
  },
  onSettled: () => {
    activeOperation.value = null
  },
})
watch(dataUpdatedAt, () => {
  for (const [id, item] of Object.entries(uncertain.value)) {
    const current = data.value?.units.find((entry) => entry.id === id)
    if (
      !current ||
      getHostReachability(data.value?.hosts ?? [], current.hostId) !== 'reachable' ||
      current.runtime !== item.target
    )
      continue
    delete uncertain.value[id]
    void cache.invalidateQueries({ queryKey: ['workbench', 'admin'] })
    ElMessage.success(item.label + '：已核实当前状态')
  }
})
const busy = computed(
  () => operation.isPending.value || confirming.value || refreshingForOperation.value,
)
const selectedBlocked = computed(() =>
  error.value
    ? '状态暂不可刷新，恢复后才能操作。'
    : unit.value && uncertain.value[unit.value.id]
      ? '操作结果待确认，核实后才能继续。'
      : undefined,
)

function close() {
  if (!selected.value) return
  selected.value = null
  selectionGeneration++
}
async function select(selection: Selection) {
  selectionGeneration++
  const sameUnit = selection.kind === 'unit' && unit.value?.id === selection.id
  selected.value = selection
  await nextTick()
  if (sameUnit && unitHostReachable.value && unit.value?.runtime !== 'unknown') void logs.refetch()
}
watch(view, (tab) => {
  if (
    (tab === 'deployment' && selected.value?.kind === 'endpoint') ||
    (tab === 'communication' &&
      (selected.value?.kind === 'host' || selected.value?.id === 'data-generator'))
  )
    close()
})

async function run(action: Lifecycle) {
  const current = unit.value
  if (
    !current ||
    busy.value ||
    selectedBlocked.value ||
    !unitHostReachable.value ||
    !canOperateUnit(current, action)
  )
    return
  const mark = selectionGeneration
  const label = current.hostId + ' / ' + current.hostname
  const details: Record<Lifecycle, string> = {
    install: '安装后保持停止，要运行请另点启动。',
    start: '启动后会重新检查模块健康。',
    stop: '该实例会停止处理数据或命令，不会自动停止其他模块。',
    delete: '只删除已停止的 Mock 容器，保留部署清单和数据。',
  }
  confirming.value = true
  try {
    await ElMessageBox.confirm(
      '确认' + verb[action] + ' ' + label + '？' + details[action] + ' 仅影响 Mock 预览。',
      '确认操作',
      {
        type: action === 'stop' || action === 'delete' ? 'warning' : 'info',
        confirmButtonText: verb[action],
        confirmButtonType: action === 'stop' || action === 'delete' ? 'danger' : 'primary',
        cancelButtonText: '取消',
      },
    )
  } catch {
    return
  } finally {
    confirming.value = false
  }
  if (mark !== selectionGeneration) return
  refreshingForOperation.value = true
  try {
    const latest = await refetch({ cancelRefetch: false })
    if (!latest.isSuccess || !latest.data || mark !== selectionGeneration) return
    const refreshed = projectOverview(
      latest.data,
      compose.value,
      new Date(latest.dataUpdatedAt).toISOString(),
    )
    const fresh = refreshed.units.find(({ id }) => id === current.id)
    if (
      !fresh ||
      getHostReachability(refreshed.hosts, fresh.hostId) !== 'reachable' ||
      !canOperateUnit(fresh, action)
    ) {
      ElMessage.warning('对象状态已变化，未执行操作。')
      return
    }
    const address = refreshed.hosts.find((host) => host.id === fresh.hostId)?.address
    if (address) operation.mutate({ id: current.id, address, action, label })
  } finally {
    refreshingForOperation.value = false
  }
}
</script>

<template>
  <section class="system-overview">
    <header class="overview-title">
      <div class="overview-title-copy">
        <h1 class="app-section-title">系统监控</h1>
        <p class="app-body">从部署或通信视图选择对象，查看详情。</p>
      </div>
    </header>
    <el-alert
      v-if="error"
      class="overview-operation-notice"
      title="状态刷新失败。已显示的内容为上次结果。"
      type="warning"
      :closable="false"
      show-icon
    />
    <el-skeleton v-else-if="isPending" animated />
    <el-alert
      v-if="Object.keys(uncertain).length"
      class="overview-operation-notice"
      type="warning"
      :title="
        '结果待确认：' +
        Object.values(uncertain)
          .map(({ label }) => label)
          .join('、')
      "
      description="正在核对实际状态，不会自动重发操作。"
      :closable="false"
      show-icon
    />
    <div v-if="data" class="overview-canvas">
      <el-tabs v-model="view" class="overview-tabs" aria-label="系统监控视图">
        <el-tab-pane label="部署" name="deployment" lazy>
          <ComposeDeploymentGrid
            :plan="compose"
            :data="data"
            :refreshed-at="dataUpdatedAt"
            @save="storeCompose"
            @select="select"
          />
        </el-tab-pane>
        <el-tab-pane label="通信" name="communication" lazy>
          <div class="workbench-stack">
            <DeploymentPlanLinks :plan="plan" />
            <CommunicationMap :data="data" :selection="selected" @select="select" />
          </div>
        </el-tab-pane>
      </el-tabs>
      <ComposeModuleLinks
        v-if="communicationRole"
        :role="communicationRole"
        :plan="plan"
        @close="communicationRole = ''"
        @save="updateLinks"
      />
      <OverviewInspector
        :open="!!(host || unit || endpoint)"
        :host="host"
        :host-check="hostCheck"
        :can-remove-assignment="
          !!unit &&
          (unit.runtime === 'stopped' || unit.runtime === 'not-installed' || !unit.manageable)
        "
        @remove-assignment="removeAssignment"
        :unit-host-reachability="unitHostReachability"
        :unit="unit"
        :endpoint="endpoint"
        :logs="logs.data.value"
        :log-pending="logs.isPending.value"
        :log-error="logs.isError.value"
        :pending="busy"
        :operation-blocked="selectedBlocked"
        @edit-plan="editPlan"
        @close="close()"
        @operate="run"
      />
    </div>
  </section>
</template>

<style src="../styles/overview.css"></style>
