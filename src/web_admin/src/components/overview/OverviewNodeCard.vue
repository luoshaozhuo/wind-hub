<script setup lang="ts">
import OverviewRuntimeTag from './OverviewRuntimeTag.vue'
import {
  displayRuntime,
  formatUnitTelemetry,
  endpointCountLabel,
  type Endpoint,
  type Reachability,
  type Unit,
} from '../../domain/overview'

defineProps<{
  entry: Unit | Endpoint
  selected: boolean
  compact?: boolean
  outsidePlan?: boolean
  hostReachability?: Reachability
}>()
defineEmits<{ select: [] }>()
</script>

<template>
  <el-button
    class="overview-node"
    :class="{ 'overview-node-endpoint': 'peers' in entry }"
    :type="selected ? 'primary' : 'default'"
    :aria-label="`${'peers' in entry ? '查看端点' : '查看模块'} ${entry.title}`"
    :aria-pressed="selected"
    :aria-description="
      'peers' in entry ? '正常数 / 总数：' + endpointCountLabel(entry.peers) : undefined
    "
    plain
    @click="$emit('select')"
  >
    <span class="overview-node-layout">
      <span class="overview-node-heading">
        <span
          :class="compact ? 'app-body overview-map-title' : 'app-panel-title'"
          :title="compact ? entry.title : undefined"
          >{{ entry.title }}</span
        >
      </span>
      <span
        v-if="'peers' in entry"
        class="app-body overview-endpoint-count"
        title="正常数 / 总数"
        >{{ endpointCountLabel(entry.peers) }}</span
      >
      <template v-else>
        <span class="overview-node-status">
          <OverviewRuntimeTag
            :state="displayRuntime(entry.runtime, hostReachability ?? 'not-checked')"
          />
          <span v-if="outsidePlan" class="app-caption">不在计划</span>
          <span v-else-if="!entry.manageable" class="app-caption">只读</span>
        </span>
        <span v-if="!compact && entry.telemetry" class="overview-live-metric app-body">
          <span class="app-caption"
            >{{ hostReachability !== 'reachable' ? '上次 · ' : ''
            }}{{ entry.telemetry.label }}</span
          >
          <span>{{ formatUnitTelemetry(entry.telemetry) }}</span>
        </span>
        <span v-if="!compact && entry.runtime !== 'not-installed'" class="app-caption app-mono"
          >{{ entry.hostname }} · {{ entry.networks[0]?.address ?? 'IP 未知' }}</span
        >
      </template>
    </span>
  </el-button>
</template>
