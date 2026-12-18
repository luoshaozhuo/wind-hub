<script setup lang="ts">
import ConfigurationHint from '../workbench/ConfigurationHint.vue'
import { computed, ref, watch } from 'vue'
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
import '@xyflow/vue/style.css'
import { Connection } from '@element-plus/icons-vue'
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
const nodes = computed<Node[]>((previous) => {
  const counts = new Map<string, number>()
  let extra = 0
  const next = props.snapshot.nodes
    .filter(({ id }) => connected.value.has(id))
    .map((node) => {
      const ordinal = counts.get(node.role) ?? 0
      counts.set(node.role, ordinal + 1)
      const position = !ordinal ? linkPlacements[node.role] : undefined
      const [x, y] = position ?? [1276, 167 + extra++ * 139]
      return {
        id: node.id,
        type: 'service',
        data: {},
        position: { x, y },
      }
    })
  return previous?.length === next.length &&
    next.every((node, i) => {
      const old = previous[i]!
      return (
        old.id === node.id &&
        old.position.x === node.position.x &&
        old.position.y === node.position.y
      )
    })
    ? previous
    : next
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
const fitOptions = { padding: '22px' as const }
const controlLabels = {
  'controls.zoomIn.ariaLabel': '放大',
  'controls.zoomOut.ariaLabel': '缩小',
  'controls.fitView.ariaLabel': '适配视图',
}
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
      <div class="admin-diagram-header">
        <div class="admin-diagram-title">
          <el-icon><Connection /></el-icon>
          <h2 class="app-panel-title">服务链路</h2>
        </div>
        <div v-if="nodes.length" class="admin-diagram-legend" aria-label="图例">
          <span><i class="diagram-line" aria-hidden="true" />数据流</span>
          <span><i class="diagram-line is-dashed" aria-hidden="true" />控制流</span>
          <span class="link-healthy"><i class="diagram-dot" aria-hidden="true" />正常</span>
          <span class="link-fault"><i class="diagram-dot" aria-hidden="true" />异常</span>
          <span><i class="diagram-dot" aria-hidden="true" />未检测</span>
        </div>
      </div>
      <p v-if="cached" class="app-caption" role="status">上次观测缓存，等待当前状态更新。</p>
    </template>
    <ConfigurationHint
      v-if="!snapshot.nodes.length"
      message="当前风场没有可显示的服务链路，请先添加应用。"
      to="deployment"
    />
    <template v-else>
      <div v-if="nodes.length" class="link-scroll admin-diagram-canvas">
        <div class="link-viewport" aria-label="业务服务链路图">
          <VueFlow
            id="service-link-canvas"
            :nodes="nodes"
            :edges="edges"
            fit-view
            :fit-view-options="fitOptions"
            :aria-label-config="controlLabels"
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
            <Controls
              position="top-left"
              orientation="horizontal"
              aria-label="链路图视图控件"
              :show-interactive="false"
              :fit-view-options="fitOptions"
            />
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
              <div class="service-node admin-diagram-node">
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
.link-healthy {
  --diagram-accent: var(--el-color-success);
}
.link-fault {
  --diagram-accent: var(--el-color-danger);
}
.link-scroll {
  overflow: hidden;
}
.link-viewport {
  min-width: 0;
  height: clamp(285px, calc(100dvh - 330px), 670px);
  overflow: hidden;
}
.service-node {
  box-sizing: border-box;
  width: 148px;
  height: 112px;
  display: grid;
  align-content: center;
  gap: var(--app-space-1);
  position: relative;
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
  border: var(--app-line-thin) var(--app-border);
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
  stroke-width: var(--app-flow-line-width);
}
.link-viewport :deep(.vue-flow__edge.selected .vue-flow__edge-path) {
  stroke-width: var(--app-flow-line-active-width);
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
