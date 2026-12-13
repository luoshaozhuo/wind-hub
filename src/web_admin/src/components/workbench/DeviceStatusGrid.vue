<script setup lang="ts">
import { computed } from 'vue'
import {
  CircleCheckFilled,
  CircleCloseFilled,
  Connection,
  VideoPause,
  WarningFilled,
} from '@element-plus/icons-vue'
import { deviceTileSnapshot } from '../../domain/deviceOverview'
import type { EnergyFrame } from '../../domain/energyTelemetry'
import type { EnergyDevice } from '../../domain/workbench'
import { formatMeasurement } from '../../utils/format'

const props = defineProps<{ units: readonly EnergyDevice[]; frame?: EnergyFrame | null }>()
const emit = defineEmits<{ select: [id: string] }>()
const tiles = computed(() =>
  props.units.map((unit) => ({ id: unit.id, ...deviceTileSnapshot(unit, props.frame) })),
)
const statuses = {
  running: { label: '运行中', icon: CircleCheckFilled },
  stopped: { label: '已停机', icon: VideoPause },
  offline: { label: '通信中断', icon: Connection },
}
const value = (n: number | null) => formatMeasurement(n)
</script>

<template>
  <ul v-if="tiles.length" class="device-status-grid" aria-label="全场机组实时状态">
    <li v-for="tile in tiles" :key="tile.id">
      <button
        type="button"
        class="device-status-tile"
        :data-state="tile.status"
        :data-event="tile.event?.level"
        aria-haspopup="dialog"
        @click="emit('select', tile.id)"
      >
        <span class="tile-heading">
          <strong>{{ tile.id }}</strong>
          <span class="tile-state">
            <el-icon aria-hidden="true"><component :is="statuses[tile.status].icon" /></el-icon>
            {{ statuses[tile.status].label }}
          </span>
        </span>
        <span
          v-if="tile.event"
          class="tile-event"
          :title="(tile.status === 'offline' ? '末次故障或告警：' : '') + tile.event.message"
          :aria-label="(tile.status === 'offline' ? '末次记录：' : '') + tile.event.message"
        >
          <el-icon aria-hidden="true">
            <CircleCloseFilled v-if="tile.event.level === 'error'" />
            <WarningFilled v-else />
          </el-icon>
          <span>{{ tile.event.message }}{{ tile.status === 'offline' ? '（末次）' : '' }}</span>
        </span>
        <span v-else class="tile-event tile-event-empty">
          {{ tile.status === 'offline' ? '故障状态未知' : '无未恢复故障' }}
        </span>
        <span class="tile-reading tile-reading-primary">
          <span>实测有功</span>
          <strong>{{ value(tile.actual) }} <small v-if="tile.actual != null">kW</small></strong>
        </span>
        <span class="tile-reading">
          <span>限功率</span>
          <strong
            >{{ tile.limit === null ? '不限' : value(tile.limit ?? null) }}
            <small v-if="tile.limit != null">kW</small></strong
          >
        </span>
        <span class="tile-reading">
          <span title="按机舱风速和示例机型曲线估算，非实测">理论有功</span>
          <strong
            >{{ value(tile.theoretical) }} <small v-if="tile.theoretical != null">kW</small></strong
          >
        </span>
      </button>
    </li>
  </ul>
  <p v-else class="app-caption">当前风场暂无机组</p>
</template>

<style scoped>
.device-status-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(min(100%, 9.5rem), 1fr));
  gap: var(--app-space-2);
  margin: 0;
  padding: 0;
  list-style: none;
}
.device-status-tile {
  display: grid;
  gap: var(--app-space-1);
  width: 100%;
  height: 100%;
  min-width: 0;
  padding: var(--app-space-2) var(--app-space-3);
  text-align: start;
  color: var(--app-text-primary);
  background: var(--app-bg-subtle);
  border: 1px solid var(--app-border-soft);
  border-radius: var(--app-control-radius);
  font-size: var(--app-font-body);
  line-height: var(--app-line-height-compact);
  cursor: pointer;
}
.device-status-tile:hover,
.device-status-tile:focus-visible {
  border-color: var(--app-action-primary);
}
.device-status-tile:focus-visible {
  outline: 2px solid var(--app-action-primary);
  outline-offset: 1px;
}
.tile-heading,
.tile-reading,
.tile-state,
.tile-event {
  display: flex;
  align-items: center;
  min-width: 0;
  gap: var(--app-space-1);
}
.tile-heading,
.tile-reading {
  justify-content: space-between;
}
.tile-state,
.tile-event,
.tile-reading > span,
.tile-reading small {
  font-size: var(--app-font-caption);
}
.tile-state,
.tile-reading > span,
.tile-reading small {
  color: var(--app-text-secondary);
}
.tile-state {
  white-space: nowrap;
}
[data-state='running'] .tile-state .el-icon {
  color: var(--el-color-success);
}
[data-state='offline'] .tile-state {
  color: var(--app-status-fault);
}
.tile-event {
  padding-block-end: var(--app-space-1);
  border-block-end: 1px solid var(--app-border-soft);
}
.tile-event > span {
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
}
.tile-event .el-icon {
  flex: none;
}
[data-event='error'] .tile-event {
  color: var(--app-status-fault);
}
[data-event='warning'] .tile-event {
  color: var(--app-status-warning);
}
.tile-event-empty {
  color: var(--app-text-secondary);
}
.tile-reading strong {
  font-weight: var(--app-font-weight-medium);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}
.tile-reading-primary strong {
  font-weight: var(--app-font-weight-semibold);
}
</style>
