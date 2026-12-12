<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { Handle, MarkerType, Position, VueFlow, type Edge, type Node } from '@xyflow/vue'
import '@xyflow/vue/style.css'
import { reachLabel, type Selection } from '../../domain/overview'
import type { LinkView } from '../../domain/linkViewCache'

const props = defineProps<{ snapshot: LinkView; cached: boolean }>()
const emit = defineEmits<{ select: [selection: Selection] }>()
const selectedLink = ref('')
const placements: Record<string, [number, number]> = {
  devices: [28, 219],
  'collector-reliable': [230, 20],
  'collector-realtime': [230, 147],
  'gateway-g2': [230, 381],
  'data-generator': [28, 480],
  nats: [432, 103],
  sink: [634, 103],
  kafka: [836, 20],
  storage: [1038, 20],
  tdengine: [1240, 20],
  redis: [836, 163],
  'energy-manager': [1038, 187],
  commander: [836, 401],
  'gateway-g1': [836, 286],
  dcems: [1038, 331],
}

const nodeMap = computed(() => new Map(props.snapshot.nodes.map((node) => [node.id, node])))
const nodes = computed<Node[]>(() => {
  const counts = new Map<string, number>()
  return props.snapshot.nodes.map((node, index) => {
    const ordinal = counts.get(node.role) ?? 0
    counts.set(node.role, ordinal + 1)
    const [x, y] = ordinal
      ? [1240, 225 + ordinal * 105]
      : (placements[node.role] ?? [28 + index * 47, 600])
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
    type: 'smoothstep',
    markerEnd: MarkerType.ArrowClosed,
    label: reachLabel[link.state],
    class: 'edge-' + link.state + (link.kind === 'control' ? ' edge-control' : ''),
  })),
)
const graphIdentity = computed(() => JSON.stringify(props.snapshot.nodes.map(({ id }) => id)))
watch(graphIdentity, () => {
  selectedLink.value = ''
})
const selectedText = computed(() => {
  const link = props.snapshot.links.find(({ id }) => id === selectedLink.value)
  if (!link) return ''
  return (
    nodeMap.value.get(link.from)?.title +
    ' → ' +
    nodeMap.value.get(link.to)?.title +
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
      <h2 class="app-panel-title">服务链路</h2>
      <p v-if="cached" class="app-caption" role="status">上次观测缓存，等待当前状态更新。</p>
    </template>
    <el-empty
      v-if="!nodes.length"
      description="当前风场尚未部署可显示的业务服务"
      :image-size="72"
    />
    <template v-else>
      <div class="link-legend app-caption" aria-label="链路图例">
        <span>实线：数据流</span><span>虚线：控制流</span>
        <el-tag size="small" type="success" effect="plain">正常</el-tag>
        <el-tag size="small" type="danger" effect="plain">异常</el-tag>
        <el-tag size="small" type="info" effect="plain">未检测</el-tag>
      </div>
      <div class="link-viewport" aria-label="业务服务链路图">
        <VueFlow
          :key="graphIdentity"
          id="service-link-canvas"
          :nodes="nodes"
          :edges="edges"
          fit-view
          :min-zoom="0.15"
          :max-zoom="1.5"
          :nodes-connectable="false"
          :nodes-draggable="false"
          :delete-key-code="null"
          :edges-reconnectable="false"
          @node-click="selectNode($event.node.id)"
          @edge-click="selectedLink = $event.edge.id"
        >
          <template #node-service="{ data }">
            <div class="service-node">
              <Handle type="target" :position="Position.Left" :is-connectable="false" />
              <Handle type="source" :position="Position.Right" :is-connectable="false" />
              <strong>{{ data.title }}</strong>
              <span
                >{{ data.detail }}<template v-if="data.status"> · {{ data.status }}</template></span
              >
            </div>
          </template>
        </VueFlow>
      </div>
      <p v-if="selectedText" class="app-caption" role="status">{{ selectedText }}</p>
    </template>
  </el-card>
</template>
<style scoped>
.link-legend {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: var(--app-space-3);
  padding-block-end: var(--app-space-2);
}
.link-viewport {
  height: clamp(330px, 52vh, 535px);
  border: 1px solid var(--app-border);
  border-radius: var(--app-panel-radius);
  background: var(--app-bg-subtle);
}
.service-node {
  width: 158px;
  min-height: 74px;
  display: grid;
  align-content: center;
  gap: var(--app-space-1);
  position: relative;
  background: var(--el-bg-color);
  border: 1px solid var(--app-border);
  border-radius: var(--app-panel-radius);
  padding: var(--app-space-2) var(--app-space-3);
}
.service-node strong {
  font-weight: var(--app-font-weight-medium);
}
.service-node span {
  font-size: var(--app-font-caption);
  color: var(--el-text-color-secondary);
}
.service-node :deep(.vue-flow__handle) {
  opacity: 0;
  pointer-events: none;
}
.link-viewport :deep(.vue-flow__edge-path) {
  stroke-width: 2;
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
