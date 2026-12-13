<script setup lang="ts">
import type { HostResources } from '../../domain/overview'
import { EMPTY } from '../../utils/format'

defineProps<{ resources?: HostResources; stale: boolean }>()

const rings = [
  { key: 'cpu', label: 'CPU', radius: 26, color: 'var(--app-trend-1)' },
  { key: 'memory', label: '内存', radius: 19, color: 'var(--app-trend-2)' },
  { key: 'disk', label: '磁盘', radius: 12, color: 'var(--app-trend-3)' },
] as const
</script>

<template>
  <div class="resource-rings" :class="{ 'is-stale': stale }">
    <svg viewBox="0 0 60 60" aria-hidden="true" focusable="false">
      <g v-for="{ key, radius, color } in rings" :key="key" :style="{ color }">
        <circle class="track" cx="30" cy="30" :r="radius" />
        <circle
          v-if="resources && resources[key] > 0"
          class="arc"
          cx="30"
          cy="30"
          :r="radius"
          pathLength="100"
          :stroke-dasharray="resources[key] + ' 100'"
          transform="rotate(-90 30 30)"
        />
      </g>
    </svg>
    <dl class="app-caption">
      <div v-for="{ key, color, label } in rings" :key="key" :style="{ '--ring-tint': color }">
        <dt>{{ label }}</dt>
        <dd class="app-mono">{{ resources ? resources[key] + '%' : EMPTY }}</dd>
      </div>
    </dl>
  </div>
</template>

<style scoped>
.resource-rings {
  display: flex;
  align-items: center;
  gap: var(--app-space-2);
}
svg {
  inline-size: 3.25rem;
  flex: none;
}
circle {
  fill: none;
  stroke-width: 4;
}
.track {
  stroke: var(--app-border);
}
.arc {
  stroke: currentColor;
  stroke-linecap: round;
}
dl {
  flex: 1;
  min-inline-size: 0;
  max-inline-size: 8rem;
  margin: 0;
}
dl > div {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: var(--app-space-1);
  line-height: 1.4;
}
dt,
dd {
  color: var(--app-text-regular);
}
dt {
  white-space: nowrap;
}
dt::before {
  content: '';
  display: inline-block;
  inline-size: var(--app-space-1);
  block-size: var(--app-space-1);
  margin-inline-end: var(--app-space-1);
  border-radius: 50%;
  background: var(--ring-tint);
}
dd {
  margin: 0;
  font-variant-numeric: tabular-nums;
}
.is-stale .arc,
.is-stale dt::before {
  opacity: 0.55;
}
</style>
