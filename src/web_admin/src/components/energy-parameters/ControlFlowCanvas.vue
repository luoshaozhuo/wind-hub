<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import {
  BaseEdge,
  Controls,
  Handle,
  MarkerType,
  Position,
  VueFlow,
  getSmoothStepPath,
  type Edge,
  type Node,
} from '@xyflow/vue'
import { FullScreen, Setting, Lock } from '@element-plus/icons-vue'
import '@xyflow/vue/style.css'
import {
  graph,
  graphById,
  isEditable,
  nodeTone,
  type FlowTone,
  type NodeId,
} from '../../domain/energyParameterFlow'

defineProps<{
  dirty: Set<string>
  modified: Set<string>
  summaries: Partial<Record<NodeId, [string, string]>>
}>()
const emit = defineEmits<{ open: [id: NodeId] }>()
const nodes: Node[] = graph.map(([id, , , x, y]) => ({
  id,
  type: 'control-stage',
  data: {},
  position: { x: x * 164, y },
}))
const ports = [
  ['left', Position.Left],
  ['right', Position.Right],
  ['top', Position.Top],
  ['bottom', Position.Bottom],
  ['left-upper', Position.Left],
  ['left-lower', Position.Left],
  ['bottom-left', Position.Bottom],
  ['bottom-right', Position.Bottom],
  ['top-right', Position.Top],
] as const
type Port = (typeof ports)[number][0]
const route = (
  source: NodeId,
  target: NodeId,
  flow: FlowTone = 'shared',
  from: Port = 'right',
  to: Port = 'left',
): Edge => ({
  id: source + ':' + target,
  source,
  target,
  sourceHandle: 'out-' + from,
  targetHandle: 'in-' + to,
  type: 'process',
  markerEnd: { type: MarkerType.ArrowClosed, color: 'var(--flow-' + flow + ')' },
  class: 'flow-' + flow + (target === 'tracking' ? ' flow-tracking' : ''),
  ariaLabel: graphById[source][1] + ' → ' + graphById[target][1],
})
const edges = [
  route('redis', 'binding'),
  route('binding', 'signal'),
  route('signal', 'state'),
  route('state', 'available'),
  route('available', 'capability'),
  route('scheduler', 'input'),
  route('signal', 'internal', 'shared', 'bottom', 'top'),
  route('input', 'p-arb', 'p', 'top-right', 'left-upper'),
  route('internal', 'p-arb', 'p', 'right', 'left-lower'),
  route('input', 'q-arb', 'q', 'bottom-right', 'left-lower'),
  route('internal', 'q-arb', 'q', 'bottom-right', 'left-upper'),
  route('p-arb', 'p-target', 'p'),
  route('p-target', 'p-controller', 'p'),
  route('p-controller', 'p-allocation', 'p'),
  route('q-arb', 'q-target', 'q'),
  route('q-target', 'q-controller', 'q'),
  route('q-controller', 'q-allocation', 'q'),
  route('capability', 'p-allocation', 'p', 'right', 'top'),
  route('capability', 'q-allocation', 'q', 'top-right', 'top-right'),
  route('p-allocation', 'joint', 'p', 'right', 'left-upper'),
  route('q-allocation', 'joint', 'q', 'right', 'left-lower'),
  route('joint', 'safety', 'shared'),
  route('safety', 'commands', 'shared'),
  route('commands', 'commander', 'shared'),
  route('commander', 'devices', 'shared', 'bottom', 'top'),
  route('devices', 'collector', 'feedback', 'left', 'right'),
  route('collector', 'sink', 'feedback', 'left', 'right'),
  route('sink', 'redis', 'feedback', 'left', 'left'),
  route('commander', 'tracking', 'feedback', 'top', 'bottom'),
]
function path(edge: {
  id: string
  sourceX: number
  sourceY: number
  targetX: number
  targetY: number
  sourcePosition?: Position
  targetPosition?: Position
}) {
  const { id, sourceX: x, sourceY: y, targetX: a, targetY: b } = edge
  // Feedback and the shared Q capability branch each have a dedicated clear aisle.
  if (id === 'sink:redis') {
    const aisle = a - 18
    return `M ${x} ${y} H ${aisle + 8} Q ${aisle} ${y} ${aisle} ${y - 8} V ${b + 8} Q ${aisle} ${b} ${aisle + 8} ${b} H ${a}`
  }
  if (id === 'capability:q-allocation') {
    const aisle = a + 59
    return `M ${x} ${y} V ${y - 23} H ${aisle} V ${b - 14} H ${a} V ${b}`
  }
  if (id === 'input:p-arb') return `M ${x} ${y} V ${b} H ${a}`
  if (id === 'input:q-arb') return `M ${x} ${y} V ${b} H ${a}`
  return getSmoothStepPath({ ...edge, borderRadius: 6, offset: 7 })[0]
}
const labels = {
  'controls.zoomIn.ariaLabel': '放大',
  'controls.zoomOut.ariaLabel': '缩小',
  'controls.fitView.ariaLabel': '适应画布',
}
const fitOptions = { padding: '27px' as const, maxZoom: 1 }
const flow = ref<{ fitView: (options: typeof fitOptions) => Promise<boolean> }>()
const viewport = ref<HTMLElement>()
const full = ref(false)
const manipulated = ref(false)
const buttonLabel = computed(() => (full.value ? '退出全屏' : '全屏'))
let fitFrame = 0
function fitAfterLayout() {
  window.cancelAnimationFrame(fitFrame)
  fitFrame = window.requestAnimationFrame(() => {
    fitFrame = window.requestAnimationFrame(() => void flow.value?.fitView(fitOptions))
  })
}
async function toggleFull() {
  full.value = !full.value
  await nextTick()
  fitAfterLayout()
}
function escape(e: KeyboardEvent) {
  if (e.key === 'Escape' && full.value && !document.querySelector('.control-parameter-drawer'))
    void toggleFull()
}
let observer: ResizeObserver | undefined
onMounted(() => {
  window.addEventListener('keydown', escape)
  observer = new ResizeObserver(() => {
    if (!manipulated.value) fitAfterLayout()
  })
  if (viewport.value) observer.observe(viewport.value)
})
onBeforeUnmount(() => {
  observer?.disconnect()
  window.cancelAnimationFrame(fitFrame)
  window.removeEventListener('keydown', escape)
})
</script>

<template>
  <section class="control-flow" :class="{ 'is-full': full }" aria-label="EM 控制闭环">
    <header class="control-flow-header">
      <div class="flow-legends" aria-label="流程图图例">
        <strong>EM 控制闭环</strong>
        <span class="tone-p"><i />有功 P</span>
        <span class="tone-q"><i />无功 Q</span>
        <span class="tone-feedback"><i />反馈</span>
        <span class="tone-shared"><i />共享</span>
        <span
          ><el-icon><Setting /></el-icon> 可配置</span
        >
        <span
          ><el-icon><Lock /></el-icon> 只读</span
        >
      </div>
      <el-button text :icon="FullScreen" :aria-label="buttonLabel" @click="toggleFull">{{
        buttonLabel
      }}</el-button>
    </header>
    <div ref="viewport" class="control-flow-viewport">
      <VueFlow
        id="energy-parameter-flow"
        ref="flow"
        :nodes="nodes"
        :edges="edges"
        fit-view
        :fit-view-options="fitOptions"
        :aria-label-config="labels"
        :min-zoom="0.12"
        :max-zoom="1.7"
        :nodes-draggable="false"
        :nodes-connectable="false"
        :nodes-focusable="false"
        :edges-focusable="false"
        :edges-reconnectable="false"
        :elements-selectable="false"
        :delete-key-code="null"
        :zoom-on-scroll="false"
        @move-start="$event.event && (manipulated = true)"
      >
        <Controls
          position="top-left"
          orientation="horizontal"
          :show-interactive="false"
          :fit-view-options="fitOptions"
          aria-label="控制流程图视图控件"
          @click.capture="manipulated = true"
        />
        <template #edge-process="edge">
          <BaseEdge :id="edge.id" :path="path(edge)" :marker-end="edge.markerEnd" />
        </template>
        <template #node-control-stage="{ id }">
          <div
            class="stage-node"
            :class="'tone-' + nodeTone(id as NodeId)"
            :data-access="isEditable(id as NodeId) ? 'editable' : graphById[id as NodeId][2]"
          >
            <template v-for="[port, position] in ports" :key="port">
              <Handle
                :id="'in-' + port"
                type="target"
                :position="position"
                :is-connectable="false"
                aria-hidden="true"
                :class="'port-' + port"
              />
              <Handle
                :id="'out-' + port"
                type="source"
                :position="position"
                :is-connectable="false"
                aria-hidden="true"
                :class="'port-' + port"
              />
            </template>
            <button
              v-if="graphById[id as NodeId][2] !== 'outside'"
              type="button"
              class="stage-body nopan"
              @click="emit('open', id as NodeId)"
            >
              <span class="stage-title">
                <strong>{{ graphById[id as NodeId][1] }}</strong>
                <el-icon v-if="isEditable(id as NodeId)" class="stage-tool" aria-label="可配置"
                  ><Setting
                /></el-icon>
                <el-icon v-else aria-label="固定规则，只读"><Lock /></el-icon>
              </span>
              <span class="stage-meta">{{
                summaries[id as NodeId]?.[0] ?? graphById[id as NodeId][5]
              }}</span>
              <span class="stage-detail">{{
                summaries[id as NodeId]?.[1] ?? graphById[id as NodeId][6]
              }}</span>
              <span v-if="dirty.has(id)" class="stage-flag">未保存</span>
              <span v-else-if="modified.has(id)" class="stage-flag is-saved">草稿</span>
            </button>
            <div v-else class="stage-body">
              <span class="stage-title"
                ><strong>{{ graphById[id as NodeId][1] }}</strong
                ><el-icon aria-label="外部只读"><Lock /></el-icon
              ></span>
              <span class="stage-meta">{{ graphById[id as NodeId][5] }}</span>
              <span class="stage-detail">{{ graphById[id as NodeId][6] }}</span>
            </div>
          </div>
        </template>
      </VueFlow>
    </div>
    <footer class="app-caption">
      拖动画布平移；双击或使用左上角控件缩放。选择节点查看参数或固定规则。
    </footer>
  </section>
</template>

<style scoped>
.control-flow {
  --flow-p: var(--el-color-primary);
  --flow-q: var(--el-color-warning);
  --flow-feedback: var(--el-color-success);
  --flow-shared: #8060b1;
  --flow-external: var(--el-color-info);
  display: grid;
  grid-template-rows: auto minmax(0, 1fr) auto;
  min-width: 0;
  height: clamp(380px, calc(100dvh - 157px), 830px);
  border: 1px solid var(--app-border);
  border-radius: var(--app-panel-radius);
  background: var(--el-bg-color);
  overflow: hidden;
}
.control-flow.is-full {
  position: fixed;
  inset: 0;
  z-index: 1500;
  height: 100dvh;
  border-radius: 0;
}
.control-flow-header,
.flow-legends {
  display: flex;
  align-items: center;
  gap: var(--app-space-3);
  flex-wrap: wrap;
}
.control-flow-header {
  justify-content: space-between;
  padding: var(--app-space-2) var(--app-space-3);
  border-bottom: 1px solid var(--app-border-soft);
}
.flow-legends span {
  display: inline-flex;
  align-items: center;
  gap: var(--app-space-1);
  color: var(--el-text-color-secondary);
  font-size: var(--app-font-caption);
  white-space: nowrap;
}
.flow-legends i {
  width: 13px;
  height: 2px;
  background: var(--flow-tone, var(--el-color-info));
}
.tone-p,
.control-flow-viewport :deep(.flow-p) {
  --flow-tone: var(--flow-p);
}
.tone-q,
.control-flow-viewport :deep(.flow-q) {
  --flow-tone: var(--flow-q);
}
.tone-feedback,
.control-flow-viewport :deep(.flow-feedback) {
  --flow-tone: var(--flow-feedback);
}
.tone-shared,
.control-flow-viewport :deep(.flow-shared) {
  --flow-tone: var(--flow-shared);
}
.tone-external {
  --flow-tone: var(--flow-external);
}
.control-flow-viewport {
  min-width: 0;
  min-height: 0;
  overflow: hidden;
  background-color: var(--el-bg-color);
  background-image: radial-gradient(var(--app-border) 0.75px, transparent 0.75px);
  background-size: 16px 16px;
}
.control-flow footer {
  padding: var(--app-space-2) var(--app-space-3);
  border-top: 1px solid var(--app-border-soft);
}
.stage-node {
  position: relative;
  box-sizing: border-box;
  width: 136px;
  height: 79px;
  border: 2px solid var(--flow-tone);
  border-radius: var(--app-panel-radius);
  background: var(--app-bg-subtle);
}
.stage-node[data-access='editable'] {
  background: color-mix(in srgb, var(--flow-tone) 15%, var(--el-bg-color));
  border-inline-start-width: 4px;
}
.stage-node[data-access='outside'] {
  color: var(--el-text-color-secondary);
}
.stage-body {
  position: relative;
  width: 100%;
  height: 100%;
  display: grid;
  align-content: center;
  gap: var(--app-space-1);
  padding: var(--app-space-2);
  background: none;
  color: inherit;
  border: 0;
  text-align: left;
  font: inherit;
  border-radius: inherit;
}
button.stage-body {
  pointer-events: auto;
}
button.stage-body:hover,
button.stage-body:focus-visible {
  outline: 1px solid var(--flow-tone);
  outline-offset: 1px;
  cursor: pointer;
  background: color-mix(in srgb, var(--flow-tone) 20%, var(--el-bg-color));
}
.stage-title {
  display: flex;
  justify-content: space-between;
  gap: 2px;
  align-items: center;
  font-size: var(--el-font-size-medium);
  white-space: nowrap;
}
.stage-title strong {
  font-weight: var(--app-font-weight-medium);
}
.stage-title .el-icon {
  color: var(--el-text-color-secondary);
  font-size: 13px;
}
.stage-title .stage-tool {
  background: var(--flow-tone);
  color: white;
  flex: none;
  width: 17px;
  height: 17px;
  border-radius: var(--app-control-radius);
}
.stage-meta,
.stage-detail {
  font-size: var(--app-font-body);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.stage-detail {
  color: var(--el-text-color-secondary);
}
.stage-flag {
  position: absolute;
  inset-inline-end: 4px;
  inset-block-start: -12px;
  background: var(--el-color-warning-light-9);
  border: 1px solid var(--el-color-warning-light-5);
  color: var(--el-color-warning-dark-2);
  border-radius: var(--app-control-radius);
  padding: 0 4px;
  font-size: var(--app-font-caption);
}
.stage-flag.is-saved {
  background: var(--el-color-primary-light-9);
  border-color: var(--el-color-primary-light-5);
  color: var(--el-color-primary-dark-2);
}
.stage-node :deep(.vue-flow__handle) {
  opacity: 0;
  pointer-events: none;
}
.stage-node :deep(.port-left-upper) {
  top: 30%;
}
.stage-node :deep(.port-left-lower) {
  top: 72%;
}
.stage-node :deep(.port-top-right),
.stage-node :deep(.port-bottom-right) {
  left: 80%;
}
.stage-node :deep(.port-bottom-left) {
  left: 22%;
}
.control-flow-viewport :deep(.vue-flow__edge-path) {
  stroke: var(--flow-tone, var(--el-color-info));
  stroke-width: 2.6;
}
.control-flow-viewport :deep(.flow-tracking .vue-flow__edge-path) {
  stroke-dasharray: 6 4;
}
@media (max-width: 640px) {
  .flow-legends strong {
    flex-basis: 100%;
  }
  .control-flow {
    height: clamp(380px, calc(100dvh - 178px), 830px);
  }
}
</style>
