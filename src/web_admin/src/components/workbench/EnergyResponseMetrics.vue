<script setup lang="ts">
import { computed } from 'vue'
import type { EnergyTelemetry } from '../../domain/energyTelemetry'
import type { EnergyFeedback } from '../../domain/workbench'
import { energyResponse } from '../../domain/energyResponse'

const props = defineProps<{
  feedback?: EnergyFeedback
  telemetry: EnergyTelemetry
  observedAt: number
}>()
const response = computed(() =>
  props.feedback ? energyResponse(props.telemetry, props.feedback, props.observedAt) : null,
)
const unit = computed(() => (props.feedback?.channel === 'Q' ? 'kvar' : 'kW'))
const status = computed(() => {
  const value = response.value
  switch (value?.state) {
    case 'sampling':
      return '观测中 · ' + value.elapsed + ' s'
    case 'steady':
      return '已稳定'
    case 'timed-out':
      return props.feedback?.status === 'limited' ? '容量受限，未稳定' : '观察期内未稳定'
    case 'blocked':
      return '未执行'
    case 'not-available':
      return '无完整响应'
    default:
      return '等待手动指令'
  }
})
const fmt = new Intl.NumberFormat('zh-CN', { maximumFractionDigits: 1 })
const display = (value: number | null | undefined, suffix: string) =>
  value == null ? '—' : fmt.format(value) + suffix
const measured = computed(() =>
  response.value && 'rise' in response.value ? response.value : null,
)
</script>
<template>
  <div class="energy-response" aria-label="手动调控时域特征">
    <p class="app-caption">
      <span v-if="feedback"
        >{{ feedback.channel === 'P' ? '有功' : '无功' }}阶跃 · 目标 {{ feedback.target }}
        {{ unit }} · </span
      ><span v-else>手动阶跃 · </span>{{ status }}
    </p>
    <dl>
      <div>
        <dt title="指令阶跃 10% 至 90% 的过渡时间">上升时间</dt>
        <dd>{{ display(measured?.rise, ' s') }}</dd>
      </div>
      <div>
        <dt>超调量</dt>
        <dd>{{ display(measured?.overshoot, '%') }}</dd>
      </div>
      <div>
        <dt title="首次进入目标误差带 ±2%，并连续保持至少 3 秒">稳定时间</dt>
        <dd>{{ display(measured?.settling, ' s') }}</dd>
      </div>
      <div>
        <dt title="观测过程中显示当前误差；结束后保留最后的误差">稳态误差</dt>
        <dd>{{ display(measured?.steadyError, ' ' + unit) }}</dd>
      </div>
    </dl>
  </div>
</template>
<style scoped>
.energy-response {
  min-width: 0;
  border-block-start: 1px solid var(--app-border-soft);
  padding-block-start: var(--app-space-2);
}
.energy-response p {
  margin: 0 0 var(--app-space-2);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  font-variant-numeric: tabular-nums;
}
.energy-response dl {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: var(--app-space-2);
  margin: 0;
}
.energy-response dt {
  color: var(--app-text-secondary);
  font-size: var(--app-font-caption);
}
.energy-response dd {
  margin: 0;
  color: var(--app-text-primary);
  font-size: var(--app-font-panel-title);
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
</style>
