<script setup lang="ts">
import { computed, ref, shallowRef } from 'vue'
import {
  CircleCheckFilled,
  CircleCloseFilled,
  Connection,
  VideoPause,
  WarningFilled,
} from '@element-plus/icons-vue'
import { deviceTileSnapshot, heatmapDeviceStatus } from '../../domain/deviceOverview'
import type { EnergyFrame } from '../../domain/energyTelemetry'
import type { EnergyDevice } from '../../domain/workbench'
import { formatMeasurement } from '../../utils/format'

const props = defineProps<{ units: readonly EnergyDevice[]; frame?: EnergyFrame | null }>()
const emit = defineEmits<{ select: [id: string] }>()
const systems = {
  running: { label: '运行', status: '运行中', icon: CircleCheckFilled },
  stopped: { label: '停机', status: '已停机', icon: VideoPause },
  warning: { label: '告警', status: '未确认告警', icon: WarningFilled },
  fault: { label: '故障', status: '未恢复故障', icon: CircleCloseFilled },
  offline: { label: '失联', status: '通信中断', icon: Connection },
}
const tiles = computed(() =>
  props.units.map((unit) => {
    const tile = deviceTileSnapshot(unit, props.frame)
    return { id: unit.id, ...tile, heat: heatmapDeviceStatus(tile) }
  }),
)
type Tile = (typeof tiles.value)[number]
const counts = computed(() => {
  const result = { running: 0, stopped: 0, warning: 0, fault: 0, offline: 0 }
  for (const tile of tiles.value) result[tile.heat]++
  return result
})
const activeId = ref('')
const target = shallowRef<HTMLElement>()
const active = computed(() => tiles.value.find(({ id }) => id === activeId.value))
function showTile(event: Event, id: string) {
  target.value = event.currentTarget as HTMLElement
  activeId.value = id
}
function hideTile(id: string) {
  if (activeId.value === id) activeId.value = ''
}
function select(id: string) {
  hideTile(id)
  emit('select', id)
}
const kw = (n: number | null | undefined) => (n == null ? '—' : formatMeasurement(n) + ' kW')
const limitLabel = (tile: Tile) => (tile.limit === null ? '不限' : kw(tile.limit))
const operationLabel = (tile: Tile) => systems[tile.status].status
const eventLabel = (tile: Tile) => {
  if (!tile.event) return tile.status === 'offline' ? '故障状态未知' : '无未恢复故障'
  const kind = tile.event.level === 'error' ? '故障' : '告警'
  const prefix = tile.status === 'offline' ? '末次' : kind === '故障' ? '未恢复' : '未确认'
  return prefix + kind + '：' + tile.event.message
}
const describe = (tile: Tile) =>
  `${tile.id}，${operationLabel(tile)}，${eventLabel(tile)}，实测有功 ${kw(tile.actual)}，限功率 ${limitLabel(tile)}，理论有功估算 ${kw(tile.theoretical)}`
</script>

<template>
  <template v-if="tiles.length">
    <ul class="device-heat-legend" aria-label="机组状态图例">
      <li v-for="(state, key) in systems" :key="key" class="heat-legend-item" :data-heat="key">
        <el-icon aria-hidden="true"><component :is="state.icon" /></el-icon>
        <span>{{ state.label }}</span
        ><strong>{{ counts[key] }}</strong>
      </li>
    </ul>
    <ul class="device-status-grid" aria-label="全场机组状态热图">
      <li v-for="tile in tiles" :key="tile.id">
        <button
          type="button"
          class="device-status-tile"
          :data-heat="tile.heat"
          :aria-label="describe(tile)"
          aria-haspopup="dialog"
          @pointerenter="showTile($event, tile.id)"
          @focus="showTile($event, tile.id)"
          @pointerleave="hideTile(tile.id)"
          @blur="hideTile(tile.id)"
          @keydown.esc.stop="hideTile(tile.id)"
          @click="select(tile.id)"
        >
          <el-icon aria-hidden="true"><component :is="systems[tile.heat].icon" /></el-icon>
          <span class="heat-device-id">{{ tile.id }}</span>
        </button>
      </li>
    </ul>
    <el-tooltip
      :visible="!!active"
      :virtual-ref="target"
      virtual-triggering
      :enterable="false"
      placement="top"
    >
      <template #content>
        <div v-if="active" class="heat-detail">
          <strong>{{ active.id }} · {{ operationLabel(active) }}</strong>
          <span>{{ eventLabel(active) }}</span>
          <dl>
            <dt>实测有功</dt>
            <dd>{{ kw(active.actual) }}</dd>
            <dt>限功率</dt>
            <dd>{{ limitLabel(active) }}</dd>
            <dt>理论有功（估算）</dt>
            <dd>{{ kw(active.theoretical) }}</dd>
          </dl>
        </div>
      </template>
    </el-tooltip>
  </template>
  <p v-else class="app-caption">当前风场暂无机组</p>
</template>

<style scoped>
.device-heat-legend,
.device-status-grid {
  margin: 0;
  padding: 0;
  list-style: none;
}
.device-heat-legend {
  display: flex;
  flex-wrap: wrap;
  gap: var(--app-space-1) var(--app-space-2);
  margin-block-end: var(--app-space-2);
}
.heat-legend-item {
  display: inline-flex;
  align-items: center;
  gap: var(--app-space-1);
  color: var(--app-text-secondary);
  font-size: var(--app-font-caption);
}
.heat-legend-item strong {
  color: var(--app-text-primary);
  font-weight: var(--app-font-weight-semibold);
  font-variant-numeric: tabular-nums;
}
.device-status-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(min(100%, 2.7rem), 1fr));
  gap: var(--app-space-1);
  max-block-size: 21rem;
  overflow: auto;
}
.device-status-grid > li {
  min-width: 0;
}
.device-status-tile {
  display: grid;
  place-content: center;
  justify-items: center;
  gap: 1px;
  width: 100%;
  min-width: 0;
  block-size: calc(var(--app-space-6) + var(--app-space-1));
  padding: 0;
  color: var(--app-text-primary);
  background: var(--heat-bg);
  border: 1px solid var(--heat-border);
  border-radius: var(--app-control-radius);
  font-size: var(--app-font-caption);
  font-variant-numeric: tabular-nums;
  font-weight: var(--app-font-weight-medium);
  line-height: 1;
  cursor: pointer;
}
.device-status-tile:hover,
.device-status-tile:focus-visible {
  outline: 1px solid var(--app-action-primary);
  outline-offset: -1px;
}
.device-status-tile .el-icon,
.heat-legend-item .el-icon {
  color: var(--heat-ink);
}
.heat-device-id {
  display: block;
  max-width: 100%;
  font-family: ui-monospace, monospace;
  letter-spacing: -0.025em;
  white-space: nowrap;
  text-overflow: ellipsis;
  overflow: hidden;
}
[data-heat='running'] {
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
.heat-detail {
  display: grid;
  gap: var(--app-space-1);
}
.heat-detail dl {
  display: grid;
  grid-template-columns: auto auto;
  gap: 0 var(--app-space-3);
  margin: 0;
}
.heat-detail dd {
  margin: 0;
  text-align: end;
  font-variant-numeric: tabular-nums;
}
</style>
