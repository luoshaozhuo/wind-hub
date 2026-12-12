<script setup lang="ts">
import { computed, ref } from 'vue'
import { useMutation } from '@tanstack/vue-query'
import type { EChartsOption } from 'echarts'
import { workbenchApi } from '../api/workbench'
import { analysisDevices, analysisPoints } from '../domain/workbench'
import type { DataLevel, SampleFilter } from '../domain/workbench'
import {
  rowsInTimeRange,
  sampleExtent,
  zoomTimeRange,
  type TimeRange,
  type ZoomSelection,
} from '../domain/sampleRange'
import { useAuditAttempt } from '../composables/useAuditAttempt'
import { downloadSampleCsv } from '../utils/sampleExport'
import { workbenchRangeColors, workbenchTimeSeries } from '../utils/chartTheme'
import { formatTimestamp } from '../utils/format'
import WorkbenchPanel from '../components/workbench/WorkbenchPanel.vue'
import WorkbenchChart from '../components/workbench/WorkbenchChart.vue'

const auditAttempt = useAuditAttempt()
const deviceId = ref<string>(analysisDevices[0])
const pointId = ref<string>(analysisPoints[0].id)
const level = ref<DataLevel>('business')
const levels = { raw: '原始', protocol: '协议', business: '业务' }
const now = new Date()
const start = ref<Date | null>(new Date(now.getTime() - 15 * 60_000))
const end = ref<Date | null>(now)
const range = ref<TimeRange>()
const isNarrowed = ref(false)
const chartView = ref<InstanceType<typeof WorkbenchChart>>()
const showRows = ref(false)
const rangeSliderId = 'history-viewport'
const { data, error, isPending, mutate } = useMutation({
  mutationFn: (filter: SampleFilter) => workbenchApi.samples(filter),
})
const extent = computed(() => sampleExtent(data.value?.rows ?? []))
const hasChart = computed(
  () =>
    data.value?.filter.level !== 'raw' &&
    data.value?.rows.some(({ value }) => typeof value === 'number' && Number.isFinite(value)),
)
const canZoom = computed(() => !!extent.value && extent.value.to > extent.value.from)
const selected = computed(() => data.value && rowsInTimeRange(data.value, range.value))
const selectionBounds = computed(() => range.value ?? extent.value)
const time = (value: number | string) => formatTimestamp(new Date(value))
const timeValid = computed(
  () =>
    !!start.value &&
    !!end.value &&
    end.value.getTime() > start.value.getTime() &&
    end.value.getTime() - start.value.getTime() <= 86_400_000,
)
function query() {
  if (!timeValid.value || !start.value || !end.value || isPending.value) return
  range.value = undefined
  isNarrowed.value = false
  showRows.value = false
  const record = auditAttempt(
    '查询历史测点',
    deviceId.value + ' / ' + pointId.value,
    '访问',
    '数据治理',
  )
  mutate(
    {
      deviceId: deviceId.value,
      pointId: pointId.value,
      level: level.value,
      startTime: start.value.toISOString(),
      endTime: end.value.toISOString(),
    },
    {
      onSuccess: () => {
        record('成功')
      },
      onError: () => {
        record('失败')
      },
    },
  )
}
function chooseRange(zoom: ZoomSelection) {
  if (!extent.value) return
  isNarrowed.value = zoom.start > 0 || zoom.end < 100
  range.value = isNarrowed.value ? zoomTimeRange(extent.value, zoom) : undefined
}
function resetRange() {
  chooseRange({ start: 0, end: 100 })
  chartView.value?.resetZoom()
}
function exportSamples() {
  if (!selected.value?.rows.length || isPending.value) return
  downloadSampleCsv(selected.value)
  auditAttempt(
    '下载历史样本 CSV',
    selected.value.filter.deviceId + ' / ' + selected.value.filter.pointId,
    '下载',
    '数据治理',
  )('成功')
}
const chart = computed<EChartsOption>(() => {
  const base = workbenchTimeSeries(data.value?.unit ?? '')
  return {
    ...base,
    grid: { ...base.grid, top: 26, bottom: canZoom.value ? 68 : 20 },
    xAxis: {
      ...base.xAxis,
      min: canZoom.value ? extent.value?.from : undefined,
      max: canZoom.value ? extent.value?.to : undefined,
    },
    dataZoom: canZoom.value
      ? [
          {
            type: 'slider',
            id: rangeSliderId,
            xAxisIndex: 0,
            start: 0,
            end: 100,
            height: 28,
            bottom: 15,
            filterMode: 'none',
            showDetail: true,
            brushSelect: false,
            ...workbenchRangeColors(),
          },
        ]
      : [],
    series: [
      {
        type: 'line',
        name: analysisPoints.find((p) => p.id === data.value?.filter.pointId)?.label ?? '样本',
        showSymbol: (data.value?.rows.length ?? 0) <= 1,
        data:
          data.value?.rows.map((row) => [
            Date.parse(row.time),
            typeof row.value === 'number' && Number.isFinite(row.value) ? row.value : null,
          ]) ?? [],
      },
    ],
  }
})
</script>

<template>
  <div class="workbench-stack admin-compact-stack">
    <WorkbenchPanel
      compact
      title="查询条件"
      description="查询时间按浏览器时区选择；CSV 保留 UTC 时间。Mock 单次最多查 24 小时。"
    >
      <el-form label-position="top" class="workbench-query" @submit.prevent="query">
        <el-form-item label="设备">
          <el-select v-model="deviceId" aria-label="设备">
            <el-option v-for="id in analysisDevices" :key="id" :label="id" :value="id" />
          </el-select>
        </el-form-item>
        <el-form-item label="测点">
          <el-select v-model="pointId" aria-label="测点">
            <el-option
              v-for="point in analysisPoints"
              :key="point.id"
              :label="point.label"
              :value="point.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="数据等级">
          <el-select v-model="level" aria-label="数据等级">
            <el-option v-for="(label, name) in levels" :key="name" :label="label" :value="name" />
          </el-select>
        </el-form-item>
        <el-form-item label="开始时间">
          <el-date-picker v-model="start" type="datetime" aria-label="开始时间" />
        </el-form-item>
        <el-form-item label="结束时间">
          <el-date-picker v-model="end" type="datetime" aria-label="结束时间" />
        </el-form-item>
        <div class="workbench-actions">
          <el-button
            type="primary"
            class="app-primary-action"
            native-type="submit"
            :loading="isPending"
            :disabled="!timeValid"
            >查询</el-button
          >
        </div>
      </el-form>
      <p v-if="!timeValid" class="app-caption">结束时间应晚于开始时间，且不超过 24 小时。</p>
    </WorkbenchPanel>
    <el-alert v-if="error" :title="error.message" type="error" :closable="false" show-icon />
    <WorkbenchPanel
      compact
      v-loading="isPending"
      title="数据预览"
      :description="
        data
          ? `${data.filter.deviceId} · ${data.filter.pointId} · ${levels[data.filter.level]} · 每 ${data.intervalSeconds} 秒一条 Mock 样本`
          : '提交查询后查看返回的数据。'
      "
    >
      <template v-if="data?.rows.length" #actions>
        <el-button v-if="isNarrowed" size="small" @click="resetRange">恢复全范围</el-button>
        <el-button
          size="small"
          type="primary"
          plain
          :disabled="!selected?.rows.length || isPending"
          @click="exportSamples"
          >导出 CSV（{{ selected?.rows.length ?? 0 }} 条）</el-button
        >
      </template>
      <el-empty
        v-if="!data?.rows.length"
        :description="data ? '此范围没有样本' : '暂无查询结果'"
        :image-size="68"
      />
      <template v-else>
        <p v-if="canZoom && hasChart" class="app-caption">
          拖动图下方滑块的两端选择范围，表格和导出使用同一选区。
        </p>
        <p v-else-if="!hasChart" class="app-caption">
          原始或非数值数据以表格展示，不生成数值趋势。
        </p>
        <WorkbenchChart
          v-if="hasChart"
          ref="chartView"
          :option="chart"
          :range-slider-id="rangeSliderId"
          label="查询结果时序图和时间范围滑块"
          @zoom-range="chooseRange"
        />
        <div class="app-actions range-summary" aria-live="polite">
          <span class="app-caption">
            选中 {{ selected?.rows.length ?? 0 }} / {{ data.rows.length }} 条
            <template v-if="selectionBounds">
              · {{ time(selectionBounds.from) }} 至 {{ time(selectionBounds.to) }}</template
            >
          </span>
          <el-button v-if="hasChart" link type="primary" @click="showRows = !showRows">{{
            showRows ? '收起记录' : '查看选中记录'
          }}</el-button>
        </div>
        <el-table
          v-if="!hasChart || showRows"
          :data="selected?.rows ?? []"
          max-height="var(--app-table-viewport-height)"
          size="small"
          empty-text="选区内没有样本"
        >
          <el-table-column label="时间" min-width="185">
            <template #default="{ row }">{{ time(row.time) }}</template>
          </el-table-column>
          <el-table-column
            prop="value"
            :label="data.unit ? '值（' + data.unit + '）' : '值'"
            min-width="125"
          />
          <el-table-column label="质量" min-width="120">
            <template #default="{ row }"
              ><el-tag effect="plain" :type="row.quality === 'GOOD' ? 'success' : 'warning'">{{
                row.quality
              }}</el-tag></template
            >
          </el-table-column>
        </el-table>
      </template>
    </WorkbenchPanel>
  </div>
</template>

<style scoped>
.range-summary {
  justify-content: space-between;
  margin-block: var(--app-space-2);
}
</style>
