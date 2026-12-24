<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useQuery } from '@tanstack/vue-query'
import type { EChartsOption } from 'echarts'
import {
  followCommand,
  labels,
  metrics,
  nodes,
  producers,
  readTiming,
  type Entry,
  type Scope,
} from '../../api/controlTiming'
import WorkbenchChart from './WorkbenchChart.vue'
import { baseChartOption } from '../../utils/chartTheme'
const props = defineProps<{ scope: Scope; initial?: string }>()
const selected = ref(props.initial ?? '')
const input = ref(selected.value)
const tab = ref(selected.value ? '全流程追溯' : '运行总览')
const page = ref(1)
const search = ref('')
const tabs = ['运行总览', '全流程追溯', '周期与调度', '时延分析', '异常诊断']
const query = useQuery({
  queryKey: computed(() => ['timing-evidence', props.scope, selected.value] as const),
  queryFn: async ({ queryKey: [, scope, id], signal }) => {
    if (id) return followCommand(scope, id, signal)
    const items = await readTiming(scope, {}, signal)
    if (scope.farm !== scope.device) {
      const farm = await readTiming(
        { ...scope, device: scope.farm },
        { stage: 'em_timing' },
        signal,
      )
      items.rows.push(...farm.rows)
      items.gaps.push(...farm.gaps)
    }
    return { ...items, missing: [] as string[] }
  },
  gcTime: 0,
  retry: false,
  refetchOnWindowFocus: false,
})
const { data, error, isFetching } = query
const all = computed(() => data.value?.rows ?? [])
const commands = computed(() =>
  Array.from(new Set(all.value.map((r) => r.command_id).filter(Boolean))),
)
function inspect(id: string) {
  selected.value = id.trim()
  input.value = selected.value
  search.value = ''
  tab.value = selected.value ? '全流程追溯' : '运行总览'
}
function unusual(r: Entry) {
  return (
    Number(r.info.skipped) > 0 ||
    Number(r.info.missed_before) > 0 ||
    (Array.isArray(r.info.slot) && Number(r.info.slot[2]) > 0) ||
    ['UNKNOWN', 'FAILED', 'REJECTED', 'EXPIRED'].includes(String(r.info.state)) ||
    Boolean(r.info.decision && r.info.decision !== 'SUBMITTED')
  )
}
const filtered = computed(() =>
  all.value.filter((r) => {
    if (
      tab.value === '周期与调度' &&
      !['allocation', 'target', 'decision', 'submit'].includes(r.signal_id)
    )
      return false
    if (tab.value === '异常诊断' && !unusual(r)) return false
    return (
      !search.value ||
      [r.signal_id, r.command_id, r.request_id, r.cycle_id, r.value].some((v) =>
        v.includes(search.value),
      )
    )
  }),
)
watch([filtered, tab], () => (page.value = 1))
const rows = computed(() => filtered.value.slice((page.value - 1) * 50, page.value * 50))
const points = computed(() => nodes(filtered.value))
const stats = computed(() => metrics(filtered.value))
const option = computed<EChartsOption>(() => {
  const list = points.value,
    base = baseChartOption(),
    lanes = Object.values(producers)
  const zero = BigInt(props.scope.start) * 1000000n
  return {
    ...base,
    grid: { left: 112, right: 24, top: 14, bottom: 70 },
    tooltip: {
      ...base.tooltip,
      trigger: 'item',
      renderMode: 'richText',
      formatter(p) {
        const n = list[(Array.isArray(p) ? p[0] : p).dataIndex]
        return n
          ? [n.key, labels[n.key], n.at + ' ns', n.r.device_id, n.r.sync_quality].join('\n')
          : ''
      },
    },
    xAxis: {
      type: 'value',
      name: 'ms',
      axisLabel: {
        formatter: (x: number) => new Date(props.scope.start + x).toISOString().slice(11, 23),
      },
    },
    yAxis: { type: 'category', inverse: true, data: lanes },
    dataZoom: [
      { type: 'inside', xAxisIndex: 0 },
      { type: 'slider', height: 18, bottom: 10 },
    ],
    series: [
      {
        type: 'scatter',
        symbolSize: 7,
        data: list.map((n) => [
          Number(BigInt(n.at) - zero) / 1e6,
          lanes.indexOf(producers[n.r.stage]),
        ]),
      },
    ],
  }
})
function exportRows() {
  const data = filtered.value.map((r) => JSON.stringify(r)).join('\n')
  const a = document.createElement('a')
  a.href = URL.createObjectURL(new Blob([data], { type: 'application/x-ndjson' }))
  a.download = 'control-timing.jsonl'
  a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 1000)
}
</script>
<template>
  <div class="journey">
    <div class="toolbar">
      <el-select
        v-model="input"
        allow-create
        filterable
        clearable
        default-first-option
        placeholder="选择或输入命令 ID"
        aria-label="控制命令身份"
        style="width: min(380px, 100%)"
      >
        <el-option v-for="id in commands" :key="id" :value="id" :label="id" />
      </el-select>
      <el-button
        :loading="isFetching"
        @click="input.trim() === selected ? query.refetch() : inspect(input)"
        >查询链路</el-button
      >
      <el-button v-if="selected" @click="inspect('')">返回时窗</el-button>
      <el-input
        v-model.trim="search"
        clearable
        style="width: 240px"
        placeholder="筛选样本、周期、请求或状态"
        aria-label="筛选追溯记录"
      />
      <el-button :disabled="!filtered.length" @click="exportRows">导出筛选结果</el-button>
    </div>
    <el-tabs v-model="tab"
      ><el-tab-pane v-for="label in tabs" :key="label" :name="label" :label="label"
    /></el-tabs>
    <el-alert v-if="error" type="error" :title="error.message" :closable="false" />
    <el-skeleton v-else-if="!data" animated />
    <template v-else>
      <p class="app-caption">
        {{ new Date(scope.start).toISOString() }} 至 {{ new Date(scope.end).toISOString() }} ·
        {{ commands.length }} 条命令 · {{ filtered.length }} 条记录 ·
        {{ all.filter(unusual).length }} 条异常或未提交
      </p>
      <p v-if="data.gaps.length || data.missing.length" class="app-caption">
        待核对或不适用 · {{ [...data.gaps, ...data.missing].join('、') }}
      </p>
      <p v-if="all.some((r) => r.sync_quality === 'UNKNOWN')" class="app-caption">
        时钟同步未证实。跨进程仅展示原始时标，耗时统计采用实例内单调时钟。
      </p>
      <el-empty v-if="!filtered.length" description="当前范围没有可用的阶段记录" />
      <el-table v-else-if="tab === '时延分析'" :data="stats" size="small" max-height="440">
        <el-table-column prop="name" label="操作" min-width="175" />
        <el-table-column
          v-for="(v, k) in {
            count: '样本数',
            avg: '均值 ms',
            median: '中位数 ms',
            p95: 'P95 ms',
            p99: 'P99 ms',
            max: '最大 ms',
          }"
          :key="k"
          :label="v"
          :prop="String(k)"
          min-width="100"
        />
      </el-table>
      <template v-else>
        <WorkbenchChart
          v-if="points.length && tab !== '异常诊断'"
          :option="option"
          label="控制链路分阶段时标"
          style="height: 300px"
        />
        <el-table
          :data="rows"
          max-height="480"
          size="small"
          show-overflow-tooltip
          row-key="evidence_id"
        >
          <el-table-column type="expand"
            ><template #default="{ row }">
              <pre>{{ JSON.stringify({ ...row, value: undefined }, null, 2) }}</pre>
            </template></el-table-column
          >
          <el-table-column label="模块" width="110"
            ><template #default="{ row }">{{
              producers[(row as Entry).stage]
            }}</template></el-table-column
          >
          <el-table-column prop="signal_id" label="阶段" min-width="120" />
          <el-table-column prop="source_ns" label="UTC 时标 ns" width="186" />
          <el-table-column label="状态 / 触发" min-width="145"
            ><template #default="{ row }">{{
              row.info.failure_stage ||
              row.info.decision ||
              (row.signal_id === 'inputs' &&
              !row.info.T01 &&
              Array.isArray(row.info.samples) &&
              row.info.samples.length > 1
                ? '逐样本源时刻'
                : '') ||
              row.info.state ||
              row.info.slot?.[3] ||
              '—'
            }}</template></el-table-column
          >
          <el-table-column prop="cycle_id" label="周期 / 批次" min-width="150" />
          <el-table-column prop="request_id" label="请求" min-width="145" />
          <el-table-column label="命令" min-width="185"
            ><template #default="{ row }"
              ><el-button
                v-if="row.command_id"
                link
                type="primary"
                @click="inspect(row.command_id)"
                >{{ row.command_id }}</el-button
              ><span v-else>—</span></template
            ></el-table-column
          >
        </el-table>
        <el-pagination
          v-model:current-page="page"
          :total="filtered.length"
          :page-size="50"
          layout="total,prev,pager,next"
        />
      </template>
    </template>
  </div>
</template>
<style scoped>
.journey {
  min-width: 0;
  overflow: hidden;
}
.toolbar {
  display: flex;
  align-items: center;
  gap: var(--app-space-2);
  flex-wrap: wrap;
}
pre {
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  max-height: 320px;
  overflow: auto;
}
</style>
