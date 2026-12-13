<script setup lang="ts">
import { computed } from 'vue'
import type { DeviceMonitorEvent } from '../../domain/deviceOverview'
import { formatTimestamp } from '../../utils/format'
import WorkbenchPanel from './WorkbenchPanel.vue'

const props = defineProps<{
  kind: 'faults' | 'alarms'
  events: readonly DeviceMonitorEvent[]
}>()
const title = computed(() => (props.kind === 'faults' ? '全场未恢复故障' : '全场未确认告警'))
</script>

<template>
  <WorkbenchPanel compact :title="title" class="event-summary" :data-kind="kind">
    <template #actions><span class="app-caption">最新 10 条</span></template>
    <ol v-if="events.length" class="event-list" tabindex="0" :aria-label="title">
      <li v-for="event in events" :key="event.device + ':' + event.id" class="event-row">
        <strong>{{ event.device }}</strong>
        <span>{{ event.message }}</span>
        <time class="app-caption" :datetime="new Date(event.at).toISOString()">
          {{ formatTimestamp(new Date(event.at)) }}
        </time>
      </li>
    </ol>
    <p v-else class="app-caption event-empty">
      {{ kind === 'faults' ? '暂无未恢复故障' : '暂无未确认告警' }}
    </p>
  </WorkbenchPanel>
</template>

<style scoped>
.event-summary {
  min-width: 0;
}
.event-list {
  max-block-size: 7rem;
  margin: 0;
  padding: 0;
  list-style: none;
  overflow: auto;
}
.event-row {
  display: grid;
  grid-template-columns: max-content minmax(0, 1fr);
  gap: 0 var(--app-space-2);
  align-items: baseline;
  padding-block: var(--app-space-1);
  font-size: var(--app-font-caption);
  overflow-wrap: anywhere;
}
.event-row + .event-row {
  border-block-start: 1px solid var(--app-border-soft);
}
.event-row:first-child {
  padding-block-start: 0;
}
.event-row strong {
  color: var(--app-status-warning);
  font-weight: var(--app-font-weight-semibold);
}
[data-kind='faults'] .event-row strong {
  color: var(--app-status-fault);
}
.event-row time {
  grid-column: 2;
  font-variant-numeric: tabular-nums;
}
.event-empty {
  margin: 0;
}
</style>
