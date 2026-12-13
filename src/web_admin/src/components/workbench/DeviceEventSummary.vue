<script setup lang="ts">
import { computed, ref } from 'vue'
import { ArrowRight, CircleCloseFilled, WarningFilled } from '@element-plus/icons-vue'
import type { DeviceMonitorEvent } from '../../domain/deviceOverview'
import { formatTimestamp } from '../../utils/format'
import WorkbenchPanel from './WorkbenchPanel.vue'

const props = defineProps<{
  kind: 'faults' | 'alarms'
  events: readonly DeviceMonitorEvent[]
}>()
const opened = ref(false)
const title = computed(() => (props.kind === 'faults' ? '全场未恢复故障' : '全场未确认告警'))
const empty = computed(() => (props.kind === 'faults' ? '暂无未恢复故障' : '暂无未确认告警'))
const preview = computed(() => props.events.slice(0, 2))
const stamp = (at: number) => formatTimestamp(new Date(at))
</script>

<template>
  <div class="event-tile" :data-kind="kind">
    <WorkbenchPanel compact :title="title" class="event-summary">
      <template #title>
        <span class="event-title">
          <el-icon v-if="events.length" class="event-indicator" aria-hidden="true">
            <CircleCloseFilled v-if="kind === 'faults'" />
            <WarningFilled v-else />
          </el-icon>
          {{ title }}
        </span>
      </template>
      <template #actions>
        <span class="event-more" aria-hidden="true">
          <el-badge
            :value="String(events.length)"
            :type="events.length ? (kind === 'faults' ? 'danger' : 'warning') : 'info'"
          />
          <el-icon><ArrowRight /></el-icon>
        </span>
      </template>
      <ol v-if="preview.length" class="event-list" :aria-label="title + '，最新两条'">
        <li v-for="event in preview" :key="event.device + ':' + event.id" class="event-row">
          <strong>{{ event.device }}</strong>
          <span>{{ event.message }}</span>
          <time class="app-caption" :datetime="new Date(event.at).toISOString()">
            {{ stamp(event.at) }}
          </time>
        </li>
      </ol>
      <p v-else class="app-caption event-empty">{{ empty }}</p>
    </WorkbenchPanel>
    <button
      type="button"
      class="event-open"
      :aria-label="'查看全部' + title + '，共 ' + events.length + ' 条'"
      aria-haspopup="dialog"
      @click="opened = true"
    />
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
      <el-empty v-else :description="empty" />
    </el-drawer>
  </div>
</template>

<style scoped>
.event-tile {
  position: relative;
  min-width: 0;
}
.event-summary {
  height: 100%;
}
.event-title,
.event-more {
  display: inline-flex;
  align-items: center;
  gap: var(--app-space-1);
}
.event-title {
  gap: var(--app-space-2);
  line-height: var(--app-line-height-compact);
}
.event-more {
  white-space: nowrap;
  color: var(--app-text-secondary);
}
.event-indicator {
  box-sizing: content-box;
  flex: none;
  padding: var(--app-space-1);
  color: var(--app-status-warning);
  background: var(--el-color-warning-light-9);
  border-radius: var(--app-control-radius);
}
[data-kind='faults'] .event-indicator {
  color: var(--app-status-fault);
  background: var(--el-color-danger-light-9);
}
.event-open {
  position: absolute;
  inset: 0;
  width: 100%;
  padding: 0;
  border: 0;
  border-radius: var(--app-card-radius);
  background: transparent;
  cursor: pointer;
}
.event-open:focus-visible {
  outline: 2px solid var(--app-action-primary);
  outline-offset: -2px;
}
.event-tile:hover .event-summary,
.event-tile:focus-within .event-summary {
  --el-card-border-color: var(--app-action-primary);
}
.event-tile:hover .event-more,
.event-tile:focus-within .event-more {
  color: var(--app-action-primary);
}
.event-list {
  margin: 0;
  padding: 0;
  list-style: none;
}
.event-row {
  display: grid;
  grid-template-columns: max-content minmax(0, 1fr);
  column-gap: var(--app-space-2);
  align-items: baseline;
  padding-block: var(--app-space-1);
  color: var(--app-text-primary);
  font-size: var(--app-font-body);
  line-height: var(--app-line-height-compact);
  overflow-wrap: anywhere;
}
.event-row + .event-row {
  border-block-start: 1px solid var(--app-border-soft);
}
.event-row:first-child {
  padding-block-start: 0;
}
.event-row:last-child {
  padding-block-end: 0;
}
.event-row strong {
  font-weight: var(--app-font-weight-semibold);
}
.event-row time {
  grid-column: 2;
  font-variant-numeric: tabular-nums;
}
.event-detail .event-row {
  padding-block: var(--app-space-3);
}
.event-empty {
  margin: 0;
}
</style>
