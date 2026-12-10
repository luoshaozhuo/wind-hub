<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { useMutation, useQuery, useQueryClient } from '@tanstack/vue-query'
import { Refresh } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { ApiError } from '../api/client'
import { overviewApi } from '../api/workbench'
import {
  canOperateUnit,
  getHostReachability,
  type Lifecycle,
  type Runtime,
  type Selection,
} from '../domain/overview'
import HostDeployment from '../components/overview/HostDeployment.vue'
import CommunicationMap from '../components/overview/CommunicationMap.vue'
import OverviewInspector from '../components/overview/OverviewInspector.vue'

const key = ['workbench', 'overview'] as const
const cache = useQueryClient()
const activeOperation = ref<string | null>(null)
const refreshingForOperation = ref(false)
const confirming = ref(false)
const fastRecheck = ref(false)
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
const { data, dataUpdatedAt, isFetching, isPending, error, refetch } = useQuery({
  queryKey: key,
  queryFn: ({ signal }) => overviewApi.snapshot(signal),
  retry: false,
  refetchInterval: computed(() =>
    activeOperation.value || confirming.value || refreshingForOperation.value
      ? false
      : fastRecheck.value
        ? 2500
        : 10_000,
  ),
  refetchIntervalInBackground: true,
})
watch(
  data,
  (snapshot) => {
    fastRecheck.value = snapshot?.units.some((entry) => entry.health?.summary === '待复检') ?? false
  },
  { immediate: true },
)
const view = ref('deployment')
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
const endpoint = computed(() =>
  selected.value?.kind === 'endpoint'
    ? data.value?.endpoints.find(({ id }) => id === selected.value?.id)
    : undefined,
)
const logsId = computed(() => unit.value?.id ?? '')
const logsKey = computed(() => ['workbench', 'overview-logs', logsId.value] as const)
const logs = useQuery({
  queryKey: logsKey,
  queryFn: ({ queryKey }) => overviewApi.logs(queryKey[2]),
  enabled: computed(() => !!logsId.value),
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
        <h1 class="app-section-title">系统总览</h1>
        <p class="app-body">从部署或通信视图选择对象，查看详情。</p>
      </div>
      <div class="overview-toolbar app-actions">
        <span v-if="dataUpdatedAt" class="app-caption"
          >最近刷新 {{ new Date(dataUpdatedAt).toLocaleTimeString() }}</span
        >
        <el-button :icon="Refresh" :loading="isFetching" :disabled="busy" @click="refetch()"
          >刷新</el-button
        >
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
      <el-tabs v-model="view" class="overview-tabs" aria-label="总览视图">
        <el-tab-pane label="部署" name="deployment" lazy>
          <HostDeployment :data="data" :selection="selected" @select="select" />
        </el-tab-pane>
        <el-tab-pane label="通信" name="communication" lazy>
          <CommunicationMap :data="data" :selection="selected" @select="select" />
        </el-tab-pane>
      </el-tabs>
      <OverviewInspector
        :open="!!(host || unit || endpoint)"
        :host="host"
        :unit-host-reachability="unitHostReachability"
        :unit="unit"
        :endpoint="endpoint"
        :logs="logs.data.value"
        :log-pending="logs.isFetching.value"
        :log-error="logs.isError.value"
        :pending="busy"
        :operation-blocked="selectedBlocked"
        :status-refreshing="isFetching"
        @close="close()"
        @operate="run"
        @refresh="refetch()"
      />
    </div>
  </section>
</template>

<style src="../styles/overview.css"></style>
