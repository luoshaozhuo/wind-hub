<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import {
  BaseEdge,
  Handle,
  MarkerType,
  Position,
  VueFlow,
  setupVueFlow,
  useNodesInitialized,
  getSmoothStepPath,
  type Edge,
  type Node,
} from '@xyflow/vue'
import '@xyflow/vue/style.css'
import { reachLabel, type Selection } from '../../domain/overview'
import ServiceLinkCard from './ServiceLinkCard.vue'
import type { LinkView } from '../../domain/linkViewCache'
import { linkPath, linkPlacements, linkSides } from '../../domain/linkViewLayout'

const props = defineProps<{ snapshot: LinkView; cached: boolean }>()
const emit = defineEmits<{ select: [selection: Selection] }>()
const selectedLink = ref('')
const ports = [
  ['left', Position.Left],
  ['right', Position.Right],
  ['left-high', Position.Left],
  ['left-low', Position.Left],
  ['right-high', Position.Right],
  ['right-low', Position.Right],
  ['top', Position.Top],
  ['bottom', Position.Bottom],
  ['inner-top', Position.Top],
  ['inner-bottom', Position.Bottom],
  ['return-top', Position.Top],
  ['return-bottom', Position.Bottom],
] as const
const connected = computed(
  () => new Set(props.snapshot.links.flatMap(({ from, to }) => [from, to])),
)
const unlinked = computed(() => props.snapshot.nodes.filter(({ id }) => !connected.value.has(id)))
const nodeMap = computed(() => new Map(props.snapshot.nodes.map((node) => [node.id, node])))
const nodes = computed<Node[]>(() => {
  const counts = new Map<string, number>()
  let extra = 0
  return props.snapshot.nodes
    .filter(({ id }) => connected.value.has(id))
    .map((node) => {
      const ordinal = counts.get(node.role) ?? 0
      counts.set(node.role, ordinal + 1)
      const position = !ordinal ? linkPlacements[node.role] : undefined
      const [x, y] = position ?? [1276, 167 + extra++ * 139]
      return {
        id: node.id,
        type: 'service',
        position: { x, y },
        data: node,
      }
    })
})
const edges = computed<Edge[]>(() =>
  props.snapshot.links.map((link) => ({
    id: link.id,
    source: link.from,
    target: link.to,
    sourceHandle: 'out-' + linkSides(link.id)[0],
    targetHandle: 'in-' + linkSides(link.id)[1],
    type: 'route',
    markerEnd: MarkerType.ArrowClosed,
    ariaLabel:
      nodeMap.value.get(link.from)?.title +
      ' → ' +
      nodeMap.value.get(link.to)?.title +
      ' · ' +
      (link.kind === 'control' ? '控制流' : '数据流') +
      ' · ' +
      reachLabel[link.state],
    class: 'edge-' + link.state + (link.kind === 'control' ? ' edge-control' : ''),
  })),
)
const graphIdentity = computed(() => JSON.stringify(props.snapshot.nodes.map(({ id }) => id)))
const viewport = ref<HTMLElement>()
const flow = setupVueFlow()
const initialized = useNodesInitialized()
const fitOptions = { padding: '22px' as const }
let frame = 0
function fitGraph() {
  if (!viewport.value?.clientWidth || !viewport.value.clientHeight || !initialized.value) return
  void flow.fitView(fitOptions)
}
function scheduleFit() {
  cancelAnimationFrame(frame)
  frame = requestAnimationFrame(fitGraph)
}
watch(viewport, (panel, _old, onCleanup) => {
  if (!panel) return
  const observer = new ResizeObserver(scheduleFit)
  observer.observe(panel)
  onCleanup(() => observer.disconnect())
})
watch(initialized, scheduleFit, { flush: 'post' })
watch(
  graphIdentity,
  () => {
    selectedLink.value = ''
    scheduleFit()
  },
  { flush: 'post' },
)
onBeforeUnmount(() => cancelAnimationFrame(frame))
const selectedText = computed(() => {
  const link = props.snapshot.links.find(({ id }) => id === selectedLink.value)
  if (!link) return ''
  return (
    nodeMap.value.get(link.from)?.title +
    ' → ' +
    nodeMap.value.get(link.to)?.title +
    ' · ' +
    (link.kind === 'control' ? '控制流' : '数据流') +
    ' · ' +
    reachLabel[link.state]
  )
})
function selectNode(id: string) {
  const node = nodeMap.value.get(id)
  if (node && !props.cached) emit('select', { kind: node.endpoint ? 'endpoint' : 'unit', id })
}
</script>
<template>
  <el-card shadow="never">
    <template #header>
      <div class="link-card-header">
        <h2 class="app-panel-title">服务链路</h2>
        <el-button v-if="nodes.length" text size="small" @click="fitGraph">适配窗口</el-button>
      </div>
      <p v-if="cached" class="app-caption" role="status">上次观测缓存，等待当前状态更新。</p>
    </template>
    <el-empty
      v-if="!snapshot.nodes.length"
      description="当前风场尚未部署可显示的业务服务"
      :image-size="72"
    />
    <template v-else>
      <div v-if="nodes.length" class="link-legend app-caption" aria-label="链路图例">
        <span>实线：数据流</span><span>虚线：控制流</span>
        <el-tag size="small" type="success" effect="plain">正常</el-tag>
        <el-tag size="small" type="danger" effect="plain">异常</el-tag>
        <el-tag size="small" type="info" effect="plain">未检测</el-tag>
      </div>
      <div v-if="nodes.length" class="link-scroll">
        <div ref="viewport" class="link-viewport" aria-label="业务服务链路图">
          <VueFlow
            id="service-link-canvas"
            :nodes="nodes"
            :edges="edges"
            fit-view
            :fit-view-options="fitOptions"
            :min-zoom="0.05"
            :max-zoom="1.5"
            :nodes-connectable="false"
            :nodes-draggable="false"
            :zoom-on-scroll="false"
            :delete-key-code="null"
            :edges-reconnectable="false"
            @node-click="selectNode($event.node.id)"
            @edge-click="selectedLink = $event.edge.id"
          >
            <template #edge-route="edge">
              <BaseEdge
                :id="edge.id"
                :path="
                  linkPath(
                    edge.id,
                    { x: edge.sourceX, y: edge.sourceY },
                    { x: edge.targetX, y: edge.targetY },
                  ) ?? getSmoothStepPath({ ...edge, borderRadius: 7, offset: 12 })[0]
                "
                :marker-end="edge.markerEnd"
                :interaction-width="14"
              />
            </template>
            <template #node-service="{ id }">
              <div class="service-node">
                <template v-for="[name, position] in ports" :key="name">
                  <Handle
                    :id="'in-' + name"
                    type="target"
                    :position="position"
                    :is-connectable="false"
                    :class="{
                      'offset-port': name.startsWith('inner-'),
                      'return-port': name.startsWith('return-'),
                      'high-port': name.endsWith('-high'),
                      'low-port': name.endsWith('-low'),
                    }"
                  />
                  <Handle
                    :id="'out-' + name"
                    type="source"
                    :position="position"
                    :is-connectable="false"
                    :class="{
                      'offset-port': name.startsWith('inner-'),
                      'return-port': name.startsWith('return-'),
                      'high-port': name.endsWith('-high'),
                      'low-port': name.endsWith('-low'),
                    }"
                  />
                </template>
                <ServiceLinkCard v-if="nodeMap.get(id)" :node="nodeMap.get(id)!" />
              </div>
            </template>
          </VueFlow>
        </div>
      </div>
      <p v-if="nodes.length" class="app-caption" role="status">
        {{ selectedText || '点击连线查看状态。' }}
      </p>
      <div v-if="unlinked.length" class="unlinked-services">
        <span class="app-caption">未显示链路的实例</span>
        <el-button
          v-for="node in unlinked"
          :key="node.id"
          text
          :disabled="cached"
          @click="selectNode(node.id)"
        >
          <ServiceLinkCard :node="node" />
        </el-button>
      </div>
    </template>
  </el-card>
</template>
<style scoped>
.link-card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.link-legend {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: var(--app-space-3);
  padding-block-end: var(--app-space-2);
}
.link-scroll {
  overflow: hidden;
  border: 1px solid var(--app-border);
  border-radius: var(--app-panel-radius);
}
.link-viewport {
  min-width: 0;
  height: clamp(285px, calc(100dvh - 330px), 670px);
  overflow: hidden;
  background: var(--el-bg-color);
}
.service-node {
  box-sizing: border-box;
  width: 148px;
  height: 112px;
  display: grid;
  align-content: center;
  gap: var(--app-space-1);
  position: relative;
  background: var(--el-bg-color);
  border: 1px solid var(--app-border);
  border-radius: var(--app-panel-radius);
  padding: var(--app-space-2) var(--app-space-3);
}
.unlinked-services {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: var(--app-space-2);
  margin-block-start: var(--app-space-2);
}
.unlinked-services .el-button {
  height: auto;
  margin: 0;
  text-align: start;
  border: 1px solid var(--app-border);
}
.service-node :deep(.offset-port) {
  left: 76%;
}
.service-node :deep(.return-port) {
  left: 25%;
}
.service-node :deep(.high-port) {
  top: 28%;
}
.service-node :deep(.low-port) {
  top: 72%;
}
.service-node :deep(.vue-flow__handle) {
  opacity: 0;
  pointer-events: none;
}
.link-viewport :deep(.vue-flow__edge-path) {
  stroke-width: 2;
}
.link-viewport :deep(.vue-flow__edge.selected .vue-flow__edge-path) {
  stroke-width: 3;
}
.link-viewport :deep(.edge-control .vue-flow__edge-path) {
  stroke-dasharray: 6 4;
}
.link-viewport :deep(.edge-not-checked .vue-flow__edge-path) {
  stroke: var(--el-color-info);
}
.link-viewport :deep(.edge-reachable .vue-flow__edge-path) {
  stroke: var(--el-color-success);
}
.link-viewport :deep(.edge-unreachable .vue-flow__edge-path) {
  stroke: var(--el-color-danger);
}
</style>
