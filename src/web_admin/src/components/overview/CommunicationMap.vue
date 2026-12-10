<script setup lang="ts">
import { computed } from 'vue'
import {
  currentEdgeState,
  getHostReachability,
  reachLabel,
  topologyNodes,
  type Overview,
  type Selection,
} from '../../domain/overview'
import OverviewNodeCard from './OverviewNodeCard.vue'

const props = defineProps<{ data: Overview; selection: Selection | null }>()
const emit = defineEmits<{ select: [selection: Selection] }>()
const flowTypes = [
  ['data', '数据流'],
  ['control', '控制流'],
] as const
const reachStates = [
  ['reachable', 'success'],
  ['unreachable', 'danger'],
  ['not-checked', 'info'],
] as const
const sharedConfig = computed(() => props.data.units.find(({ id }) => id === 'configuration'))
const flowEdges = computed(() =>
  props.data.edges
    .filter(({ kind }) => kind !== 'config')
    .map((edge) => ({ ...edge, state: currentEdgeState(edge, props.data) })),
)
const hostReachability = (hostId: string) => getHostReachability(props.data.hosts, hostId)
const nodes = computed(() =>
  topologyNodes.flatMap((node) => {
    const entry =
      node.kind === 'unit'
        ? props.data.units.find((item) => item.id === node.id)
        : props.data.endpoints.find((item) => item.id === node.id)
    return entry ? [{ ...node, entry }] : []
  }),
)
</script>

<template>
  <div class="overview-communication">
    <el-card v-if="sharedConfig" shadow="never" class="overview-shared-config">
      <div class="overview-shared-config-row">
        <div>
          <h2 class="app-panel-title">共享配置服务</h2>
          <span class="app-caption">为各业务模块提供运行配置</span>
        </div>
        <OverviewNodeCard
          :entry="sharedConfig"
          :host-reachability="hostReachability(sharedConfig.hostId)"
          :selected="selection?.id === sharedConfig.id"
          compact
          @select="emit('select', { kind: 'unit', id: 'configuration' })"
        />
      </div>
    </el-card>
    <el-card shadow="never">
      <template #header>
        <div class="overview-legend">
          <h2 class="app-body overview-legend-title">通信图例</h2>
          <ul class="overview-legend-items" aria-label="连线类型">
            <li v-for="[kind, label] in flowTypes" :key="kind" class="app-body">
              <svg viewBox="0 0 36 12" aria-hidden="true">
                <path d="M1 6H29" class="overview-edge" :class="`edge-${kind}`" fill="none" />
                <path d="M29 2L35 6L29 10Z" class="overview-arrow" />
              </svg>
              {{ label }}
            </li>
          </ul>
          <ul class="overview-legend-items overview-legend-status" aria-label="链路检测状态">
            <li v-for="[state, tone] in reachStates" :key="state">
              <el-tag
                class="app-status-tag"
                :class="'app-state-' + tone"
                :type="tone"
                effect="light"
                >{{ reachLabel[state] }}</el-tag
              >
            </li>
          </ul>
        </div>
      </template>
      <div class="overview-map-scroll" tabindex="0" aria-label="通信拓扑，可横向滚动">
        <div class="overview-map">
          <svg viewBox="0 40 1140 522" aria-hidden="true">
            <defs>
              <marker
                id="overview-arrow"
                markerWidth="6"
                markerHeight="6"
                refX="5"
                refY="3"
                orient="auto"
              >
                <path d="M0 0L6 3L0 6Z" class="overview-arrow" />
              </marker>
            </defs>
            <g v-for="edge in flowEdges" :key="edge.id">
              <path
                class="overview-edge"
                :class="`edge-${edge.kind}`"
                :d="edge.path"
                fill="none"
                marker-end="url(#overview-arrow)"
              />
              <text
                v-if="edge.state"
                :x="edge.labelX"
                :y="edge.labelY"
                text-anchor="middle"
                :class="`link-${edge.state}`"
              >
                {{ reachLabel[edge.state] }}
              </text>
            </g>
          </svg>
          <OverviewNodeCard
            v-for="node in nodes"
            :key="node.id"
            class="overview-map-node"
            :entry="node.entry"
            :host-reachability="
              'hostId' in node.entry ? hostReachability(node.entry.hostId) : undefined
            "
            :selected="selection?.id === node.id"
            compact
            :style="{
              left: `${node.x / 11.4}%`,
              top: `${(node.y - 40) / 5.22}%`,
              width: `${node.width / 11.4}%`,
            }"
            @select="emit('select', { kind: node.kind, id: node.id })"
          />
        </div>
      </div>
    </el-card>
  </div>
</template>
