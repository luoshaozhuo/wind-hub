<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import {
  ArrowLeft,
  ArrowRight,
  CircleCheckFilled,
  CircleCloseFilled,
  Connection,
  Link,
  Location,
  Monitor,
  Odometer,
  SwitchButton,
  WarningFilled,
} from '@element-plus/icons-vue'
import {
  deviceControlMode,
  deviceControlModes,
  deviceMonitorReading,
  deviceTileSnapshot,
  heatmapDeviceStatus,
  latestOutstandingEvents,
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
      const events = latestOutstandingEvents([unit])
      const mode = deviceControlMode(unit)
      return { unit, category, mode, faults: events.faults.length, alarms: events.alarms.length }
    })
    .sort(
      (a, b) =>
        order.indexOf(a.category) - order.indexOf(b.category) || byId.compare(a.unit.id, b.unit.id),
    ),
)
const counts = computed(() => {
  const result = { fault: 0, warning: 0, offline: 0, normal: 0, connected: 0, limited: 0 }
  for (const { category, unit } of members.value) {
    result[category]++
    if (!unit.communicating) continue
    if (unit.monitor.gridConnected) result.connected++
    if (unit.monitor.limitKw != null) result.limited++
  }
  return result
})

const viewport = ref<HTMLElement>()
const columns = ref(2)
const page = ref(0)
const hovered = ref(false)
const reducedMotion = ref(false)
let preference: MediaQueryList | undefined
const syncMotion = () => {
  reducedMotion.value = preference?.matches ?? false
}
onMounted(() => {
  preference = window.matchMedia?.('(prefers-reduced-motion: reduce)')
  syncMotion()
  preference?.addEventListener('change', syncMotion)
})
onBeforeUnmount(() => preference?.removeEventListener('change', syncMotion))
function pauseOnHover(event: PointerEvent) {
  if (event.pointerType !== 'touch') hovered.value = true
}
const holdUntil = ref(0)
const perPage = 9
const pages = computed(() => Math.max(1, Math.ceil(members.value.length / perPage)))
const visible = computed(() =>
  members.value.slice(page.value * perPage, (page.value + 1) * perPage),
)
watch(
  viewport,
  (element, _, cleanup) => {
    if (!element) return
    const measure = () => {
      columns.value = element.clientWidth >= 420 ? 3 : element.clientWidth >= 285 ? 2 : 1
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
function select(id: string) {
  holdUntil.value = Date.now() + 30_000
  emit('select', id)
}
function hold() {
  holdUntil.value = Date.now() + 30_000
}
watch(
  [hovered, reducedMotion, holdUntil, pages, page, () => props.suspended],
  (_, __, cleanup) => {
    if (page.value >= pages.value) {
      page.value = pages.value - 1
      return
    }
    if (hovered.value || reducedMotion.value || pages.value < 2 || props.suspended) return
    const remaining = holdUntil.value - Date.now()
    const delay = remaining > 0 ? remaining : 5000
    const timer = window.setTimeout(() => go(1, false), delay)
    cleanup(() => window.clearTimeout(timer))
  },
  { immediate: true },
)

type Member = (typeof members.value)[number]
const modeIcons = { local: Location, 'follow-farm': Connection, central: Monitor }
const indicatorLegend = computed(() => [
  ...deviceControlModes.map(({ id, label }) => ({ key: id, label, icon: modeIcons[id] })),
  { key: 'unknown', label: '模式未知', icon: SwitchButton },
  { key: 'connected', label: '并网', icon: Link, count: counts.value.connected },
  { key: 'limited', label: '限功率', icon: Odometer, count: counts.value.limited },
  { key: 'fault', label: '故障数', icon: CircleCloseFilled },
  { key: 'alarm', label: '告警数', icon: WarningFilled },
])
const modeLabel = (member: Member) => deviceControlModes.find(({ id }) => id === member.mode)?.label
const readout = (n: number | null | undefined) =>
  n == null || !Number.isFinite(n) ? '—' : formatMeasurement(n)
function signals({ unit }: Member) {
  const rec = deviceMonitorReading(props.frame, unit.id, props.initialAt, unit)
  return [
    ['额定', 'MW', readout(unit.ratedKw / 1000)],
    ['有功', 'MW', readout(rec.powerKw == null ? null : rec.powerKw / 1000)],
    ['无功', 'kvar', readout(rec.reactiveKvar)],
    ['转速', 'rpm', readout(rec.rotorRpm)],
    ['风速', 'm/s', readout(rec.windSpeed)],
    ['桨距', '°', readout(rec.pitchDeg)],
    ['偏航', '°', readout(rec.yawDeg)],
  ]
}
</script>

<template>
  <div
    v-if="members.length"
    class="device-status-board"
    @pointerenter="pauseOnHover"
    @pointerleave="hovered = false"
  >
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
      </div>
    </div>
    <ul class="heat-legend heat-icon-legend" aria-label="卡片状态图标">
      <li v-for="indicator in indicatorLegend" :key="indicator.key" :data-indicator="indicator.key">
        <el-icon aria-hidden="true"><component :is="indicator.icon" /></el-icon>
        <span>{{ indicator.label }}</span>
        <strong v-if="indicator.count != null">{{ indicator.count }}</strong>
      </li>
    </ul>
    <div
      ref="viewport"
      class="heat-viewport"
      :data-columns="columns"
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
            :data-heat="tile.category"
            aria-haspopup="dialog"
            @focus="hold"
            @click="select(tile.unit.id)"
          >
            <span class="heat-tile-head">
              <strong class="heat-device-id">{{ tile.unit.id }}</strong>
              <span class="heat-indicators">
                <span
                  class="heat-indicator"
                  role="img"
                  :aria-label="'控制模式：' + (tile.unit.communicating ? modeLabel(tile) : '未知')"
                >
                  <el-icon aria-hidden="true"
                    ><component :is="tile.unit.communicating ? modeIcons[tile.mode] : SwitchButton"
                  /></el-icon>
                </span>
                <span
                  class="heat-indicator"
                  role="img"
                  :data-active="tile.unit.communicating && tile.unit.monitor.gridConnected"
                  :aria-label="
                    tile.unit.communicating
                      ? tile.unit.monitor.gridConnected
                        ? '已并网'
                        : '未并网'
                      : '并网状态未知'
                  "
                >
                  <el-icon aria-hidden="true"><Link /></el-icon>
                </span>
                <span
                  class="heat-indicator"
                  role="img"
                  :data-active="tile.unit.communicating && tile.unit.monitor.limitKw != null"
                  :aria-label="
                    tile.unit.communicating
                      ? tile.unit.monitor.limitKw == null
                        ? '不限功率'
                        : '限功率'
                      : '限功率状态未知'
                  "
                >
                  <el-icon aria-hidden="true"><Odometer /></el-icon>
                </span>
                <span
                  class="heat-indicator heat-indicator-fault"
                  :data-active="tile.faults > 0"
                  role="img"
                  :aria-label="
                    (tile.unit.communicating ? '' : '末次') + '未恢复故障 ' + tile.faults + ' 条'
                  "
                >
                  <el-icon aria-hidden="true"><CircleCloseFilled /></el-icon
                  ><span aria-hidden="true">{{ tile.faults }}</span>
                </span>
                <span
                  class="heat-indicator heat-indicator-alarm"
                  :data-active="tile.alarms > 0"
                  role="img"
                  :aria-label="
                    (tile.unit.communicating ? '' : '末次') + '未确认告警 ' + tile.alarms + ' 条'
                  "
                >
                  <el-icon aria-hidden="true"><WarningFilled /></el-icon
                  ><span aria-hidden="true">{{ tile.alarms }}</span>
                </span>
              </span>
            </span>
            <span class="heat-readings">
              <span v-for="[label, unit, value] in signals(tile)" :key="label" class="heat-reading">
                <span class="heat-reading-label"
                  ><span>{{ label }}</span
                  ><small>{{ unit }}</small></span
                >
                <strong>{{ value }}</strong>
              </span>
            </span>
          </button>
        </li>
      </ul>
    </div>
  </div>
  <p v-else class="app-caption">当前风场暂无机组</p>
</template>

<style scoped>
.device-status-board {
  display: flex;
  flex: 1 1 auto;
  flex-direction: column;
  min-width: 0;
  min-height: 0;
}

.heat-toolbar,
.heat-legend,
.heat-legend li,
.heat-controls,
.heat-tile-head,
.heat-indicators {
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
.heat-icon-legend {
  margin-block-end: var(--app-space-2);
}
.heat-icon-legend li {
  white-space: nowrap;
  --heat-ink: var(--app-text-regular);
}
.heat-icon-legend :is([data-indicator='connected'], [data-indicator='limited']) {
  --heat-ink: var(--app-status-info);
}
.heat-icon-legend [data-indicator='fault'] {
  --heat-ink: var(--app-status-fault);
}
.heat-icon-legend [data-indicator='alarm'] {
  --heat-ink: var(--app-status-warning);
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
.heat-viewport[data-columns='3'] {
  flex: 1 0 auto;
  min-block-size: max-content;
  max-block-size: none;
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
  grid-template-rows: auto 1fr;
  box-sizing: border-box;
  width: 100%;
  min-height: 100%;
  padding: 0;
  color: var(--app-text-primary);
  background: var(--app-bg-surface);
  border: 1px solid var(--app-border);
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
.heat-legend .el-icon {
  color: var(--heat-ink);
}
.heat-tile-head {
  justify-content: space-between;
  padding: var(--app-space-2) var(--app-space-2) var(--app-space-1);
  border-block-end: 1px solid var(--app-border-soft);
  min-width: 0;
}
.heat-device-id {
  font-family: ui-monospace, monospace;
  white-space: nowrap;
}
.heat-indicators {
  gap: calc(var(--app-space-1) / 2);
  min-width: 0;
  justify-content: end;
}
.heat-indicator {
  display: inline-flex;
  align-items: center;
  gap: 1px;
  color: var(--app-text-regular);
  font-variant-numeric: tabular-nums;
}
.heat-indicator[data-active='true'] {
  color: var(--app-status-info);
}
.heat-indicator[data-active='false'] {
  color: var(--app-text-secondary);
  opacity: 0.62;
}
.heat-indicator-fault[data-active='true'] {
  color: var(--app-status-fault);
}
.heat-indicator-alarm[data-active='true'] {
  color: var(--app-status-warning);
}
.heat-readings {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  align-content: start;
  padding: var(--app-space-1) var(--app-space-2) var(--app-space-2);
  background: var(--heat-bg);
  border-end-start-radius: calc(var(--app-control-radius) - 1px);
  border-end-end-radius: calc(var(--app-control-radius) - 1px);
  column-gap: var(--app-space-1);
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
.heat-reading-label {
  display: flex;
  align-items: baseline;
  gap: 2px;
  white-space: nowrap;
}
.heat-reading-label small {
  font-size: 0.9em;
}

[data-heat='running'],
[data-heat='normal'] {
  --heat-ink: var(--app-status-healthy);
  --heat-bg: var(--el-color-success-light-9);
}
[data-heat='stopped'] {
  --heat-ink: var(--app-status-info);
  --heat-bg: var(--el-color-primary-light-9);
}
[data-heat='warning'] {
  --heat-ink: var(--app-status-warning);
  --heat-bg: var(--el-color-warning-light-9);
}
[data-heat='fault'] {
  --heat-ink: var(--app-status-fault);
  --heat-bg: var(--el-color-danger-light-9);
}
[data-heat='offline'] {
  --heat-ink: var(--app-text-secondary);
  --heat-bg: var(--app-bg-subtle);
}
</style>
