<script setup lang="ts">
import ConfigurationHint from './ConfigurationHint.vue'
import { computed, ref, watch } from 'vue'
import {
  Aim,
  DataAnalysis,
  Connection,
  Download,
  Monitor,
  Platform,
  Promotion,
  Share,
  Upload,
  WindPower,
} from '@element-plus/icons-vue'
import type { Component } from 'vue'
import { useDrawerContent } from '../../composables/useDrawerContent'
import { getFarmDraft, workingFarmRows } from '../../native-config/configDraft'
import { type TaskConfigTab } from '../../domain/workspaces'
import PolicyEditor from '../../native-config/PolicyEditor.vue'
import { getConfigCounts, taskBindings } from '../../native-config/database'
import { taskDependencies, missingDependencies } from '../../domain/configurationGuide'
import { taskTable, type Table } from '../../native-config/catalog'
import { nativeDraft } from '../../native-config/store'
import NativeConfigTable from '../../native-config/NativeConfigTable.vue'
import ConfigDraftEditor from './ConfigDraftEditor.vue'
import NativeTaskPreview from './NativeTaskPreview.vue'
import TaskOutputCatalog from './TaskOutputCatalog.vue'
import TasksPage from '../../pages/TasksPage.vue'
import SinksPage from '../../pages/SinksPage.vue'

const props = defineProps<{
  farm: string
  base: string
  native: boolean
  task?: TaskConfigTab
  outputs?: boolean
}>()
const emit = defineEmits<{ choose: [task?: TaskConfigTab] }>()
const metadata: Record<
  TaskConfigTab,
  { title: string; details: string; icon: Component; x: number; y: number }
> = {
  evaluation: { title: '评价任务', details: '绑定评价规则与测点', icon: DataAnalysis, x: 4, y: 74 },
  generator: { title: '数据生成任务', details: '用场景生成模拟信号', icon: Platform, x: 0, y: 74 },
  collect: { title: '采集任务', details: '按设备与测点分组采集', icon: Download, x: 1, y: 209 },
  delivery: { title: '分发任务', details: '按任务路由输出数据', icon: Upload, x: 3, y: 209 },
  commander: { title: '指令任务', details: '绑定设备及指令通道', icon: Promotion, x: 1, y: 365 },
  gateway: { title: '网关任务', details: '配置网关与设备绑定', icon: Aim, x: 2, y: 365 },
}
type EndpointKey = 'outputs' | 'target'
type Endpoint = {
  title: string
  details: string
  icon: Component
  x: number
  y: number
  key?: EndpointKey
}
const endpoints: Endpoint[] = [
  { title: '现场设备 / 模拟源', details: '原始测点与接入协议', icon: WindPower, x: 0, y: 209 },
  { title: '消息代理', details: '采集到分发的中转', icon: Share, x: 2, y: 209 },
  {
    key: 'outputs',
    title: '输出目标',
    details: 'Sink 实例 · Redis、Kafka 等',
    icon: Monitor,
    x: 4,
    y: 209,
  },
  { key: 'target', title: '目标设备', details: '当前风场设备实例', icon: WindPower, x: 3, y: 365 },
]
const tasks = Object.keys(metadata) as TaskConfigTab[]
const endpoint = ref<EndpointKey>()
watch(
  () => props.outputs,
  (v) => {
    endpoint.value = v ? 'outputs' : undefined
  },
  { immediate: true },
)
const endpointInfo = computed(() =>
  endpoints.find((item) => item.key && item.key === endpoint.value),
)
const evaluationAvailable = computed(
  () =>
    props.native &&
    (nativeDraft.value?.version === '2.3.0' ||
      nativeDraft.value?.version === '2.4.0' ||
      nativeDraft.value?.version === '2.5.0'),
)
const drawerOpen = computed({
  get: () => !!(endpoint.value || props.task),
  set: (isOpen: boolean) => {
    if (isOpen) return
    endpoint.value = undefined
    if (props.task || props.outputs) emit('choose')
  },
})
function chooseTask(task: TaskConfigTab) {
  endpoint.value = undefined
  emit('choose', task)
}
watch([() => props.task, () => props.farm, () => props.native], () => {
  endpoint.value = props.outputs ? 'outputs' : undefined
})
const selection = computed(() => endpoint.value ?? props.task ?? '')
const dataReady = useDrawerContent(drawerOpen, selection)
const runtimeOpen = ref(false)
watch([selection, () => props.farm, () => props.native], () => {
  runtimeOpen.value = false
})
const showExample = computed(
  () =>
    !props.native &&
    !!props.farm &&
    props.farm === props.base &&
    (props.task === 'collect' || props.task === 'delivery'),
)
const compatible = computed(() => (!props.native ? getFarmDraft(props.farm) : undefined))
const legacyRows = computed(() => (!props.native ? workingFarmRows(props.farm) : undefined))
const totals = ref<Partial<Record<TaskConfigTab, number>>>({})
const dependencyCounts = ref<Partial<Record<Table, number>>>({})
const missing = computed(() =>
  props.native && props.task && props.task !== 'evaluation' && loaded.value && !countError.value
    ? missingDependencies(props.task, dependencyCounts.value)
    : [],
)
const countError = ref(false)
const loaded = ref(false)
watch(
  [nativeDraft, () => props.farm, () => props.native],
  async ([file, farm, native], _, onCleanup) => {
    let active = true
    onCleanup(() => {
      active = false
    })
    if (!native || !file) {
      totals.value = {}
      loaded.value = false
      return
    }
    countError.value = false
    loaded.value = false
    try {
      const next = await getConfigCounts(
        file,
        [...Object.values(taskTable), ...taskDependencies],
        farm,
      )
      if (active) {
        dependencyCounts.value = next
        totals.value = Object.fromEntries(
          Object.entries(taskTable).map(([id, table]) => [id, next[table]]),
        )
        loaded.value = true
      }
    } catch {
      if (active) countError.value = true
    }
  },
  { immediate: true },
)
const evaluationCount = ref<number | null>()
watch(
  [nativeDraft, () => props.farm, evaluationAvailable],
  async ([file, farm, available], _, cleanup) => {
    let active = true
    cleanup(() => {
      active = false
    })
    evaluationCount.value = undefined
    if (!available || !file) return
    try {
      const bindings = await taskBindings(file, 'task_evaluation', farm)
      if (active) evaluationCount.value = bindings.length
    } catch {
      if (active) evaluationCount.value = null
    }
  },
  { immediate: true },
)
const cardStyle = (x: number, y: number) => ({
  left: x * 20 + 1.7 + '%',
  top: y - 40 + 'px',
})
function count(kind: TaskConfigTab) {
  if (kind === 'evaluation') {
    if (!evaluationAvailable.value) return '未提供'
    if (evaluationCount.value === null) return '读取失败'
    return evaluationCount.value === undefined ? '读取中' : evaluationCount.value + ' 项'
  }
  if (props.native)
    return countError.value
      ? '读取失败'
      : loaded.value
        ? (totals.value[kind] ?? 0) + ' 项'
        : '读取中'
  if (kind === 'collect') return (legacyRows.value?.collector_tasks.length ?? 0) + ' 项'
  if (kind === 'delivery') return (legacyRows.value?.delivery_tasks.length ?? 0) + ' 项'
  return compatible.value?.native ? '只读' : '未提供'
}
function lit(kind: TaskConfigTab) {
  if (kind === 'evaluation') return (evaluationCount.value ?? 0) > 0
  if (props.native) return !countError.value && (totals.value[kind] ?? 0) > 0
  if (kind === 'collect') return !!legacyRows.value?.collector_tasks.length
  if (kind === 'delivery') return !!legacyRows.value?.delivery_tasks.length
  return false
}
</script>

<template>
  <el-card shadow="never" class="task-flow">
    <template #header>
      <div class="admin-diagram-header">
        <div class="admin-diagram-title">
          <el-icon><Connection /></el-icon>
          <h2 class="app-panel-title">任务数据流</h2>
        </div>
        <div class="admin-diagram-legend" aria-label="图例">
          <span class="data-key"><i class="diagram-line" aria-hidden="true" />数据流</span>
          <span class="control-key"><i class="diagram-line" aria-hidden="true" />指令流</span>
        </div>
      </div>
    </template>
    <div class="flow-scroll admin-diagram-canvas">
      <div class="flow-canvas" aria-label="任务数据流图">
        <svg
          class="flow-edges"
          viewBox="0 0 1000 435"
          preserveAspectRatio="none"
          aria-hidden="true"
        >
          <defs>
            <marker
              id="task-data-arrow"
              markerWidth="8"
              markerHeight="8"
              refX="7"
              refY="4"
              orient="auto"
              viewBox="0 0 8 8"
            >
              <path d="M1 1L7 4L1 7Z" fill="var(--el-color-primary)" />
            </marker>
            <marker
              id="task-control-arrow"
              markerWidth="8"
              markerHeight="8"
              refX="7"
              refY="4"
              orient="auto"
              viewBox="0 0 8 8"
            >
              <path d="M1 1L7 4L1 7Z" fill="var(--el-color-warning)" />
            </marker>
          </defs>
          <g class="data-edges" marker-end="url(#task-data-arrow)">
            <path d="M183 209H215" />
            <path d="M383 209H415" />
            <path d="M583 209H615" />
            <path d="M783 209H815" />
            <path d="M900 169V116" />
            <path class="dashed" d="M100 114V166" />
          </g>
          <g class="control-edges" marker-end="url(#task-control-arrow)">
            <path d="M383 365H415" />
            <path d="M583 365H615" />
          </g>
        </svg>
        <span class="lane-label evaluation-label">Kafka 业务数据</span>
        <span class="lane-label data-label">数据采集与分发</span>
        <span class="lane-label control-label">指令通道 · 按配置绑定</span>
        <template v-for="item in endpoints" :key="item.title">
          <button
            v-if="item.key"
            type="button"
            class="flow-node task admin-diagram-node"
            :class="{ control: item.key === 'target' }"
            :style="cardStyle(item.x, item.y)"
            :aria-label="'配置' + item.title"
            @click="endpoint = item.key"
          >
            <el-icon><component :is="item.icon" /></el-icon>
            <div>
              <strong>{{ item.title }}</strong>
              <p>{{ item.details }}</p>
            </div>
          </button>
          <div
            v-else
            :style="cardStyle(item.x, item.y)"
            class="flow-node endpoint admin-diagram-node"
          >
            <el-icon><component :is="item.icon" /></el-icon>
            <div>
              <strong>{{ item.title }}</strong>
              <p>{{ item.details }}</p>
            </div>
          </div>
        </template>
        <button
          v-for="id in tasks"
          :key="id"
          type="button"
          class="flow-node task admin-diagram-node"
          :class="{ lit: lit(id), control: id === 'gateway' || id === 'commander' }"
          :style="cardStyle(metadata[id].x, metadata[id].y)"
          :aria-label="'配置' + metadata[id].title"
          @click="chooseTask(id)"
        >
          <el-icon><component :is="metadata[id].icon" /></el-icon>
          <div>
            <strong>{{ metadata[id].title }}</strong>
            <p>{{ metadata[id].details }}</p>
          </div>
          <span class="task-count">{{ count(id) }}</span>
        </button>
      </div>
    </div>
  </el-card>
  <PolicyEditor
    v-if="task === 'evaluation' && evaluationAvailable"
    :key="farm"
    :farm="farm"
    initial="evaluation"
    task-mode
    @dismiss="emit('choose')"
  />
  <el-drawer
    v-else
    v-model="drawerOpen"
    append-to-body
    modal-class="config-fast-drawer"
    :title="endpointInfo?.title ?? (task ? metadata[task].title : '任务管理')"
    size="min(1040px, 100vw)"
  >
    <template v-if="endpoint">
      <div v-if="!native || !dataReady" class="app-caption drawer-intro">
        <template v-if="endpoint === 'outputs'">
          在这里维护 Sink 实例和协议参数；发送范围在<el-button
            link
            type="primary"
            @click="chooseTask('delivery')"
            >分发任务</el-button
          >里选择。
        </template>
        <template v-else>
          在这里维护当前风场的设备实例；在<el-button
            link
            type="primary"
            @click="chooseTask('commander')"
            >指令任务</el-button
          >里绑定目标设备和执行通道。
        </template>
      </div>
      <el-skeleton v-if="!dataReady" :rows="4" animated />
      <NativeConfigTable
        v-else-if="native"
        :key="endpoint"
        :tables="endpoint === 'outputs' ? ['inst_sink'] : ['inst_device']"
        in-drawer
        guided
      >
        <template #intro>
          <div class="app-caption drawer-intro">
            <template v-if="endpoint === 'outputs'">
              在这里维护 Sink 实例和协议参数；发送范围在<el-button
                link
                type="primary"
                @click="chooseTask('delivery')"
                >分发任务</el-button
              >里选择。
            </template>
            <template v-else>
              在这里维护当前风场的设备实例；在<el-button
                link
                type="primary"
                @click="chooseTask('commander')"
                >指令任务</el-button
              >里绑定目标设备和执行通道。
            </template>
          </div>
        </template>
      </NativeConfigTable>
      <TaskOutputCatalog v-else-if="endpoint === 'outputs'" :farm="farm" :base="base" />
      <ConfigDraftEditor
        v-else
        :farm="farm"
        :base="base"
        :tables="['instances']"
        fill-table
        guided
      />
    </template>
    <el-empty
      v-else-if="task === 'evaluation'"
      description="评价任务需要 2.3.0 工作库，请先在项目设定中加载。"
    />
    <template v-else-if="task">
      <p v-if="!native || !dataReady" class="app-caption drawer-intro">
        {{ metadata[task].details }}
      </p>
      <el-skeleton v-if="!dataReady" :rows="4" animated />
      <el-alert
        v-else-if="native && countError"
        type="error"
        title="无法读取任务依赖，请重新加载工作库。"
        :closable="false"
      />
      <template v-else>
        <NativeConfigTable
          v-if="native"
          :key="task"
          :blocked="!!missing.length || !loaded"
          :tables="[taskTable[task]]"
          in-drawer
          :no-table-fit="showExample"
        >
          <template #intro
            ><template v-if="missing.length"
              ><ConfigurationHint
                v-for="item in missing"
                :key="item.key"
                :message="'尚未配置' + item.name + '。'"
                :to="item.to"
            /></template>
            <p v-else class="app-caption drawer-intro">{{ metadata[task].details }}</p></template
          >
        </NativeConfigTable>
        <ConfigDraftEditor
          v-else-if="task === 'collect' || task === 'delivery'"
          :key="task + ':' + farm"
          :fill-table="!showExample"
          :farm="farm"
          :base="base"
          :tables="
            task === 'collect' ? ['collector_tasks', 'collector_routes'] : ['delivery_tasks']
          "
        />
        <NativeTaskPreview v-else :key="task + ':' + farm" :farm="farm" :kind="task" />
        <template v-if="showExample">
          <el-button
            text
            class="runtime-toggle"
            :aria-expanded="runtimeOpen"
            @click="runtimeOpen = !runtimeOpen"
          >
            {{ runtimeOpen ? '收起' : '查看' }}示例运行工作台（独立于当前 DB）
          </el-button>
          <template v-if="runtimeOpen">
            <TasksPage v-if="task === 'collect'" />
            <SinksPage v-else />
          </template>
        </template>
      </template>
    </template>
  </el-drawer>
</template>

<style scoped>
.data-key {
  --diagram-accent: var(--el-color-primary);
}
.control-key {
  --diagram-accent: var(--el-color-warning);
}
.flow-scroll {
  overflow: auto;
}
.flow-canvas {
  position: relative;
  min-width: 790px;
  height: 435px;
}
.flow-edges {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  pointer-events: none;
}
.flow-edges g {
  fill: none;
  stroke-width: var(--app-task-line-width);
}
.data-edges {
  stroke: var(--el-color-primary);
}
.control-edges {
  stroke: var(--el-color-warning);
}
.dashed {
  stroke-dasharray: 4 4;
}
.flow-node {
  box-sizing: border-box;
  position: absolute;
  width: 16.6%;
  height: 80px;
  display: flex;
  gap: var(--app-space-2);
  align-items: center;
  text-align: left;
  padding: var(--app-space-2) var(--app-task-node-padding-x);
  color: var(--el-text-color-primary);
  font: inherit;
}
.flow-node .el-icon {
  flex: none;
  font-size: var(--app-font-diagram-title);
  color: var(--el-text-color-secondary);
}
.flow-node strong {
  display: block;
  font-size: var(--app-font-panel-title);
}
.flow-node p {
  color: var(--el-text-color-secondary);
  font-size: var(--app-font-label);
  margin: var(--app-space-1) 0 0;
  line-height: var(--app-line-height-normal);
}
.flow-node.task {
  cursor: pointer;
  border-left: var(--app-line-accent) var(--el-color-primary);
  padding-bottom: var(--app-task-node-padding-bottom);
}
.flow-node.task.control {
  border-left-color: var(--el-color-warning);
}
.flow-node.task.lit .task-count {
  color: var(--el-color-primary);
}
.flow-node.task.control.lit .task-count {
  color: var(--el-color-warning);
}
.flow-node.task:hover,
.flow-node.task:focus-visible {
  border-color: var(--el-color-primary);
  outline: var(--app-line-strong) var(--el-color-primary-light-5);
}
.task-count {
  position: absolute;
  right: 7px;
  bottom: 5px;
  font-size: var(--app-font-caption);
  color: var(--el-text-color-secondary);
}
.lane-label {
  position: absolute;
  left: 1.7%;
  font-size: var(--app-font-body);
  font-weight: var(--app-font-weight-semibold);
  color: var(--el-text-color-secondary);
}
.evaluation-label {
  top: 142px;
  transform: translateY(-50%);
  left: auto;
  right: 11%;
  font-size: var(--app-font-caption);
  color: var(--el-color-primary);
}
.data-label {
  top: 146px;
  left: 21.7%;
}
.control-label {
  top: 291px;
}
.drawer-intro {
  margin-top: 0;
}
.runtime-toggle {
  margin-top: var(--app-space-medium);
}
</style>
