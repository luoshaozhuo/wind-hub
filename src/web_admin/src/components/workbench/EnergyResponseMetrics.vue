<script setup lang="ts">
import { computed } from 'vue'
import type { EnergyTelemetry } from '../../domain/energyTelemetry'
import type { EnergyFeedback } from '../../domain/workbench'
import { energyResponse } from '../../domain/energyResponse'

const props = defineProps<{
  feedback: EnergyFeedback
  telemetry: EnergyTelemetry
  observedAt: number
}>()
const response = computed(() => energyResponse(props.telemetry, props.feedback, props.observedAt))
const unit = computed(() => (props.feedback.channel === 'P' ? 'kW' : 'kvar'))
const pending = computed(() => (response.value.state === 'sampling' ? '采样中' : '—'))
const fmt = (value: number) =>
  new Intl.NumberFormat('zh-CN', { maximumFractionDigits: 1 }).format(value)
const display = (value: number | null, suffix: string) =>
  value === null ? '未达到' : fmt(value) + ' ' + suffix
</script>
<template>
  <div class="energy-response" aria-label="手动调控时域特征">
    <p class="app-caption">
      {{ feedback.channel === 'P' ? '有功' : '无功' }}阶跃响应 · 目标 {{ feedback.target }}
      {{ unit }}
      <span v-if="response.state === 'sampling'"> · 采样中</span>
      <span v-else-if="response.state === 'blocked'"> · 未执行</span>
      <span v-else-if="response.state === 'not-available'"> · 无完整响应</span>
    </p>
    <dl>
      <div>
        <dt title="指令阶跃 10% 至 90% 的过渡时间">上升时间</dt>
        <dd>{{ response.state === 'steady' ? display(response.rise, 's') : pending }}</dd>
      </div>
      <div>
        <dt>超调量</dt>
        <dd>
          {{
            response.state === 'steady'
              ? response.overshoot === null
                ? '不适用'
                : fmt(response.overshoot) + '%'
              : pending
          }}
        </dd>
      </div>
      <div>
        <dt title="进入并保持在目标所需阶跃 ±2% 的时间">稳定时间</dt>
        <dd>{{ response.state === 'steady' ? display(response.settling, 's') : pending }}</dd>
      </div>
      <div>
        <dt title="目标值减去稳态实测值">稳态误差</dt>
        <dd>
          {{ response.state === 'steady' ? fmt(response.steadyError) + ' ' + unit : pending }}
        </dd>
      </div>
    </dl>
  </div>
</template>
<style scoped>
.energy-response {
  border-block-start: 1px solid var(--app-border-soft);
  padding-block-start: var(--app-space-2);
}
.energy-response p {
  margin: 0 0 var(--app-space-2);
}
.energy-response dl {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, var(--app-control-width-short)), 1fr));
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
}
</style>
