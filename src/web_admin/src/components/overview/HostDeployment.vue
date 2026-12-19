<script setup lang="ts">
import { ArrowRight, Monitor } from '@element-plus/icons-vue'
import { type Overview, type Selection } from '../../domain/overview'
import { roleForUnit, type DeploymentRole } from '../../domain/deploymentPlan'
import OverviewCommunicationTag from './OverviewCommunicationTag.vue'
import OverviewNodeCard from './OverviewNodeCard.vue'
import { formatTimestamp } from '../../utils/format'

defineProps<{ data: Overview; selection: Selection | null; planRoles?: DeploymentRole[] }>()
const emit = defineEmits<{ select: [selection: Selection] }>()
function formatHostDateTime(value: string) {
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? '—' : formatTimestamp(date)
}

const metrics = [
  ['cpu', 'CPU'],
  ['memory', '内存'],
  ['disk', '磁盘'],
] as const
</script>

<template>
  <div class="overview-hosts">
    <el-card v-for="host in data.hosts" :key="host.id" shadow="never">
      <template #header>
        <div class="overview-host-header">
          <el-button
            text
            :type="selection?.id === host.id ? 'primary' : 'default'"
            :aria-label="`查看主机 ${host.id}`"
            :aria-pressed="selection?.id === host.id"
            @click="emit('select', { kind: 'host', id: host.id })"
          >
            <span class="overview-host-name"
              ><el-icon><Monitor /></el-icon><span class="app-section-title">{{ host.id }}</span
              ><el-icon><ArrowRight /></el-icon
            ></span>
          </el-button>
          <div class="overview-host-meta app-actions">
            <span class="app-caption">{{ host.address }}</span>
            <OverviewCommunicationTag :state="host.managementReachability" qualified />
            <span v-if="host.managementReachability === 'unreachable'" class="app-caption">
              重试时间
              <time v-if="host.lastRetryAt" :datetime="host.lastRetryAt">{{
                formatHostDateTime(host.lastRetryAt)
              }}</time>
              <template v-else>—</template>
            </span>
            <span class="app-caption">
              {{ host.managementReachability === 'reachable' ? '更新时间' : '最后一次更新时间' }}
              <time v-if="host.sampledAt" :datetime="host.sampledAt">{{
                formatHostDateTime(host.sampledAt)
              }}</time>
              <template v-else>—</template>
            </span>
          </div>
          <slot name="host-actions" :host="host" />
        </div>
      </template>
      <div
        v-if="host.usage"
        class="overview-gauges"
        :class="{ 'overview-gauges-stale': host.managementReachability !== 'reachable' }"
      >
        <div v-for="[key, label] in metrics" :key="key">
          <el-progress
            type="dashboard"
            :width="88"
            :color="
              host.managementReachability === 'reachable' ? undefined : 'var(--app-status-disabled)'
            "
            :percentage="host.usage[key]"
            :aria-label="label"
          >
            <span class="app-metric">{{ host.usage[key] }}%</span>
          </el-progress>
          <span class="app-body">{{ label }}</span>
        </div>
      </div>
      <div class="overview-units">
        <OverviewNodeCard
          v-for="unit in data.units.filter((item) => item.hostId === host.id)"
          :key="unit.id"
          :entry="unit"
          :host-reachability="host.managementReachability"
          :selected="selection?.id === unit.id"
          :outside-plan="
            !!(
              planRoles &&
              unit.manageable &&
              !planRoles.some((role) => role === roleForUnit(unit.id))
            )
          "
          @select="emit('select', { kind: 'unit', id: unit.id })"
        />
      </div>
    </el-card>
  </div>
</template>

<style scoped>
.overview-host-meta time {
  white-space: nowrap;
}
</style>
