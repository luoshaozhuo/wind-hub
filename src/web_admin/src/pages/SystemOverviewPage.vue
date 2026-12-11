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
import DeploymentPlanner from '../components/overview/DeploymentPlanner.vue'
import DeploymentPlanLinks from '../components/overview/DeploymentPlanLinks.vue'
import {
  deploymentHost,
  roleForUnit,
  readDeployment,
  saveDeployment,
  type DeploymentDraft,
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
  install: 'running',
  start: 'running',
  stop: 'stopped',
  delete: 'not-installed',
}
const verb: Record<Lifecycle, string> = {
  install: '部署并启动',
  start: '启动',
  stop: '停止',
  delete: '删除',
}
const { data, dataUpdatedAt, isPending, error, refetch } = useQuery({
  queryKey: key,
  queryFn: ({ signal }) => overviewApi.snapshot(signal),
  retry: false,
  refetchInterval: computed(() =>
    activeOperation.value || refreshingForOperation.value ? false : OVERVIEW_REFRESH_MS,
  ),
  refetchIntervalInBackground: true,
})
const view = ref('deployment')
const planner = ref<InstanceType<typeof DeploymentPlanner>>()
const deployment = ref(readDeployment())
const audit = useAuditPreview()
const account = useAccountPreview()
function updateDeployment(value: DeploymentDraft) {
  const added = value.registered.find(
    ({ hostname }) => !deployment.value.registered.some((host) => host.hostname === hostname),
  )
  deployment.value = value
  const persisted = saveDeployment(value)
  audit.record({
    actor: account.current?.name ?? '演示会话',
    category: '部署',
    action: added ? '登记主机' : '保存部署计划',
    target: added?.hostname ?? deploymentHost.hostname,
    result: persisted ? '成功' : '部分完成',
  })
  if (!persisted) ElMessage.warning('仅保存在当前页面，刷新后不会保留。')
  else ElMessage.success(added ? '已登记，未分配部署模块。' : 'Mock 计划已保存，运行状态不变。')
}
async function editPlan(id: string) {
  close()
  view.value = 'deployment'
  await nextTick()
  planner.value?.openPlan(roleForUnit(id))
}
const selected = ref<Selection | null>(null)
let selectionGeneration = 0
const host = computed(() =>
  selected.value?.kind === 'host'
    ? data.value?.hosts.find(({ id }) => id === selected.value?.id)
    : undefined,
)
const unit = computed(() =>
  selected.value?.kind === 'unit'
    ? data.value?.units.find(({ id }) => id === selected.value?.id)
    : undefined,
)
const unitHostReachability = computed(() =>
  getHostReachability(data.value?.hosts ?? [], unit.value?.hostId),
)
const unitHostReachable = computed(() => unitHostReachability.value === 'reachable')
const outsidePlan = computed(
  () =>
    !!unit.value?.manageable &&
    !deployment.value.plan.roles.some((role) => role === roleForUnit(unit.value!.id)),
)
const endpoint = computed(() =>
  selected.value?.kind === 'endpoint'
    ? data.value?.endpoints.find(({ id }) => id === selected.value?.id)
    : undefined,
)
const logsId = computed(() => unit.value?.id ?? '')
const logsKey = computed(() => ['workbench', 'overview-logs', logsId.value] as const)
const logs = useQuery({
  queryKey: logsKey,
  queryFn: ({ queryKey, signal }) => overviewApi.logs(queryKey[2], signal),
  enabled: computed(() => !!logsId.value),
  refetchInterval: computed(() =>
    logsId.value && unitHostReachable.value ? OVERVIEW_REFRESH_MS : false,
  ),
  refetchIntervalInBackground: true,
  retry: false,
  staleTime: 0,
  gcTime: 0,
})
const operation = useMutation({
  mutationFn: ({ id, action }: { id: string; action: Lifecycle; label: string }) =>
    overviewApi.operate(id, action),
  onMutate: async ({ id }) => {
    activeOperation.value = id
    await cache.cancelQueries({ queryKey: key })
  },
  onSuccess: (result, input) => {
    const runtime = result.units.find(({ id }) => id === input.id)?.runtime
    ElMessage.success(runtime === 'running' ? 'Mock 进程已启动，健康状态待复检' : 'Mock 操作已完成')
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
  if (sameUnit) void logs.refetch()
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
    (outsidePlan.value && (action === 'install' || action === 'start')) ||
    !canOperateUnit(current, action)
  )
    return
  const mark = selectionGeneration
  const label = current.hostId + ' / ' + current.hostname
  const details: Record<Lifecycle, string> = {
    install: '部署会同时启动该实例。',
    start: '启动后会重新检查模块健康。',
    stop: '该实例会停止处理数据或命令，不会自动停止其他模块。',
    delete: '只删除已停止的 Mock 实例，不清理数据。',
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
    const fresh = latest.data.units.find(({ id }) => id === current.id)
    if (
      !fresh ||
      getHostReachability(latest.data.hosts, fresh.hostId) !== 'reachable' ||
      !canOperateUnit(fresh, action)
    ) {
      ElMessage.warning('对象状态已变化，未执行操作。')
      return
    }
    operation.mutate({ id: current.id, action, label })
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
          <DeploymentPlanner
            ref="planner"
            :model-value="deployment"
            :data="data"
            :selection="selected"
            :busy="busy"
            @update:model-value="updateDeployment"
            @select="select"
          />
        </el-tab-pane>
        <el-tab-pane label="通信" name="communication" lazy>
          <div class="workbench-stack">
            <DeploymentPlanLinks :plan="deployment.plan" />
            <CommunicationMap :data="data" :selection="selected" @select="select" />
          </div>
        </el-tab-pane>
      </el-tabs>
      <OverviewInspector
        :open="!!(host || unit || endpoint)"
        :host="host"
        :unit-host-reachability="unitHostReachability"
        :unit="unit"
        :endpoint="endpoint"
        :logs="logs.data.value"
        :log-pending="logs.isPending.value"
        :log-error="logs.isError.value"
        :pending="busy"
        :operation-blocked="selectedBlocked"
        :outside-plan="outsidePlan"
        @edit-plan="editPlan"
        @close="close()"
        @operate="run"
      />
    </div>
  </section>
</template>

<style src="../styles/overview.css"></style>
