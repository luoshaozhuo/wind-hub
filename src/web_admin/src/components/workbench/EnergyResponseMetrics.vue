<script setup lang="ts">
import { computed } from 'vue'
import { formatMeasurement } from '../../utils/format'
import type { EnergyTelemetry } from '../../domain/energyTelemetry'
import type { EnergyFeedback } from '../../domain/workbench'
import { energyResponse } from '../../domain/energyResponse'

const props = defineProps<{
  feedback?: EnergyFeedback
  reviewing?: boolean
  device?: string
  telemetry: EnergyTelemetry
  observedAt: number
}>()
const response = computed(() =>
  props.feedback
    ? energyResponse(props.telemetry, props.feedback, props.observedAt, props.device)
    : null,
)
const unit = computed(() => (props.feedback?.channel === 'Q' ? 'kvar' : 'kW'))
const status = computed(() => {
  const value = response.value
  switch (value?.state) {
    case 'sampling':
      return '观测中 · ' + value.elapsed + ' s'
    case 'steady':
      return props.feedback?.status === 'limited' ? '容量受限，出力已稳定' : '已稳定'
    case 'timed-out':
      return props.feedback?.status === 'limited' ? '容量受限，未稳定' : '观察期内未稳定'
    case 'no-step':
      return props.feedback?.status === 'limited' ? '容量受限，出力无阶跃' : '未发生阶跃'
    case 'blocked':
      return '未执行'
    case 'not-available':
      return '无完整响应'
    default:
      return props.reviewing ? '录波未关联阶跃统计' : '等待手动指令'
  }
})
const display = (value: number | null | undefined, suffix: string) =>
  formatMeasurement(value, 5) + (value == null ? '' : suffix)
const settling = computed(() => {
  const result = response.value
  if (!result || !('elapsed' in result)) return '—'
  if (result.state === 'sampling') return display(result.elapsed, ' s') + ' · 计时中'
  if (result.state === 'timed-out') return display(result.elapsed, ' s') + ' · 未稳定'
  return display(result.settling, ' s')
})
const error = computed(() =>
  response.value && 'steadyError' in response.value ? response.value.steadyError : null,
)
const measured = computed(() =>
  response.value && 'rise' in response.value ? response.value : null,
)
</script>
<template>
  <div class="energy-response" aria-label="手动调控时域特征">
    <p class="app-caption">
      <span v-if="feedback"
        >{{ feedback.channel === 'P' ? '有功' : '无功' }}阶跃 · 目标
        {{ formatMeasurement(feedback.target) }} {{ unit }} · </span
      ><span v-else>手动阶跃 · </span>{{ status }}
    </p>
    <dl>
      <div>
        <dt title="按阶跃方向计算 10% 到 90%，同样适用于下降；容量受限时参考可达出力">
          10–90% 响应时间
        </dt>
        <dd>
          {{
            measured?.state === 'sampling' &&
            measured.rise === null &&
            measured.riseElapsed !== null
              ? display(measured.riseElapsed, ' s') + ' · 计时中'
              : display(measured?.rise, ' s')
          }}
        </dd>
      </div>
      <div>
        <dt>超调量</dt>
        <dd>{{ display(measured?.overshoot, '%') }}</dd>
      </div>
      <div>
        <dt title="计时直到出力进入阶跃幅值 ±2% 的稳定带并连续保持 3 秒；容量受限时以可达出力为准">
          稳定时间
        </dt>
        <dd>{{ settling }}</dd>
      </div>
      <div>
        <dt title="请求目标减实测；观测中实时更新，结束后保留最后的误差">稳态误差</dt>
        <dd>{{ display(error, ' ' + unit) }}</dd>
      </div>
    </dl>
  </div>
</template>
<style scoped>
.energy-response {
  min-width: 0;
  border-block-start: var(--app-line-thin) var(--app-border-soft);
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
  font-weight: var(--app-font-weight-semibold);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
</style>
