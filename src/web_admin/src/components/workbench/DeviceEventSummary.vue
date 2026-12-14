<script setup lang="ts">
import { computed, ref, shallowRef } from 'vue'
import { ArrowRight, Bell, CircleCloseFilled, WarningFilled } from '@element-plus/icons-vue'
import type { DeviceMonitorEvent } from '../../domain/deviceOverview'
import { formatTimestamp } from '../../utils/format'
import WorkbenchPanel from './WorkbenchPanel.vue'

const props = defineProps<{
  faults: readonly DeviceMonitorEvent[]
  alarms: readonly DeviceMonitorEvent[]
}>()
const groups = [
  {
    key: 'faults',
    label: '未恢复故障',
    empty: '暂无未恢复故障',
    color: 'danger',
    icon: CircleCloseFilled,
  },
  {
    key: 'alarms',
    label: '未确认告警',
    empty: '暂无未确认告警',
    color: 'warning',
    icon: WarningFilled,
  },
] as const
type Group = (typeof groups)[number]
const opened = ref(false)
const selected = shallowRef<Group>(groups[0])
const events = computed(() => props[selected.value.key])
const title = computed(() => '全场' + selected.value.label)
function open(group: Group) {
  selected.value = group
  opened.value = true
}
function advanceRail(event: MouseEvent) {
  const rail = (event.currentTarget as HTMLElement).parentElement?.querySelector('.event-rail')
  if (!rail) return
  const last = rail.scrollWidth - rail.clientWidth
  const next =
    rail.scrollLeft >= last - 2 ? 0 : Math.min(last, rail.scrollLeft + rail.clientWidth * 0.85)
  const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches
  rail.scrollTo({ left: next, behavior: reduceMotion ? 'auto' : 'smooth' })
}
const stamp = (at: number) => formatTimestamp(new Date(at))
</script>

<template>
  <div class="event-tile">
    <WorkbenchPanel
      compact
      title="故障与告警"
      class="event-summary"
      body-class="event-summary-body"
    >
      <template #title>
        <span class="event-title"
          ><el-icon aria-hidden="true"><Bell /></el-icon>故障与告警</span
        >
      </template>
      <template #actions>
        <button
          v-for="group in groups"
          :key="group.key"
          type="button"
          class="event-count"
          :data-kind="group.key"
          :aria-label="'查看全部' + group.label + '，共 ' + props[group.key].length + ' 条'"
          aria-haspopup="dialog"
          @click="open(group)"
        >
          <el-badge :value="String(props[group.key].length)" :type="group.color" />
        </button>
      </template>
      <div v-for="group in groups" :key="group.key" class="event-track" :data-kind="group.key">
        <span class="event-kind"
          ><el-icon aria-hidden="true"><component :is="group.icon" /></el-icon
          >{{ group.label }}</span
        >
        <ol
          v-if="props[group.key].length"
          class="event-rail"
          :aria-label="group.label + '，横向滚动查看'"
          tabindex="0"
        >
          <li v-for="event in props[group.key]" :key="event.device + ':' + event.id">
            <button
              type="button"
              class="event-rail-item"
              aria-haspopup="dialog"
              @click="open(group)"
            >
              <strong>{{ event.device }}</strong>
              <span>{{ event.message }}</span>
              <time
                class="app-caption"
                :datetime="new Date(event.at).toISOString()"
                :title="stamp(event.at)"
              >
                {{ stamp(event.at).slice(11) }}
              </time>
            </button>
          </li>
        </ol>
        <span v-else class="app-caption">{{ group.empty }}</span>
        <el-button
          v-if="props[group.key].length > 2"
          size="small"
          :icon="ArrowRight"
          :aria-label="'横向滚动' + group.label"
          @click="advanceRail"
        />
      </div>
    </WorkbenchPanel>
    <el-drawer
      v-model="opened"
      :title="title"
      size="min(100%, var(--app-drawer-width-sm))"
      append-to-body
      destroy-on-close
    >
      <ol v-if="events.length" class="event-list event-detail" :aria-label="title + '，全部'">
        <li v-for="event in events" :key="event.device + ':' + event.id" class="event-row">
          <strong>{{ event.device }}</strong>
          <span>{{ event.message }}</span>
          <time class="app-caption" :datetime="new Date(event.at).toISOString()">
            {{ stamp(event.at) }}
          </time>
        </li>
      </ol>
      <el-empty v-else :description="selected.empty" />
    </el-drawer>
  </div>
</template>

<style scoped>
.event-tile {
  min-width: 0;
}
.event-summary {
  height: 100%;
}
.event-title,
.event-kind,
.event-rail-item {
  display: inline-flex;
  align-items: center;
  gap: var(--app-space-2);
}
.event-title > .el-icon,
.event-kind > .el-icon {
  box-sizing: content-box;
  padding: var(--app-space-1);
  border-radius: var(--app-control-radius);
}
.event-title > .el-icon {
  color: var(--app-status-info);
  background: var(--el-color-primary-light-9);
}
[data-kind='faults'] {
  --event-color: var(--app-status-fault);
  --event-background: var(--el-color-danger-light-9);
}
[data-kind='alarms'] {
  --event-color: var(--app-status-warning);
  --event-background: var(--el-color-warning-light-9);
}
.event-kind {
  color: var(--event-color);
  white-space: nowrap;
  font-size: var(--app-font-label);
  font-weight: var(--app-font-weight-semibold);
}
.event-kind > .el-icon {
  background: var(--event-background);
}
.event-count {
  display: grid;
  place-items: center;
  padding: 0;
  border: 0;
  background: none;
  color: inherit;
  cursor: pointer;
}
.event-tile :deep(.event-summary-body) {
  display: grid;
  gap: var(--app-space-2);
}
.event-track {
  display: grid;
  grid-template-columns: max-content minmax(0, 1fr) auto;
  align-items: center;
  gap: var(--app-space-2);
  min-width: 0;
}
.event-track + .event-track {
  padding-block-start: var(--app-space-2);
  border-block-start: 1px solid var(--app-border-soft);
}
.event-rail {
  display: flex;
  align-items: center;
  gap: var(--app-space-2);
  overflow-x: auto;
  scrollbar-width: thin;
  white-space: nowrap;
  min-width: 0;
  margin: 0;
  padding: 1px;
  list-style: none;
}
.event-rail li + li {
  padding-inline-start: var(--app-space-2);
  border-inline-start: 1px solid var(--app-border-soft);
}
.event-rail-item {
  min-width: max-content;
  padding: var(--app-space-1);
  border: 0;
  border-radius: var(--app-control-radius);
  color: var(--app-text-primary);
  background: transparent;
  cursor: pointer;
}
.event-rail-item:hover {
  background: var(--app-bg-subtle);
}
.event-rail-item,
.event-row {
  font-size: var(--app-font-body);
  line-height: var(--app-line-height-compact);
}
.event-rail-item time,
.event-row time {
  font-variant-numeric: tabular-nums;
}
.event-list {
  margin: 0;
  padding: 0;
  list-style: none;
}
.event-row {
  display: grid;
  grid-template-columns: max-content minmax(0, 1fr);
  gap: 0 var(--app-space-2);
  align-items: baseline;
  padding-block: var(--app-space-3);
  color: var(--app-text-primary);
  overflow-wrap: anywhere;
}
.event-row + .event-row {
  border-block-start: 1px solid var(--app-border-soft);
}
.event-row time {
  grid-column: 2;
}
</style>
