<script setup lang="ts">
import { computed } from 'vue'
import {
  reachCount,
  reachLabel,
  runtimeLabel,
  topologyNodes,
  type Overview,
  type Selection,
} from '../../domain/overview'

const props = defineProps<{ data: Overview; selection: Selection | null }>()
const emit = defineEmits<{ select: [selection: Selection] }>()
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
  <el-card shadow="never" class="overview-communication">
    <div class="overview-map-key" aria-label="拓扑图例">
      <span>实线：数据</span><span>虚线：控制</span><span>点线：配置</span>
      <span class="overview-secondary">点击节点查看详情；窄屏可横向滚动</span>
    </div>
    <div class="overview-map-scroll" tabindex="0" aria-label="通信拓扑，可横向滚动">
      <div class="overview-map">
        <svg viewBox="0 0 1140 562" aria-hidden="true">
          <defs>
            <marker
              id="overview-arrow"
              markerWidth="6"
              markerHeight="6"
              refX="5"
              refY="3"
              orient="auto"
            >
              <path d="M0 0L6 3L0 6Z" fill="currentColor" />
            </marker>
          </defs>
          <g v-for="edge in data.edges" :key="edge.id">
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
        <button
          v-for="node in nodes"
          :key="node.id"
          type="button"
          class="overview-unit overview-map-node"
          :class="{
            'long-title': node.id === 'energy-manager' || node.id === 'configuration',
            'is-selected': selection?.id === node.id,
            'is-endpoint': node.kind === 'endpoint',
          }"
          :style="{ left: `${node.x / 11.4}%`, top: `${node.y / 5.62}%` }"
          :aria-label="`${node.kind === 'endpoint' ? '查看端点' : '查看模块'} ${node.entry.title}`"
          @click="emit('select', { kind: node.kind, id: node.id })"
        >
          <strong>{{ node.entry.title }}</strong>
          <span v-if="'peers' in node.entry" class="overview-unit-note"
            >{{ reachCount(node.entry.peers) }}/{{ node.entry.peers.length }} 可达</span
          >
          <span v-else class="overview-unit-note"
            ><i :class="`state-${node.entry.runtime}`" />{{ runtimeLabel[node.entry.runtime]
            }}<small v-if="!node.entry.manageable">只读</small></span
          >
        </button>
      </div>
    </div>
  </el-card>
</template>
