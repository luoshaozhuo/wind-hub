<script setup lang="ts">
import EvaluationReplay from '../components/workbench/EvaluationReplay.vue'
import { computed, ref, watch } from 'vue'
import { useQuery } from '@tanstack/vue-query'
import { resource } from '../api/resource'
import { readAll } from '../api/pages'
import {
  type Summary,
  type Detail,
  type Verdict,
  type Bucket,
  verdict,
  verdicts,
  percentiles,
} from '../api/evaluations'
import { useTaskTab } from '../composables/useTaskTab'
import { useTableViewport } from '../composables/useTableViewport'
import PolicyEditor from '../native-config/PolicyEditor.vue'

import { formatTimestamp } from '../utils/format'
import WorkbenchHeader from '../components/workbench/WorkbenchHeader.vue'
import TablePager from '../components/workbench/TablePager.vue'

const { farm } = defineProps<{ farm: string }>()
const tab = useTaskTab('energy/EnergyResults')
const tabs = {
  overview: '评价总览',
  response: '响应评价',
  continuous: '持续运行评价',
  performance: '性能分析',
  review: '考核与归因',
  rules: '评价规则',
}
const targetScope = ref('')
const period = ref('day')
const anchor = ref(new Date())
const custom = ref<[Date, Date]>([new Date(Date.now() - 86400000), new Date()])
const filter = ref<Verdict | ''>('')
const selected = ref('')
const opened = ref(false)
const page = ref(1)
const { tableViewport, tableHeight, pageSize, capacity } = useTableViewport(page, 20)
const scope = computed(() => {
  const d = anchor.value
  const y = d.getFullYear(),
    m = d.getMonth(),
    day = d.getDate()
  const [start, end] =
    period.value === 'custom'
      ? custom.value
      : period.value === 'year'
        ? [new Date(y, 0, 1), new Date(y + 1, 0, 1)]
        : period.value === 'month'
          ? [new Date(y, m, 1), new Date(y, m + 1, 1)]
          : [new Date(y, m, day), new Date(y, m, day + 1)]
  return new URLSearchParams({
    farm_id: farm,
    ...(targetScope.value ? { target_scope: targetScope.value } : {}),
    from: start.toISOString(),
    to: end.toISOString(),
  }).toString()
})
const common = { retry: false, gcTime: 0 }
const summary = useQuery({
  ...common,
  queryKey: computed(() => ['evaluations', scope.value] as const),
  enabled: computed(() => !!farm && tab.value !== 'overview' && tab.value !== 'rules'),
  queryFn: ({ queryKey: [, q], signal }) => readAll<Summary>(`evaluations?${q}`, signal),
})
const stats = useQuery({
  ...common,
  queryKey: computed(() => ['statistics', scope.value] as const),
  enabled: computed(() => !!farm && tab.value === 'overview'),
  refetchInterval: 1000,
  queryFn: ({ queryKey: [, q], signal }) =>
    resource<{ buckets: Bucket[] }>(`statistics?${q}`, undefined, signal),
})
type Rule = {
  id: string
  basis_id: string
  clause_id: string
  algorithm_id: string
  options: {
    enabled: boolean
    threshold: string | number
    unit: string
    category: string
    version: string
  }
}
const rules = useQuery({
  ...common,
  queryKey: ['evaluation-rules', farm],
  enabled: computed(() => !!farm && tab.value === 'rules'),
  queryFn: ({ signal }) =>
    readAll<Rule>(
      `project/resources/serv_evaluation_rule?${new URLSearchParams({ farm_id: farm })}`,
      signal,
    ),
})
const detail = useQuery({
  ...common,
  queryKey: computed(() => ['evaluation', farm, selected.value] as const),
  enabled: computed(() => !!selected.value && opened.value),
  refetchOnWindowFocus: false,
  queryFn: ({ queryKey: [, farm_id, id], signal }) =>
    resource<Detail>(
      `evaluations/${encodeURIComponent(id)}?${new URLSearchParams({ farm_id })}`,
      undefined,
      signal,
    ),
})
const record = detail.data
const rows = computed(() =>
  (summary.data.value ?? []).filter(
    (row) =>
      (!filter.value || row.effective_verdict === filter.value) &&
      (!['response', 'continuous'].includes(tab.value) ||
        row.event_type === tab.value ||
        (tab.value === 'response' && row.event_type === 'tracking')),
  ),
)
const active = computed(() =>
  tab.value === 'overview' ? stats : tab.value === 'rules' ? rules : summary,
)
const table = computed(() =>
  tab.value === 'overview'
    ? (stats.data.value?.buckets ?? [])
    : tab.value === 'rules'
      ? (rules.data.value ?? [])
      : tab.value === 'performance'
        ? percentiles(rows.value)
        : rows.value,
)
const visible = computed(() =>
  table.value.slice((page.value - 1) * pageSize.value, page.value * pageSize.value),
)
watch([filter, tab, scope], () => {
  page.value = 1
  opened.value = false
})
const stamp = (value: string) => formatTimestamp(new Date(value))
function show(row: Summary) {
  selected.value = row.key.result_id
  opened.value = true
}
</script>
<template>
  <section class="workbench-stack admin-compact-stack">
    <WorkbenchHeader
      compact
      title="运行评价"
      description="工程合格率仅统计合格与不合格事件，账期按本地日历选择。"
    />
    <el-tabs v-model="tab"
      ><el-tab-pane v-for="(name, id) in tabs" :key="id" :label="name" :name="id"
    /></el-tabs>
    <div class="conditions">
      <PolicyEditor :farm="farm" initial="rule" trigger-label="评价规则配置" />
      <PolicyEditor :farm="farm" initial="evaluation" trigger-label="评价任务管理" />
      <EvaluationReplay :key="farm" :farm="farm" />
      <template v-if="tab !== 'rules'">
        <el-select
          v-model="targetScope"
          clearable
          placeholder="对象层级（自动）"
          aria-label="评价对象层级"
          style="width: 170px"
        >
          <el-option label="风场" value="FARM" />
          <el-option label="设备组" value="GROUP" />
          <el-option label="设备" value="DEVICE" />
        </el-select>
        <el-select v-model="period" aria-label="账期" style="width: 125px"
          ><el-option
            v-for="(name, id) in {
              day: '自然日',
              month: '自然月',
              year: '自然年',
              custom: '自定义',
            }"
            :key="id"
            :label="name"
            :value="id"
        /></el-select>
        <el-date-picker
          v-if="period === 'custom'"
          v-model="custom"
          type="datetimerange"
          :clearable="false"
          start-placeholder="起始时间"
          end-placeholder="结束时间（不含）"
        />
        <el-date-picker
          v-else
          :key="period"
          v-model="anchor"
          :type="period === 'month' ? 'month' : period === 'year' ? 'year' : 'date'"
          :clearable="false"
          aria-label="账期日期"
        />
        <el-select
          v-if="tab !== 'overview'"
          v-model="filter"
          clearable
          placeholder="全部判定"
          style="width: 145px"
          ><el-option v-for="(label, id) in verdicts" :key="id" :label="label" :value="id"
        /></el-select>
      </template>
      <el-button :loading="active.isFetching.value" @click="active.refetch()">刷新</el-button>
    </div>
    <el-result v-if="active.error.value" icon="warning" :title="active.error.value.message" />
    <div v-else ref="tableViewport" class="app-fit-table">
      <el-table
        :key="tab"
        v-loading="active.isLoading.value"
        :data="visible"
        :height="tableHeight"
        empty-text="当前范围无记录"
        show-overflow-tooltip
      >
        <template v-if="tab === 'overview'">
          <el-table-column prop="group_key" label="规则、版本与对象" min-width="270" />
          <el-table-column prop="numerator" label="合格" width="90" />
          <el-table-column prop="denominator" label="有效分母" width="110" />
          <el-table-column label="合格率" width="112"
            ><template #default="{ row }">{{
              row.denominator > 0 ? ((100 * row.numerator) / row.denominator).toFixed(2) + '%' : '—'
            }}</template></el-table-column
          >
          <el-table-column prop="incomplete" label="数据不足" /><el-table-column
            prop="exempt"
            label="免考核"
          />
        </template>
        <template v-else-if="tab === 'performance'">
          <el-table-column prop="name" label="范围、版本与指标" min-width="300" />
          <el-table-column prop="count" label="有效样本" />
          <el-table-column
            v-for="n in [50, 90, 95, 99]"
            :key="n"
            :prop="'p' + n"
            :label="'P' + n"
          />
        </template>
        <template v-else-if="tab === 'rules'">
          <el-table-column prop="basis_id" label="依据" min-width="135" />
          <el-table-column prop="options.version" label="版本" />
          <el-table-column prop="clause_id" label="条款" min-width="150" />
          <el-table-column prop="algorithm_id" label="算法" min-width="155" />
          <el-table-column label="阈值或算法参数" min-width="190" show-overflow-tooltip
            ><template #default="{ row }"
              >{{ row.options.threshold }} {{ row.options.unit }}</template
            ></el-table-column
          >
          <el-table-column label="状态"
            ><template #default="{ row }">{{
              row.options.enabled ? '启用' : '停用'
            }}</template></el-table-column
          >
        </template>
        <template v-else>
          <el-table-column label="开始时间" width="185"
            ><template #default="{ row }">{{ stamp(row.window.start) }}</template></el-table-column
          >
          <el-table-column label="结束时间" width="185"
            ><template #default="{ row }">{{
              row.ongoing ? '持续中' : stamp(row.window.end)
            }}</template></el-table-column
          >
          <el-table-column prop="target_id" label="对象" min-width="120" />
          <el-table-column prop="rule_id" label="评价规则" min-width="135" />
          <el-table-column prop="sample_count" label="有效样本" width="108" />
          <el-table-column prop="source" label="来源" width="98" />
          <el-table-column label="有效判定" min-width="115"
            ><template #default="{ row }">{{
              verdict(row.effective_verdict)
            }}</template></el-table-column
          >
          <el-table-column prop="reason" label="原因" min-width="160" />
          <el-table-column label="操作" fixed="right" width="90"
            ><template #default="{ row }"
              ><el-button link type="primary" @click="show(row)">查阅</el-button></template
            ></el-table-column
          >
        </template>
      </el-table>
      <TablePager
        automatic
        v-model:current-page="page"
        v-model:capacity="capacity"
        :total="table.length"
        :page-size="pageSize"
      />
    </div>
    <el-drawer
      v-model="opened"
      :close-on-click-modal="false"
      title="评价依据与证据"
      size="min(680px,94vw)"
    >
      <el-skeleton v-if="detail.isLoading.value" animated />
      <el-result
        v-else-if="detail.error.value"
        icon="warning"
        :title="detail.error.value.message"
      />
      <template v-else-if="record">
        <p>
          {{ record.summary.target_id }} · {{ stamp(record.summary.window.start) }} ·
          {{ record.clause_id }} · {{ record.summary.basis_version }}
        </p>
        <p>
          原判 {{ verdict(record.summary.original_verdict) }} · 有效判定
          {{ verdict(record.summary.effective_verdict) }} · 缺口 {{ record.gaps.length }} 段
        </p>
        <el-table :data="record.summary.metrics">
          <el-table-column prop="name" label="指标" />
          <el-table-column label="数值"
            ><template #default="{ row }"
              >{{ row.value ?? '—' }} {{ row.unit }}</template
            ></el-table-column
          >
          <el-table-column prop="quality" label="质量" />
          <el-table-column prop="threshold" label="阈值" />
        </el-table>
        <p>评价任务 {{ record.summary.task_id }} · {{ record.summary.source }}</p>
        <p>
          有效样本 {{ record.summary.sample_count }} / {{ record.summary.expected_count ?? '—' }}
        </p>
        <p style="overflow-wrap: anywhere">算法摘要 {{ record.summary.algorithm_hash }}</p>
        <p style="overflow-wrap: anywhere">配置摘要 {{ record.config_hash }}</p>
      </template>
    </el-drawer>
  </section>
</template>
<style scoped>
.conditions {
  display: flex;
  align-items: center;
  gap: var(--app-space-2);
  flex-wrap: wrap;
}
</style>
