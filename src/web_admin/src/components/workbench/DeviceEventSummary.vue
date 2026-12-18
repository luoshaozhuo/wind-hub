<script setup lang="ts">
import { computed, ref, shallowRef, onMounted, onBeforeUnmount, nextTick, watch } from 'vue'
import { Bell, CircleCloseFilled, WarningFilled } from '@element-plus/icons-vue'
import type { DeviceMonitorEvent } from '../../domain/deviceOverview'
import { formatTimestamp } from '../../utils/format'
import WorkbenchPanel from './WorkbenchPanel.vue'

const props = defineProps<{
  faults: readonly DeviceMonitorEvent[]
  alarms: readonly DeviceMonitorEvent[]
  busy?: boolean
}>()
const emit = defineEmits<{ acknowledge: [event: DeviceMonitorEvent] }>()
const groups = [
  {
    key: 'faults',
    label: '未恢复故障',
    empty: '暂无未恢复故障',
    level: 'fault',
    icon: CircleCloseFilled,
  },
  {
    key: 'alarms',
    label: '未确认告警',
    empty: '暂无未确认告警',
    level: 'warning',
    icon: WarningFilled,
  },
] as const
type Group = (typeof groups)[number]
const pendingGroups = computed(() => groups.filter((group) => props[group.key].length > 0))
const opened = ref(false)
const selected = shallowRef<Group>(groups[0])
const events = computed(() => props[selected.value.key])
const title = computed(() => '全场' + selected.value.label)
function open(group: Group) {
  selected.value = group
  opened.value = true
}
const marquee = ref<Partial<Record<Group['key'], number>>>({})
const railRoot = ref<HTMLElement>()
let observer: ResizeObserver | undefined
function measureRails() {
  if (!railRoot.value) return
  for (const { key } of groups) {
    const frame = railRoot.value.querySelector<HTMLElement>('[data-rail="' + key + '"]')
    const track = frame?.querySelector<HTMLElement>('.event-cycle')
    const width = track?.offsetWidth ?? 0
    marquee.value[key] = frame && width > frame.clientWidth + 1 ? Math.max(12, width / 42) : 0
  }
}
function observeRails() {
  observer?.disconnect()
  railRoot.value
    ?.querySelectorAll('[data-rail], .event-cycle:not([aria-hidden])')
    .forEach((el) => observer?.observe(el))
  measureRails()
}
onMounted(() => {
  if (typeof ResizeObserver !== 'undefined') observer = new ResizeObserver(measureRails)
  observeRails()
})
onBeforeUnmount(() => observer?.disconnect())
watch([() => props.faults.length, () => props.alarms.length], () => {
  void nextTick(observeRails)
})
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
          v-for="group in pendingGroups"
          :key="group.key"
          type="button"
          class="event-count"
          :data-kind="group.key"
          :aria-label="'查看全部' + group.label + '，共 ' + props[group.key].length + ' 条'"
          aria-haspopup="dialog"
          @click="open(group)"
        >
          <span class="wh-count" :data-level="group.level">
            {{ props[group.key].length > 99 ? '99+' : props[group.key].length }}
          </span>
        </button>
      </template>
      <div ref="railRoot" class="event-tracks">
        <div v-for="group in groups" :key="group.key" class="event-track" :data-kind="group.key">
          <span class="event-kind">
            <el-icon aria-hidden="true"><component :is="group.icon" /></el-icon>{{ group.label }}
          </span>
          <button
            type="button"
            class="event-rail"
            :data-rail="group.key"
            :aria-label="'展开' + group.label + '，共 ' + props[group.key].length + ' 条'"
            aria-haspopup="dialog"
            @click="open(group)"
          >
            <span
              v-if="props[group.key].length"
              class="event-marquee"
              :class="{ 'event-marquee-moving': marquee[group.key] }"
              :style="{ '--event-duration': (marquee[group.key] ?? 0) + 's' }"
              aria-hidden="true"
            >
              <span
                v-for="cycle in marquee[group.key] ? 2 : 1"
                :key="cycle"
                class="event-cycle"
                :aria-hidden="cycle === 2 ? 'true' : undefined"
              >
                <span
                  v-for="event in props[group.key]"
                  :key="event.device + ':' + event.id + ':' + event.at"
                  class="event-rail-item"
                >
                  <strong>{{ event.device }}</strong>
                  <span>{{ event.message }}</span>
                  <time class="app-caption" :datetime="new Date(event.at).toISOString()">{{
                    stamp(event.at)
                  }}</time>
                </span>
              </span>
            </span>
            <span v-else class="app-caption">{{ group.empty }}</span>
          </button>
        </div>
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
        <li
          v-for="event in events"
          :key="event.device + ':' + event.id + ':' + event.at"
          class="event-row"
        >
          <strong>{{ event.device }}</strong>
          <span>{{ event.message }}</span>
          <time class="app-caption" :datetime="new Date(event.at).toISOString()">
            {{ stamp(event.at) }}
          </time>
          <el-button
            v-if="selected.key === 'alarms'"
            class="event-ack"
            size="small"
            :disabled="busy"
            :aria-label="'确认告警 ' + event.device + ' ' + event.message + ' ' + stamp(event.at)"
            @click="emit('acknowledge', event)"
            >确认</el-button
          >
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
.wh-count[data-level='warning'] {
  background: var(--app-status-warning);
  color: var(--app-on-warning);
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
.event-tracks {
  display: grid;
  gap: var(--app-space-2);
}
.event-track {
  display: grid;
  grid-template-columns: max-content minmax(0, 1fr);
  align-items: center;
  gap: var(--app-space-2);
  min-width: 0;
}
.event-track + .event-track {
  padding-block-start: var(--app-space-2);
  border-block-start: var(--app-line-thin) var(--app-border-soft);
}
.event-rail {
  display: block;
  box-sizing: border-box;
  overflow: hidden;
  min-width: 0;
  width: 100%;
  min-height: var(--el-component-size-small);
  padding: 0;
  border: 0;
  color: var(--app-text-primary);
  background: transparent;
  text-align: start;
  white-space: nowrap;
  cursor: pointer;
}
.event-rail:focus-visible {
  outline: var(--app-line-thin) var(--app-action-primary);
  outline-offset: -1px;
}
.event-marquee,
.event-cycle {
  display: inline-flex;
  align-items: center;
  width: max-content;
}
.event-cycle {
  flex: none;
  padding-inline-end: var(--app-space-2);
}
.event-rail-item {
  min-width: max-content;
  padding: var(--app-space-1) var(--app-space-2);
  border-inline-end: var(--app-line-thin) var(--app-border-soft);
}
.event-marquee-moving {
  animation: event-marquee var(--event-duration) linear infinite;
}
.event-rail:is(:hover, :focus-visible) .event-marquee-moving {
  animation-play-state: paused;
}
@keyframes event-marquee {
  to {
    transform: translateX(-50%);
  }
}
@media (prefers-reduced-motion: reduce) {
  .event-marquee-moving {
    animation: none;
  }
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
  grid-template-columns: max-content minmax(0, 1fr) auto;
  gap: 0 var(--app-space-2);
  align-items: baseline;
  padding-block: var(--app-space-3);
  color: var(--app-text-primary);
  overflow-wrap: anywhere;
}
.event-row + .event-row {
  border-block-start: var(--app-line-thin) var(--app-border-soft);
}
.event-row time {
  grid-column: 2;
}
.event-ack {
  grid-column: 3;
  grid-row: 1 / span 2;
  align-self: center;
}
</style>
