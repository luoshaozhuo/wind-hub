<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { useMutation, useQuery, useQueryClient } from '@tanstack/vue-query'
import { ElMessage, ElMessageBox } from 'element-plus'
import { overviewApi } from '../api/workbench'
import type { Lifecycle, Selection } from '../domain/overview'
import { canOperateUnit, getHostReachability } from '../domain/overview'
import HostDeployment from '../components/overview/HostDeployment.vue'
import CommunicationMap from '../components/overview/CommunicationMap.vue'
import OverviewInspector from '../components/overview/OverviewInspector.vue'

const key = ['workbench', 'overview'] as const
const cache = useQueryClient()
const { data, isPending, error, refetch } = useQuery({
  queryKey: key,
  queryFn: overviewApi.snapshot,
  retry: false,
})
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
  mutationFn: ({ id, action }: { id: string; action: Lifecycle }) =>
    overviewApi.operate(id, action),
  onSuccess: (result, input) => {
    ElMessage.success('Mock 操作已完成')
    cache.setQueryData(key, result)
    void cache.invalidateQueries({ queryKey: ['workbench', 'overview-logs', input.id] })
  },
  onError: (err) => ElMessage.error(err.message),
})
const busy = computed(() => operation.isPending.value || confirming.value)
const confirming = ref(false)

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
  if (!current || busy.value || !unitHostReachable.value || !canOperateUnit(current, action)) return
  const mark = selectionGeneration
  if (action !== 'start') {
    confirming.value = true
    try {
      await ElMessageBox.confirm(
        action === 'delete'
          ? `确认删除 ${current.title} 的已停止实例？仅影响 Mock 预览，不删除数据。`
          : `确认${action === 'stop' ? '停止' : '部署'} ${current.title}？仅影响 Mock 预览。`,
        '确认操作',
        {
          type: 'warning',
          confirmButtonText: '确认',
          cancelButtonText: '返回',
        },
      )
    } catch {
      return
    } finally {
      confirming.value = false
    }
  }
  if (
    mark !== selectionGeneration ||
    !unitHostReachable.value ||
    !canOperateUnit(unit.value, action)
  )
    return
  operation.mutate({ id: current.id, action })
}
</script>

<template>
  <section class="system-overview">
    <header class="overview-title">
      <h1 class="app-section-title">系统总览</h1>
      <p class="app-caption">从部署或通信视图选择对象，查看详情。</p>
    </header>
    <el-alert v-if="error" :title="error.message" type="error" :closable="false">
      <el-button size="small" @click="refetch()">重试</el-button>
    </el-alert>
    <el-skeleton v-else-if="isPending" animated />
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
        @close="close()"
        @operate="run"
      />
    </div>
  </section>
</template>

<style src="../styles/overview.css"></style>
