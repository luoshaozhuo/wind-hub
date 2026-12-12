<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { useMutation, useQuery, useQueryClient } from '@tanstack/vue-query'
import { ElMessage, ElMessageBox } from 'element-plus'
import { ApiError } from '../api/client'
import { overviewApi } from '../api/workbench'
import {
  canOperateUnit,
  displayRuntime,
  runtimeLabel,
  getHostReachability,
  getHostObservation,
  OVERVIEW_REFRESH_MS,
  type Lifecycle,
  type Runtime,
  type Selection,
} from '../domain/overview'
import ComposeDeploymentGrid from '../components/overview/ComposeDeploymentGrid.vue'
import ComposeModuleLinks from '../components/overview/ComposeModuleLinks.vue'
import {
  definitions,
  checkMockHost,
  hostStatus,
  projectOverview,
  readCompose,
  roleOf,
  saveCompose,
  type Compose,
  type Role,
} from '../domain/composeDeployment'
import { canvasLinks, canvasPeers, servicePlan } from '../domain/serviceLinks'
import { readLinkView, writeLinkView, type LinkView } from '../domain/linkViewCache'
import { projectDatabase } from '../mocks/projectDatabase'
import { useAuditPreview } from '../stores/auditPreview'
import { useAccountPreview } from '../stores/accountPreview'
import ServiceLinkCanvas from '../components/overview/ServiceLinkCanvas.vue'
import OverviewInspector from '../components/overview/OverviewInspector.vue'

const props = defineProps<{ siteId: string; seeded: boolean }>()
const farm = props.seeded ? '' : props.siteId
const key = ['workbench', 'overview', farm] as const
const cache = useQueryClient()
const activeOperation = ref<string | null>(null)
const refreshingForOperation = ref(false)
const confirming = ref(false)
const uncertain = ref<Record<string, { target: Runtime; label: string }>>({})
const resultRuntime: Record<Exclude<Lifecycle, 'install'>, Runtime> = {
  start: 'running',
  stop: 'stopped',
  delete: 'not-installed',
}
const verb: Record<Exclude<Lifecycle, 'install'>, string> = {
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
  queryFn: ({ signal }) => overviewApi.snapshot(signal, farm),
  retry: false,
  refetchInterval: computed(() =>
    activeOperation.value || refreshingForOperation.value ? false : OVERVIEW_REFRESH_MS,
  ),
  refetchIntervalInBackground: true,
})
const view = ref('deployment')
const compose = ref(readCompose(farm))
const audit = useAuditPreview()
const account = useAccountPreview()
const data = computed(() =>
  observations.value
    ? projectOverview(
        observations.value,
        compose.value,
        new Date(dataUpdatedAt.value).toISOString(),
        props.seeded,
      )
    : undefined,
)
const plan = computed(() => servicePlan(compose.value, props.seeded))
const lastLinkView = ref(readLinkView(farm))
const currentLinkView = computed<LinkView | undefined>(() => {
  const snapshot = data.value
  if (!snapshot || error.value) return
  return {
    nodes: canvasPeers(snapshot, compose.value).map(({ id, role, title, detail, endpoint }) => {
      const unit = snapshot.units.find((entry) => entry.id === id)
      const remote = snapshot.endpoints.find((entry) => entry.id === id)
      const runtime = unit
        ? displayRuntime(unit.runtime, getHostObservation(snapshot.hosts, unit.hostId))
        : undefined
      const status =
        runtime === 'unreachable'
          ? '主机通信异常'
          : runtime
            ? runtimeLabel[runtime]
            : remote
              ? remote.peers.filter((peer) => peer.state === 'reachable').length +
                '/' +
                remote.peers.length
              : ''
      return { id, role, title, detail, status, endpoint: !!endpoint }
    }),
    links: canvasLinks(compose.value, plan.value, snapshot).map(
      ({ id, from, to, kind, state }) => ({
        id,
        from,
        to,
        kind,
        state,
      }),
    ),
  }
})
const linkView = computed(() => currentLinkView.value ?? lastLinkView.value)
watch(
  currentLinkView,
  (snapshot) => {
    if (!snapshot) return
    lastLinkView.value = snapshot
    writeLinkView(farm, snapshot)
  },
  { immediate: true },
)
function storeCompose(value: Compose, action: string, target: string) {
  compose.value = value
  const stored = saveCompose(value, farm)
  audit.record({
    actor: account.current?.name ?? '演示会话',
    category: '部署',
    action,
    target,
    result: stored ? '成功' : '部分完成',
  })
  if (!stored) ElMessage.warning('浏览器无法保留文件，本页中的更改仍可导出。')
}
const communicationRole = computed(() => {
  const current = unit.value
  if (!current) return ''
  const def = definitions(compose.value)[current.hostname]
  return def ? roleOf(current.hostname, def) : ''
})
async function addInstance(hostname: string, address: string, role: Role) {
  const result = await overviewApi.addInstance(hostname, address, role, farm)
  compose.value = readCompose(farm)
  cache.setQueryData(key, result)
  audit.record({
    actor: account.current?.name ?? '演示会话',
    category: '部署',
    action: '添加并安装',
    target: hostname + ' / ' + role,
    result: '成功',
  })
  ElMessage.success('模块已添加并安装，可以启动。')
}
const selected = ref<Selection | null>(null)
let selectionGeneration = 0
onBeforeUnmount(() => selectionGeneration++)
const host = computed(() =>
  selected.value?.kind === 'host'
    ? data.value?.hosts.find(({ id }) => id === selected.value?.id)
    : undefined,
)
const hostCheck = computed(() => {
  if (!host.value) return
  const { ping, ssh, engine } = checkMockHost({
    hostname: host.value.id,
    address: host.value.address,
  })
  return {
    ping: ping ? '通过' : '未响应',
    ssh: ssh ? '通过' : ping ? '不可用' : '未检查',
    engine: { ready: '可用', missing: '未安装', unavailable: '不可用', unchecked: '未检查' }[
      engine
    ],
  }
})
const unit = computed(() =>
  selected.value?.kind === 'unit'
    ? data.value?.units.find(({ id }) => id === selected.value?.id)
    : undefined,
)
const unitHostReachability = computed(() =>
  getHostReachability(data.value?.hosts ?? [], unit.value?.hostId),
)
const unitHostBlockReason = computed(() => {
  const host = data.value?.hosts.find((host) => host.id === unit.value?.hostId)
  if (!host) return undefined
  const state = hostStatus({ hostname: host.id, address: host.address })
  return state === 'engine' ? '引擎不可用，不能控制；已观测状态仍可查看。' : undefined
})
const unitHostReachable = computed(() => unitHostReachability.value === 'reachable')
const unitObservation = computed(() =>
  getHostObservation(data.value?.hosts ?? [], unit.value?.hostId),
)
const unitObserved = computed(() => unitObservation.value === 'reachable')
const endpoint = computed(() =>
  selected.value?.kind === 'endpoint'
    ? data.value?.endpoints.find(({ id }) => id === selected.value?.id)
    : undefined,
)
const logsId = computed(() => unit.value?.id ?? '')
const logsKey = computed(() => ['workbench', 'overview-logs', farm, logsId.value] as const)
const logs = useQuery({
  queryKey: logsKey,
  queryFn: ({ queryKey, signal }) => overviewApi.instanceLogs(queryKey[3], signal, queryKey[2]),
  enabled: computed(
    () => !!logsId.value && unitObserved.value && unit.value?.runtime !== 'unknown',
  ),
  refetchInterval: computed(() =>
    logsId.value && unitObserved.value ? OVERVIEW_REFRESH_MS : false,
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
    action: Exclude<Lifecycle, 'install'>
    label: string
  }) => overviewApi.operateInstance(id, address, action, farm),
  onMutate: async ({ id }) => {
    activeOperation.value = id
    await cache.cancelQueries({ queryKey: key })
  },
  onSuccess: (result, input) => {
    if (input.action === 'delete') {
      compose.value = readCompose(farm)
      close()
    }
    audit.record({
      actor: account.current?.name ?? '演示会话',
      category: '部署',
      action: verb[input.action],
      target: input.label,
      result: '成功',
    })
    ElMessage.success('Mock ' + verb[input.action] + '完成')
    cache.setQueryData(key, result)
    void cache.invalidateQueries({ queryKey: ['workbench', 'admin'] })
    void cache.invalidateQueries({ queryKey: ['workbench', 'overview-logs', farm, input.id] })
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
      : unitHostBlockReason.value,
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
  if (sameUnit && unitObserved.value && unit.value?.runtime !== 'unknown') void logs.refetch()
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
  if (action === 'install') return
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
  const details: Record<Exclude<Lifecycle, 'install'>, string> = {
    start: '启动后会重新检查模块健康。',
    stop: '该实例会停止处理数据或命令，不会自动停止其他模块。',
    delete: '移除这个主机上的模块和部署分配，保留服务定义与数据。',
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
      props.seeded,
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
        <p class="app-body">按当前风场部署应用，查看运行状态与服务链路。</p>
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
    <el-skeleton v-else-if="isPending && !linkView" animated />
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
    <div v-if="data || linkView" class="overview-canvas">
      <el-tabs v-model="view" class="overview-tabs" aria-label="系统监控视图">
        <el-tab-pane label="应用部署" name="deployment" lazy>
          <ComposeDeploymentGrid
            v-if="data"
            :plan="compose"
            :database="projectDatabase(siteId, seeded)"
            :data="data"
            :refreshed-at="dataUpdatedAt"
            :refresh-failed="!!error"
            :add-instance="addInstance"
            @save="storeCompose"
            @select="select"
          />
          <el-skeleton v-else-if="isPending" animated />
        </el-tab-pane>
        <el-tab-pane label="链路设置" name="communication" lazy>
          <div class="workbench-stack">
            <ServiceLinkCanvas
              v-if="linkView"
              :snapshot="linkView"
              :cached="!currentLinkView"
              @select="select"
            />
          </div>
        </el-tab-pane>
      </el-tabs>
      <OverviewInspector
        v-if="data"
        :open="!!(host || unit || endpoint)"
        :host="host"
        :host-check="hostCheck"
        :unit-host-reachability="unitHostReachability"
        :unit-observation="unitObservation"
        :unit="unit"
        :endpoint="endpoint"
        :logs="logs.data.value"
        :log-pending="logs.isPending.value"
        :log-error="logs.isError.value"
        :pending="busy"
        :operation-blocked="selectedBlocked"
        @close="close()"
        @operate="run"
      >
        <template v-if="communicationRole && communicationRole !== 'configuration'" #communication>
          <ComposeModuleLinks
            :key="unit?.id"
            :role="communicationRole"
            :plan="plan"
            :compose="compose"
            :unit="unit"
            :units="data.units"
          />
        </template>
      </OverviewInspector>
    </div>
  </section>
</template>

<style src="../styles/overview.css"></style>
