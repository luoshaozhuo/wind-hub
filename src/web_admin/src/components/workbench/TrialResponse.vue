<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useQuery } from '@tanstack/vue-query'
import type { EChartsOption, LineSeriesOption } from 'echarts'
import { trialList, trialBudget, type Trial, type Round, type TrialPlan } from '../../api/trials'
import { trace } from '../../api/controlHistory'
import { analyzeRound, expandScan, draftGain } from '../../domain/trialResponse'
import { useSession } from '../../stores/session'
import {
  workbenchTimeSeries,
  workbenchTrendLegend,
  workbenchTrendPalette,
} from '../../utils/chartTheme'
import { darkTheme } from '../../composables/theme'
import WorkbenchChart from './WorkbenchChart.vue'
import WorkbenchPanel from './WorkbenchPanel.vue'
const props = defineProps<{ farm: string; mode: 'single' | 'group' | 'tuning' }>()
const session = useSession()
const selected = ref('')
const aligned = ref(true)
const common = { retry: false, gcTime: 0 }
const trials = useQuery({
  ...common,
  queryKey: ['trials', props.farm],
  queryFn: ({ signal }) => trialList<Trial>('trials', props.farm, signal),
  refetchInterval: 1000,
})
const plans = useQuery({
  ...common,
  queryKey: ['trial-plans', props.farm],
  queryFn: ({ signal }) =>
    trialList<TrialPlan>('project/resources/serv_energy_trial', props.farm, signal),
})
const matching = computed(
  () =>
    trials.data.value?.filter((t) => {
      const plan = plans.data.value?.find(
        (p) => p.plan_id === t.plan_id && p.config_hash === t.config_hash,
      )
      return (
        !plan ||
        props.mode === 'tuning' ||
        (props.mode === 'single') === (plan.device_ids.length === 1)
      )
    }) ?? [],
)
const current = computed(() => selected.value || matching.value[0]?.trial_id)
const rounds = useQuery({
  ...common,
  queryKey: computed(() => ['trial-rounds', props.farm, current.value] as const),
  enabled: computed(() => !!current.value),
  queryFn: ({ queryKey: [, farm, id], signal }) =>
    !id
      ? Promise.resolve([] as Round[])
      : trialList<Round>('trials/' + encodeURIComponent(id) + '/rounds', farm, signal),
  refetchInterval: 1000,
})
const finished = computed(
  () =>
    rounds.data.value?.filter(
      (r) =>
        r.ended_at &&
        (props.mode === 'tuning' || (props.mode === 'single') === (r.device_ids.length === 1)),
    ) ?? [],
)
const response = useQuery({
  ...common,
  queryKey: computed(() => ['trial-response', props.farm, current.value, finished.value] as const),
  enabled: computed(() => !!current.value && !!finished.value.length),
  queryFn: async ({ queryKey: [, farm, id, list], signal }) => {
    if (!id || list.some((r) => r.status.trial_id !== id)) return []
    const results = []
    for (const round of list) {
      const rows = []
      let complete = true
      for (const device of round.device_ids) {
        const page = await trace(
          farm,
          device,
          Date.parse(round.started_at),
          Date.parse(round.ended_at!),
          signal,
          id,
        )
        complete &&= page.complete && !page.gaps.length
        rows.push(...page.records)
      }
      results.push(analyzeRound(round, complete ? rows : []))
    }
    return results
  },
})
const result = computed(() => response.data.value ?? [])
const usable = computed(() => result.value.filter((r) => r.ok))
const error = computed(
  () => trials.error.value ?? rounds.error.value ?? response.error.value ?? plans.error.value,
)
const option = computed<EChartsOption>(() => {
  void darkTheme.value
  const base = workbenchTimeSeries('kW')
  const colors = workbenchTrendPalette(usable.value.length || 1)
  const series: LineSeriesOption[] = []
  usable.value.forEach((r, i) => {
    const color = colors[i]
    const name = '轮次 ' + r.round.status.round_index
    const x = (t: number) => (aligned.value ? (t - r.origin) / 1000 : t)
    const from = x(r.points[0].at),
      to = x(r.points[r.points.length - 1].at)
    series.push({
      name,
      type: 'line',
      connectNulls: false,
      showSymbol: true,
      symbolSize: 4,
      data: r.points.map((p) => [x(p.at), p.value]),
      itemStyle: { color },
      markArea: {
        silent: true,
        itemStyle: { color, opacity: 0.08 },
        data: [
          [
            { xAxis: from, yAxis: r.target - r.band },
            { xAxis: to, yAxis: r.target + r.band },
          ],
        ],
      },
      markPoint: {
        symbolSize: 24,
        label: { show: false },
        data: [{ name: '峰值', coord: [x(r.peak.at), r.peak.value] }],
      },
    })
    series.push({
      name: name + ' 目标',
      type: 'line',
      symbol: 'none',
      lineStyle: { type: 'dashed', color },
      data: [
        [from, r.target],
        [to, r.target],
      ],
    })
  })
  return {
    ...base,
    legend: workbenchTrendLegend(base.textStyle),
    xAxis: {
      ...base.xAxis,
      type: aligned.value ? 'value' : 'time',
      name: aligned.value ? 's' : '',
    },
    series,
  }
})
const first = ref(0.5),
  last = ref(1.5),
  step = ref(0.5)
const scan = computed(() => expandScan(first.value, last.value, step.value))
const scanPlan = computed(() =>
  plans.data.value?.find(
    (p) =>
      p.cases.length === scan.value.length &&
      p.cases.every((c, i) =>
        c.settings.some((s) => s.parameter_id === 'kp' && s.value === scan.value[i]),
      ),
  ),
)
const comparison = computed(() =>
  scan.value.map((kp) => {
    const runs = usable.value.filter(
      (r) =>
        r.kp === kp &&
        r.settling != null &&
        r.round.status.plan_id === scanPlan.value?.plan_id &&
        r.round.status.config_hash === scanPlan.value.config_hash,
    )
    const times = runs.map((r) => r.settling!)
    const mean = times.reduce((a, b) => a + b, 0) / times.length
    return {
      kp,
      count: runs.length,
      mean: runs.length ? mean : null,
      spread: runs.length
        ? Math.sqrt(times.reduce((s, t) => s + (t - mean) ** 2, 0) / times.length)
        : null,
      overshoot: runs.length ? Math.max(...runs.map((r) => r.overshoot)) : null,
    }
  }),
)
const fmt = (v: number | null | undefined) => (v == null ? '—' : Number(v.toFixed(3)))
function copy(kp: number) {
  const hash = finished.value[0]?.status.config_hash
  if (!hash || !session.current) return
  draftGain.value = { farm: props.farm, hash, value: kp, owner: session.current.id }
  location.hash = '#/energy/EnergyParameters'
}
watch(current, () => {
  aligned.value = true
})
</script>
<template>
  <WorkbenchPanel
    compact
    :title="mode === 'single' ? '单机响应' : mode === 'group' ? '群控响应' : '参数整定'"
  >
    <div class="response-options">
      <el-select
        v-model="selected"
        :placeholder="current || '请选择已启动的试验'"
        aria-label="选择试验"
        style="width: min(100%, 400px)"
      >
        <el-option
          v-for="trial in matching"
          :key="trial.trial_id"
          :value="trial.trial_id"
          :label="trial.plan_id + ' · ' + trial.trial_id"
        />
      </el-select>
      <el-switch v-model="aligned" active-text="指令起点对齐" inactive-text="绝对时间" />
    </div>
    <template v-if="mode === 'tuning'">
      <p>AGC 比例增益 Kp · 等步长扫描</p>
      <div class="response-options">
        <label>起点 <el-input-number v-model="first" :min="0" :max="10000" :step="0.1" /></label>
        <label>终点 <el-input-number v-model="last" :min="0" :max="10000" :step="0.1" /></label>
        <label>步长 <el-input-number v-model="step" :step="0.1" /></label>
      </div>
      <p class="app-caption">
        {{
          !scan.length
            ? '步长须非零并准确到达终点，最多预览 100 组'
            : scanPlan
              ? scanPlan.plan_id +
                ' · 每组 ' +
                scanPlan.repeats +
                ' 次 · ' +
                trialBudget(scanPlan) / 1000 +
                ' / ' +
                scanPlan.total_budget_ms / 1000 +
                ' 秒。请在试验管理中核对后启动。'
              : '未匹配生效方案，仅预览候选值。'
        }}
      </p>
      <el-table :data="comparison" max-height="245">
        <el-table-column prop="kp" label="Kp" /><el-table-column prop="count" label="有效重复" />
        <el-table-column label="平均稳定时间（s）"
          ><template #default="{ row }">{{ fmt(row.mean) }}</template></el-table-column
        >
        <el-table-column label="标准差（s）"
          ><template #default="{ row }">{{ fmt(row.spread) }}</template></el-table-column
        >
        <el-table-column label="最大超调（%）"
          ><template #default="{ row }">{{ fmt(row.overshoot) }}</template></el-table-column
        >
        <el-table-column label="操作"
          ><template #default="{ row }"
            ><el-button link type="primary" :disabled="!row.count" @click="copy(row.kp)"
              >复制到草稿</el-button
            ></template
          ></el-table-column
        >
      </el-table>
    </template>
    <el-result v-if="error" icon="warning" :title="error.message" />
    <el-skeleton
      v-else-if="trials.isLoading.value || rounds.isLoading.value || response.isLoading.value"
      animated
    />
    <el-empty
      v-else-if="!finished.length"
      description="没有已结束的匹配轮次，请在试验管理中选择相应方案。"
    />
    <template v-else>
      <p class="app-caption">
        实线为采样反馈，虚线为目标，阴影为阶跃幅度的 ±2%。稳定时间要求连续 3
        秒并保持带内。缺证轮次不绘制。
      </p>
      <WorkbenchChart
        v-if="usable.length"
        :option="option"
        label="试验目标与响应"
        style="height: 300px"
      />
      <el-table :data="result" max-height="400">
        <el-table-column type="expand"
          ><template #default="{ row }">
            <p>原始起点 {{ row.round.started_at }} · {{ row.round.device_ids.join('、') }}</p>
            <el-table v-if="row.ok" :data="row.contributions">
              <el-table-column prop="device" label="设备" /><el-table-column
                prop="weight"
                label="权重"
              /><el-table-column label="分配（kW）"
                ><template #default="s">{{ fmt(s.row.allocated) }}</template></el-table-column
              >
              <el-table-column label="末次反馈（kW）"
                ><template #default="s">{{ fmt(s.row.measured) }}</template></el-table-column
              >
              <el-table-column label="饱和"
                ><template #default="s">{{
                  s.row.saturated ? '是' : '否'
                }}</template></el-table-column
              >
            </el-table></template
          ></el-table-column
        >
        <el-table-column label="工况 / 重复" width="110"
          ><template #default="{ row }"
            >{{ row.round.case_no }} / {{ row.round.repeat_no }}</template
          ></el-table-column
        >
        <el-table-column label="目标 / 分配 / 未分配（kW）" min-width="225"
          ><template #default="{ row }">{{
            row.ok ? [row.target, row.allocated, row.residual].map(fmt).join(' / ') : row.reason
          }}</template></el-table-column
        >
        <el-table-column
          v-for="(label, key) in {
            delay: '延迟（s）',
            rise: '上升（s）',
            settling: '稳定（s）',
            overshoot: '超调（%）',
          }"
          :key="key"
          :label="label"
          width="116"
          ><template #default="{ row }">{{ fmt(row[key]) }}</template></el-table-column
        >
      </el-table>
    </template>
  </WorkbenchPanel>
</template>
<style scoped>
.response-options {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--app-space-2);
}
</style>
