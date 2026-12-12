<script setup lang="ts">
import { ArrowRight, WindPower } from '@element-plus/icons-vue'
import { energyUnitModes, type EnergyDevice } from '../../domain/workbench'
import { EMPTY, formatTimestamp } from '../../utils/format'

defineProps<{ units: readonly EnergyDevice[] }>()
const emit = defineEmits<{ select: [id: string] }>()

const number = new Intl.NumberFormat('zh-CN', { maximumFractionDigits: 1 })
const valueWithUnit = (value: number | null | undefined, unit: string) =>
  value != null && Number.isFinite(value) ? number.format(value) + unit : EMPTY
const modeLabel = (unit: EnergyDevice) =>
  energyUnitModes.find(({ id }) => id === unit.generationMode)?.label ?? EMPTY
const latestAlarms = (unit: EnergyDevice) =>
  [...unit.monitor.alarms].sort((a, b) => b.at - a.at).slice(0, 3)
const severity = { error: '故障', warning: '告警', info: '提示' }
const timeLabel = (at: number) => (Number.isFinite(at) ? formatTimestamp(new Date(at)) : EMPTY)
</script>

<template>
  <section aria-label="机组列表">
    <div v-if="units.length" class="unit-cards">
      <article v-for="unit in units" :key="unit.id" class="unit-tile">
        <el-card shadow="never" class="unit-panel">
          <header class="unit-heading">
            <div class="unit-identity">
              <el-icon class="unit-icon" aria-hidden="true"><WindPower /></el-icon>
              <div>
                <h3 class="app-panel-title">{{ unit.id }}</h3>
                <span v-if="unit.group" class="app-caption">{{ unit.group }}</span>
              </div>
            </div>
            <el-tag size="small" effect="plain" :type="unit.communicating ? 'success' : 'info'">
              {{ unit.communicating ? '通信正常' : '通信中断' }}
            </el-tag>
            <el-icon class="unit-chevron" aria-hidden="true"><ArrowRight /></el-icon>
          </header>
          <dl class="unit-state">
            <div>
              <dt>运行状态</dt>
              <dd>
                {{ unit.communicating ? (unit.monitor.running ? '运行中' : '已停机') : EMPTY }}
              </dd>
            </div>
            <div>
              <dt>限功率</dt>
              <dd
                :class="{
                  'unit-limited': unit.communicating && unit.monitor.limitKw !== null,
                }"
              >
                {{
                  !unit.communicating
                    ? EMPTY
                    : unit.monitor.limitKw === null
                      ? '未限功率'
                      : valueWithUnit(unit.monitor.limitKw, ' kW')
                }}
              </dd>
            </div>
            <div>
              <dt>控制模式</dt>
              <dd>{{ unit.communicating ? modeLabel(unit) : EMPTY }}</dd>
            </div>
          </dl>
          <dl class="unit-telemetry">
            <div>
              <dt>机舱风速</dt>
              <dd>
                {{ unit.communicating ? valueWithUnit(unit.nacelleWindSpeed, ' m/s') : EMPTY }}
              </dd>
            </div>
            <div>
              <dt>偏航角</dt>
              <dd>{{ unit.communicating ? valueWithUnit(unit.monitor.yawDeg, '°') : EMPTY }}</dd>
            </div>
            <div>
              <dt>桨距角</dt>
              <dd>{{ unit.communicating ? valueWithUnit(unit.monitor.pitchDeg, '°') : EMPTY }}</dd>
            </div>
          </dl>
          <footer class="unit-alarms">
            <h4 class="app-caption">
              {{ unit.communicating ? '最新告警（最多 3 条）' : '历史告警（最近 3 条）' }}
            </h4>
            <ul v-if="unit.monitor.alarms.length">
              <li v-for="alarm in latestAlarms(unit)" :key="alarm.id">
                <span class="alarm-level" :data-level="alarm.level">{{
                  severity[alarm.level]
                }}</span>
                <span class="alarm-message">{{ alarm.message }}</span>
                <time class="app-caption" :title="timeLabel(alarm.at)">{{
                  timeLabel(alarm.at)
                }}</time>
              </li>
            </ul>
            <p v-else class="app-caption">
              {{ unit.communicating ? '暂无告警' : '无历史告警记录' }}
            </p>
          </footer>
        </el-card>
        <button
          class="unit-open"
          type="button"
          :aria-label="'查看 ' + unit.id + ' 机组详情'"
          aria-haspopup="dialog"
          @click="emit('select', unit.id)"
        />
      </article>
    </div>
    <el-empty v-else description="当前风场暂无机组" :image-size="56" />
  </section>
</template>

<style scoped>
.unit-cards {
  display: grid;
  gap: var(--app-card-gap);
  grid-template-columns: repeat(auto-fill, minmax(min(100%, var(--app-card-min-width)), 1fr));
}
.unit-tile {
  position: relative;
  min-width: 0;
}
.unit-panel {
  --el-card-padding: var(--app-space-3);
  min-width: 0;
  height: 100%;
}
.unit-heading,
.unit-identity {
  display: flex;
  align-items: center;
  gap: var(--app-space-2);
}
.unit-identity {
  flex: 1;
  min-width: 0;
  overflow-wrap: anywhere;
}
.unit-chevron {
  flex: none;
  color: var(--app-text-secondary);
}
.unit-icon {
  flex: none;
  color: var(--app-action-primary);
  font-size: var(--app-font-section-title);
}
.unit-state,
.unit-telemetry {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: var(--app-space-1);
  margin: var(--app-space-2) 0 0;
}
.unit-state {
  padding: var(--app-space-2);
  border-radius: var(--app-control-radius);
  background: var(--app-bg-subtle);
}
.unit-telemetry {
  padding-inline: var(--app-space-2);
}
.unit-state dt,
.unit-telemetry dt {
  color: var(--app-text-secondary);
  font-size: var(--app-font-caption);
}
.unit-state dd,
.unit-telemetry dd {
  margin: var(--app-space-1) 0 0;
  color: var(--app-text-primary);
  font-size: var(--app-font-body);
  font-weight: var(--app-font-weight-semibold);
  font-variant-numeric: tabular-nums;
  overflow-wrap: anywhere;
}
.unit-state .unit-limited {
  color: var(--app-status-warning);
}
.unit-alarms {
  margin-top: var(--app-space-2);
  padding-top: var(--app-space-2);
  border-top: 1px solid var(--app-border-soft);
}
.unit-alarms h4,
.unit-alarms p {
  margin: 0;
}
.unit-alarms ul {
  display: grid;
  gap: var(--app-space-1);
  margin: var(--app-space-1) 0 0;
  padding: 0;
  list-style: none;
}
.unit-alarms li {
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 0 var(--app-space-1);
  color: var(--app-text-regular);
  font-size: var(--app-font-caption);
}
.alarm-level {
  flex: none;
  color: var(--app-status-info);
  font-weight: var(--app-font-weight-semibold);
}
.alarm-level[data-level='warning'] {
  color: var(--app-status-warning);
}
.alarm-level[data-level='error'] {
  color: var(--app-status-fault);
}
.alarm-message {
  flex: 1 1 auto;
  min-width: 0;
  overflow-wrap: anywhere;
}
.unit-alarms time {
  flex: none;
  font-variant-numeric: tabular-nums;
}
.unit-open {
  position: absolute;
  inset: 0;
  width: 100%;
  border: 0;
  border-radius: var(--app-card-radius);
  background: transparent;
  cursor: pointer;
}
.unit-open:focus-visible {
  outline: 2px solid var(--app-action-primary);
  outline-offset: -2px;
}
.unit-tile:hover .unit-panel,
.unit-tile:focus-within .unit-panel {
  --el-card-border-color: var(--app-action-primary);
}
</style>
