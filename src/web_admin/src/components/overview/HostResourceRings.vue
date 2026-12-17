<script setup lang="ts">
import { computed, useId } from 'vue'
import type { HostResources } from '../../domain/overview'
import { formatMeasurement } from '../../utils/format'

const props = defineProps<{ resources?: HostResources; stale: boolean }>()

const rings = [
  { key: 'cpu', label: 'CPU', radius: 26, color: 'var(--app-trend-1)' },
  { key: 'memory', label: '内存', radius: 19, color: 'var(--app-trend-2)' },
  { key: 'disk', label: '磁盘', radius: 12, color: 'var(--app-trend-3)' },
] as const
const gradientId = useId()
const traces = computed(() => {
  const samples = props.resources?.trend ?? []
  const end = props.resources ? Date.parse(props.resources.sampledAt) : NaN
  if (samples.length < 2 || !Number.isFinite(end)) return []
  return (['cpu', 'memory'] as const).map((measure, row) => {
    const path = samples
      .map((sample, i) => {
        const before = samples[i - 1]
        const x = 100 + (sample.at - end) / 6000
        const y = 24 + row * 26 - (Math.min(100, Math.max(0, sample[measure])) / 100) * 22
        return (
          (!before || sample.at - before.at > 25_000 ? 'M' : 'L') +
          x.toFixed(2) +
          ',' +
          y.toFixed(2)
        )
      })
      .join(' ')
    return { path, row, color: rings[row]!.color }
  })
})
</script>

<template>
  <div class="resource-rings" :class="{ 'is-stale': stale }">
    <svg class="rings-svg" viewBox="0 0 60 60" aria-hidden="true" focusable="false">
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
        <dd class="app-mono">
          {{ formatMeasurement(resources?.[key], 4) }}{{ resources ? '%' : '' }}
        </dd>
      </div>
    </dl>
    <svg
      v-if="traces.length"
      class="host-load-trends"
      viewBox="0 0 100 52"
      preserveAspectRatio="none"
      role="img"
      :aria-label="stale ? 'CPU 与内存最近一次可用的 10 分钟趋势' : 'CPU 与内存最近 10 分钟趋势'"
    >
      <title>CPU 与内存 · 10 分钟</title>
      <defs>
        <linearGradient
          v-for="{ row, color } in traces"
          :id="gradientId + '-' + row"
          :key="row"
          gradientUnits="userSpaceOnUse"
          x1="0"
          x2="0"
          :y1="24 + row * 26"
          :y2="2 + row * 26"
        >
          <stop offset="0%" :stop-color="color" stop-opacity="0.38" />
          <stop offset="100%" :stop-color="color" />
        </linearGradient>
      </defs>
      <path
        v-for="{ path, row } in traces"
        :key="row"
        :d="path"
        :stroke="'url(#' + gradientId + '-' + row + ')'"
      />
    </svg>
  </div>
</template>

<style scoped>
.resource-rings {
  display: flex;
  align-items: center;
  gap: var(--app-space-2);
}
.rings-svg {
  inline-size: 3.25rem;
  flex: none;
}
circle {
  fill: none;
  stroke-width: var(--app-ring-width);
}
.track {
  stroke: var(--app-border);
}
.arc {
  stroke: currentColor;
  stroke-linecap: round;
}
dl {
  flex: 0 0 5.4rem;
  min-inline-size: 0;
  margin: 0;
}
dl > div {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: var(--app-space-1);
  line-height: var(--app-line-height-normal);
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
  border-radius: var(--app-radius-circle);
  background: var(--ring-tint);
}
dd {
  margin: 0;
  font-variant-numeric: tabular-nums;
}
.host-load-trends {
  inline-size: 100%;
  min-inline-size: 0;
  block-size: 3.25rem;
}
.host-load-trends path {
  fill: none;
  stroke-width: var(--app-host-trend-width);
  vector-effect: non-scaling-stroke;
  stroke-linejoin: round;
  stroke-linecap: round;
}
.is-stale .host-load-trends,
.is-stale .arc,
.is-stale dt::before {
  opacity: 0.55;
}
</style>
