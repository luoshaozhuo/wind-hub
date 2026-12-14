<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import {
  ArrowLeft,
  ArrowRight,
  CircleCheckFilled,
  CircleCloseFilled,
  Connection,
  VideoPlay,
  VideoPause,
  WarningFilled,
} from '@element-plus/icons-vue'
import {
  deviceMonitorReading,
  deviceTileSnapshot,
  heatmapDeviceStatus,
} from '../../domain/deviceOverview'
import type { EnergyFrame } from '../../domain/energyTelemetry'
import type { EnergyDevice } from '../../domain/workbench'
import { formatMeasurement } from '../../utils/format'

const props = defineProps<{
  units: readonly EnergyDevice[]
  frame?: EnergyFrame | null
  initialAt?: number
  suspended?: boolean
}>()
const emit = defineEmits<{ select: [id: string] }>()
const categories = [
  { key: 'fault', label: '故障', icon: CircleCloseFilled },
  { key: 'warning', label: '告警', icon: WarningFilled },
  { key: 'offline', label: '失联', icon: Connection },
  { key: 'normal', label: '正常', icon: CircleCheckFilled },
] as const
const byId = new Intl.Collator('zh-CN', { numeric: true, sensitivity: 'base' })
const order = categories.map(({ key }) => key)
const members = computed(() =>
  props.units
    .map((unit) => {
      const tile = deviceTileSnapshot(unit)
      const heat = heatmapDeviceStatus(tile)
      const category: (typeof order)[number] =
        heat === 'running' || heat === 'stopped' ? 'normal' : heat
      const state = categories.find(({ key }) => key === category)!
      return { unit, heat, category, state, status: tile.status, event: tile.event }
    })
    .sort(
      (a, b) =>
        order.indexOf(a.category) - order.indexOf(b.category) || byId.compare(a.unit.id, b.unit.id),
    ),
)
const counts = computed(() => {
  const result = { fault: 0, warning: 0, offline: 0, normal: 0 }
  for (const tile of members.value) result[tile.category]++
  return result
})

const viewport = ref<HTMLElement>()
const columns = ref(2)
const page = ref(0)
const auto = ref(true)
const holdUntil = ref(0)
const perPage = computed(() => columns.value * 2)
const pages = computed(() => Math.max(1, Math.ceil(members.value.length / perPage.value)))
const visible = computed(() =>
  members.value.slice(page.value * perPage.value, (page.value + 1) * perPage.value),
)
watch(
  viewport,
  (element, _, cleanup) => {
    if (!element) return
    const measure = () => {
      const next = element.clientWidth >= 540 ? 3 : element.clientWidth >= 350 ? 2 : 1
      if (next === columns.value) return
      const first = page.value * perPage.value
      columns.value = next
      page.value = Math.min(pages.value - 1, Math.floor(first / perPage.value))
    }
    measure()
    if (typeof ResizeObserver === 'undefined') return
    const observer = new ResizeObserver(measure)
    observer.observe(element)
    cleanup(() => observer.disconnect())
  },
  { flush: 'post' },
)
function go(delta: number, manual: boolean) {
  if (manual) hold()
  if (!manual && viewport.value?.contains(document.activeElement)) {
    viewport.value.focus({ preventScroll: true })
  }
  page.value = (page.value + delta + pages.value) % pages.value
  if (viewport.value) viewport.value.scrollTop = 0
}
function toggleAuto() {
  auto.value = !auto.value
  holdUntil.value = 0
}
function select(id: string) {
  holdUntil.value = Date.now() + 30_000
  emit('select', id)
}
function hold() {
  holdUntil.value = Date.now() + 30_000
}
watch([auto, holdUntil, pages, page, () => props.suspended], (_, __, cleanup) => {
  if (page.value >= pages.value) {
    page.value = pages.value - 1
    return
  }
  if (!auto.value || pages.value < 2 || props.suspended) return
  const remaining = holdUntil.value - Date.now()
  const delay = remaining > 0 ? remaining : 5000
  const timer = window.setTimeout(() => go(1, false), delay)
  cleanup(() => window.clearTimeout(timer))
})

type Member = (typeof members.value)[number]
const readout = (n: number | null | undefined, unit: string) =>
  n == null || !Number.isFinite(n) ? '—' : formatMeasurement(n) + ' ' + unit
function signals(member: Member) {
  const { unit } = member
  const tile = deviceTileSnapshot(unit, props.frame)
  const rec = deviceMonitorReading(props.frame, unit.id, props.initialAt, unit)
  return [
    ['有功', readout(tile.actual == null ? null : tile.actual / 1000, 'MW')],
    ['无功', readout(rec.reactiveKvar, 'kvar')],
    ['机舱风速', readout(rec.windSpeed, 'm/s')],
    ['叶轮转速', readout(rec.rotorRpm, 'rpm')],
    [
      '限功率',
      tile.limit === null ? '不限' : readout(tile.limit == null ? null : tile.limit / 1000, 'MW'),
    ],
    ['理论有功', readout(tile.theoretical == null ? null : tile.theoretical / 1000, 'MW')],
    ['偏航角', readout(rec.yawDeg, '°')],
    ['桨距角', readout(rec.pitchDeg, '°')],
  ]
}
</script>

<template>
  <template v-if="members.length">
    <div class="heat-toolbar">
      <ul class="heat-legend" aria-label="机组分类">
        <li v-for="category in categories" :key="category.key" :data-heat="category.key">
          <el-icon aria-hidden="true"><component :is="category.icon" /></el-icon>
          <span>{{ category.label }}</span
          ><strong>{{ counts[category.key] }}</strong>
        </li>
      </ul>
      <div v-if="pages > 1" class="heat-controls" aria-label="机组轮播">
        <el-button :icon="ArrowLeft" size="small" aria-label="上一页机组" @click="go(-1, true)" />
        <span class="app-caption" aria-label="当前页">{{ page + 1 }} / {{ pages }}</span>
        <el-button :icon="ArrowRight" size="small" aria-label="下一页机组" @click="go(1, true)" />
        <el-button
          :icon="auto ? VideoPause : VideoPlay"
          size="small"
          :aria-label="auto ? '暂停自动轮播' : '开始自动轮播'"
          @click="toggleAuto"
          >{{ auto ? '暂停' : '播放' }}</el-button
        >
      </div>
    </div>
    <div
      ref="viewport"
      class="heat-viewport"
      role="region"
      aria-label="全场机组状态窗口"
      tabindex="0"
      @wheel.passive="hold"
      @pointerdown="hold"
      @keydown.left.self.prevent="go(-1, true)"
      @keydown.right.self.prevent="go(1, true)"
    >
      <ul :key="page" class="device-status-grid" :style="{ '--heat-columns': columns }">
        <li v-for="tile in visible" :key="tile.unit.id">
          <button
            type="button"
            class="device-status-tile"
            :data-heat="tile.heat"
            aria-haspopup="dialog"
            @focus="hold"
            @click="select(tile.unit.id)"
          >
            <span class="heat-tile-head">
              <strong class="heat-device-id">{{ tile.unit.id }}</strong>
              <span class="heat-state">
                <el-icon aria-hidden="true">
                  <component :is="tile.state.icon" />
                </el-icon>
                {{ tile.state.label }}
                <span v-if="tile.status !== 'offline'" class="heat-operation">
                  · {{ tile.status === 'running' ? '运行' : '停机' }}
                </span>
              </span>
            </span>
            <span class="heat-readings">
              <span v-for="[label, value] in signals(tile)" :key="label" class="heat-reading">
                <span>{{ label }}</span
                ><strong>{{ value }}</strong>
              </span>
            </span>
            <span v-if="tile.event || tile.status === 'offline'" class="heat-event">
              {{
                tile.status === 'offline'
                  ? tile.event
                    ? '末次：' + tile.event.message
                    : '通信中断'
                  : tile.event?.message
              }}
            </span>
          </button>
        </li>
      </ul>
    </div>
  </template>
  <p v-else class="app-caption">当前风场暂无机组</p>
</template>

<style scoped>
.heat-toolbar,
.heat-legend,
.heat-legend li,
.heat-controls,
.heat-tile-head,
.heat-state {
  display: flex;
  align-items: center;
  gap: var(--app-space-1);
}
.heat-toolbar {
  flex-wrap: wrap;
  justify-content: space-between;
  gap: var(--app-space-2);
  margin-block-end: var(--app-space-2);
}
.heat-legend,
.device-status-grid {
  margin: 0;
  padding: 0;
  list-style: none;
}
.heat-legend {
  flex-wrap: wrap;
  gap: var(--app-space-2);
  color: var(--app-text-secondary);
  font-size: var(--app-font-caption);
}
.heat-legend strong,
.heat-controls,
.heat-readings {
  font-variant-numeric: tabular-nums;
}
.heat-controls :deep(.el-button + .el-button) {
  margin-inline-start: 0;
}
.heat-controls .app-caption {
  text-align: center;
  min-inline-size: 4ch;
}
.heat-viewport {
  flex: 1 1 0;
  min-block-size: var(--app-chart-height-md);
  max-block-size: var(--app-chart-height-lg);
  overflow: auto;
  scrollbar-width: thin;
}
.device-status-grid {
  display: grid;
  grid-template-columns: repeat(var(--heat-columns), minmax(0, 1fr));
  gap: var(--app-space-2);
}
.device-status-grid > li {
  min-width: 0;
}
.device-status-tile {
  display: grid;
  align-content: start;
  gap: var(--app-space-1);
  box-sizing: border-box;
  width: 100%;
  min-height: 100%;
  padding: var(--app-space-2);
  color: var(--app-text-primary);
  background: var(--heat-bg);
  border: 1px solid var(--heat-border);
  border-radius: var(--app-control-radius);
  text-align: start;
  font: inherit;
  font-size: var(--app-font-caption);
  line-height: var(--app-line-height-compact);
  cursor: pointer;
}
.device-status-tile:hover,
.device-status-tile:focus-visible {
  outline: 1px solid var(--app-action-primary);
  outline-offset: -1px;
}
.heat-legend .el-icon,
.heat-state,
.heat-event {
  color: var(--heat-ink);
}
.heat-tile-head {
  flex-wrap: wrap;
  justify-content: space-between;
  padding-block-end: var(--app-space-1);
  border-block-end: 1px solid var(--heat-border);
}
.heat-device-id {
  font-family: ui-monospace, monospace;
  white-space: nowrap;
}
.heat-state {
  white-space: nowrap;
}
.heat-operation {
  color: var(--app-text-regular);
}
.heat-readings {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  column-gap: var(--app-space-2);
  row-gap: calc(var(--app-space-1) / 2);
}
.heat-reading {
  display: grid;
  color: var(--app-text-secondary);
}
.heat-reading strong {
  white-space: nowrap;
  color: var(--app-text-primary);
  font-weight: var(--app-font-weight-semibold);
}
.heat-event {
  overflow-wrap: anywhere;
}
[data-heat='running'],
[data-heat='normal'] {
  --heat-ink: var(--app-status-healthy);
  --heat-bg: var(--el-color-success-light-9);
  --heat-border: var(--el-color-success-light-7);
}
[data-heat='stopped'] {
  --heat-ink: var(--app-status-info);
  --heat-bg: var(--el-color-primary-light-9);
  --heat-border: var(--el-color-primary-light-7);
}
[data-heat='warning'] {
  --heat-ink: var(--app-status-warning);
  --heat-bg: var(--el-color-warning-light-9);
  --heat-border: var(--el-color-warning-light-7);
}
[data-heat='fault'] {
  --heat-ink: var(--app-status-fault);
  --heat-bg: var(--el-color-danger-light-9);
  --heat-border: var(--el-color-danger-light-7);
}
[data-heat='offline'] {
  --heat-ink: var(--app-text-secondary);
  --heat-bg: var(--app-bg-subtle);
  --heat-border: var(--app-border);
}
</style>
