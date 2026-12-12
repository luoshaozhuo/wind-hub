<script setup lang="ts">
import { computed, ref } from 'vue'
import { useMutation } from '@tanstack/vue-query'
import type { EChartsOption } from 'echarts'
import { WORKBENCH_MOCK, workbenchApi } from '../api/workbench'
import { analysisDevices, analysisPoints } from '../domain/workbench'
import type { DataLevel, SampleFilter } from '../domain/workbench'
import { useAuditAttempt } from '../composables/useAuditAttempt'
import { downloadSampleCsv } from '../utils/sampleExport'
import { workbenchTimeSeries } from '../utils/chartTheme'
import WorkbenchHeader from '../components/workbench/WorkbenchHeader.vue'
import WorkbenchPanel from '../components/workbench/WorkbenchPanel.vue'
import WorkbenchConnection from '../components/workbench/WorkbenchConnection.vue'
import WorkbenchChart from '../components/workbench/WorkbenchChart.vue'

const auditAttempt = useAuditAttempt()
const deviceId = ref<string>(analysisDevices[0])
const pointId = ref<string>(analysisPoints[0].id)
const level = ref<DataLevel>('business')
const now = new Date()
const start = ref<Date | null>(new Date(now.getTime() - 15 * 60_000))
const end = ref<Date | null>(now)
const view = ref('趋势')
const { data, error, isPending, mutate } = useMutation({
  mutationFn: (filter: SampleFilter) => workbenchApi.samples(filter),
})
const timeValid = computed(
  () =>
    !!start.value &&
    !!end.value &&
    end.value.getTime() > start.value.getTime() &&
    end.value.getTime() - start.value.getTime() <= 86_400_000,
)
function query() {
  if (!timeValid.value || !start.value || !end.value) return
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
      onSuccess: (result) => {
        view.value = result.filter.level === 'raw' ? '表格' : '趋势'
        record('成功')
      },
      onError: () => record('失败'),
    },
  )
}
function exportSamples() {
  if (!data.value?.rows.length) return
  downloadSampleCsv(data.value)
  auditAttempt(
    '下载历史样本 CSV',
    data.value.filter.deviceId + ' / ' + data.value.filter.pointId,
    '下载',
    '数据治理',
  )('成功')
}
const chart = computed<EChartsOption>(() => ({
  ...workbenchTimeSeries(data.value?.unit ?? ''),
  series: [
    {
      type: 'line',
      name:
        analysisPoints.find((point) => point.id === data.value?.filter.pointId)?.label ?? '样本',
      showSymbol: false,
      data:
        data.value?.rows.map((row) => [
          row.time,
          typeof row.value === 'number' ? row.value : null,
        ]) ?? [],
    },
  ],
}))
</script>

<template>
  <div class="workbench-stack">
    <WorkbenchHeader
      title="数据查询与导出"
      description="按设备、测点、数据等级和时间范围预览历史样本，导出当前结果。"
    />
    <WorkbenchConnection feature="历史数据查询与导出" />
    <template v-if="WORKBENCH_MOCK">
      <WorkbenchPanel
        title="查询条件"
        description="时间按浏览器时区选择；CSV 时间戳使用 UTC。示例查询最多 24 小时。"
      >
        <el-form label-position="top" class="workbench-query" @submit.prevent="query">
          <el-form-item label="设备"
            ><el-select v-model="deviceId" aria-label="设备"
              ><el-option
                v-for="id in analysisDevices"
                :key="id"
                :label="id"
                :value="id" /></el-select
          ></el-form-item>
          <el-form-item label="测点"
            ><el-select v-model="pointId" aria-label="测点"
              ><el-option
                v-for="point in analysisPoints"
                :key="point.id"
                :label="point.label"
                :value="point.id" /></el-select
          ></el-form-item>
          <el-form-item label="数据等级"
            ><el-select v-model="level" aria-label="数据等级"
              ><el-option
                v-for="name in ['raw', 'protocol', 'business']"
                :key="name"
                :label="name"
                :value="name" /></el-select
          ></el-form-item>
          <el-form-item label="开始时间"
            ><el-date-picker v-model="start" type="datetime" aria-label="开始时间"
          /></el-form-item>
          <el-form-item label="结束时间"
            ><el-date-picker v-model="end" type="datetime" aria-label="结束时间"
          /></el-form-item>
          <div class="workbench-actions">
            <el-button
              type="primary"
              native-type="submit"
              :loading="isPending"
              :disabled="!timeValid"
              >查询</el-button
            >
          </div>
        </el-form>
        <p v-if="!timeValid" class="subtle">结束时间应晚于开始时间，且不超过 24 小时。</p>
      </WorkbenchPanel>
      <el-alert v-if="error" :title="error.message" type="error" :closable="false" show-icon />
      <WorkbenchPanel
        title="样本预览"
        v-loading="isPending"
        :description="
          data
            ? `${data.filter.deviceId} · ${data.filter.pointId} · ${data.filter.level} · ${data.rows.length} 行 · 每 ${data.intervalSeconds} 秒一条示例样本`
            : '提交查询后查看趋势或明细。'
        "
      >
        <template v-if="data?.rows.length" #actions>
          <el-segmented
            v-if="data.filter.level !== 'raw'"
            v-model="view"
            :options="['趋势', '表格']"
          />
          <el-button :disabled="isPending" @click="exportSamples">导出预览 CSV</el-button>
        </template>
        <el-empty
          v-if="!data?.rows.length"
          :description="data ? '此范围没有样本' : '暂无查询结果'"
        />
        <WorkbenchChart
          v-else-if="view === '趋势' && data.filter.level !== 'raw'"
          :option="chart"
          label="查询结果时域趋势"
        />
        <el-table v-else :data="data.rows" :max-height="'var(--app-table-viewport-height)'">
          <el-table-column label="时间" min-width="185"
            ><template #default="{ row }">{{
              new Date(row.time).toLocaleString()
            }}</template></el-table-column
          >
          <el-table-column prop="value" :label="`值（${data.unit}）`" min-width="110" />
          <el-table-column label="质量" min-width="130"
            ><template #default="{ row }"
              ><el-tag :type="row.quality === 'GOOD' ? 'success' : 'warning'">{{
                row.quality
              }}</el-tag></template
            ></el-table-column
          >
        </el-table>
      </WorkbenchPanel>
    </template>
  </div>
</template>
