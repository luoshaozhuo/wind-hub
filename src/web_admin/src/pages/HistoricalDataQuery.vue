<script setup lang="ts">
import { computed, ref, shallowRef } from 'vue'
import { workbenchApi } from '../api/workbench'
import { analysisDevices, analysisPoints } from '../domain/workbench'
import {
  maxHistoryExportRows,
  selectedRowCount,
  type HistoryFilter,
  type HistoryPreview,
} from '../domain/historyData'
import type { TimeRange } from '../domain/sampleRange'
import { useAuditAttempt } from '../composables/useAuditAttempt'
import { downloadHistoryCsv } from '../utils/historyCsv'
import { formatTimestamp } from '../utils/format'
import WorkbenchPanel from '../components/workbench/WorkbenchPanel.vue'
import HistorySeriesCard from '../components/workbench/HistorySeriesCard.vue'

const props = defineProps<{ farm: string; seeded: boolean }>()
const auditAttempt = useAuditAttempt()
const deviceId = ref<string>(props.seeded ? analysisDevices[0] : '')
const pointIds = ref<string[]>(props.seeded ? [analysisPoints[0].id] : [])
const now = new Date()
const start = ref<Date | null>(new Date(now.getTime() - 15 * 60_000))
const end = ref<Date | null>(now)
const result = shallowRef<HistoryPreview>()
const range = ref<TimeRange>()
const resultRevision = ref(0)
const querying = ref(false)
const exporting = ref(false)
const error = ref('')
const time = (value: number) => formatTimestamp(new Date(value))
const number = (value: number) => value.toLocaleString('en-US')
const count = computed(() =>
  result.value ? selectedRowCount(result.value.extent, result.value.series.length, range.value) : 0,
)
const exceeds = computed(() => count.value > maxHistoryExportRows)
const selection = computed(() => range.value ?? result.value?.extent)
const durationSeconds = computed(() => {
  const extent = result.value?.extent
  return extent ? (extent.to - extent.from) / 1000 : 0
})
const sliderRange = computed<[number, number]>({
  get() {
    const extent = result.value?.extent
    if (!extent || !range.value) return [0, durationSeconds.value]
    return [(range.value.from - extent.from) / 1000, (range.value.to - extent.from) / 1000]
  },
  set([start, end]) {
    const extent = result.value?.extent
    if (!extent) return
    range.value =
      start === 0 && end === durationSeconds.value
        ? undefined
        : { from: extent.from + start * 1000, to: extent.from + end * 1000 }
  },
})
const sliderTime = (offset: number) => time((result.value?.extent?.from ?? 0) + offset * 1000)
const timeValid = computed(
  () =>
    !!start.value &&
    !!end.value &&
    end.value.getTime() > start.value.getTime() &&
    end.value.getTime() - start.value.getTime() <= 86_400_000,
)
const filter = computed<HistoryFilter | undefined>(() => {
  if (
    !props.seeded ||
    !props.farm ||
    !timeValid.value ||
    !start.value ||
    !end.value ||
    !pointIds.value.length
  )
    return
  return {
    farm: props.farm,
    deviceId: deviceId.value,
    pointIds: [...pointIds.value],
    startTime: start.value.toISOString(),
    endTime: end.value.toISOString(),
  }
})
const queryDirty = computed(
  () => result.value && JSON.stringify(result.value.filter) !== JSON.stringify(filter.value),
)
async function query() {
  if (!filter.value || querying.value || exporting.value) return
  const selectedFilter = filter.value
  const record = auditAttempt(
    '查询历史测点',
    selectedFilter.deviceId + ' / ' + selectedFilter.pointIds.join('、'),
    '访问',
    '数据治理',
  )
  error.value = ''
  querying.value = true
  try {
    const response = await workbenchApi.queryHistory(selectedFilter)
    range.value = undefined
    result.value = response
    resultRevision.value += 1
    record('成功')
  } catch (e) {
    error.value = e instanceof Error ? e.message : '查询失败。'
    record('失败')
  } finally {
    querying.value = false
  }
}
async function exportSamples() {
  if (
    !result.value ||
    !count.value ||
    exceeds.value ||
    querying.value ||
    exporting.value ||
    queryDirty.value
  )
    return
  const snapshot = result.value.filter
  const selectedRange = range.value && { ...range.value }
  const expected = count.value
  const record = auditAttempt(
    '下载历史测点 CSV',
    snapshot.deviceId + ' / ' + snapshot.pointIds.join('、'),
    '下载',
    '数据治理',
  )
  error.value = ''
  exporting.value = true
  try {
    const full = await workbenchApi.exportHistory(snapshot, selectedRange)
    if (full.rowCount !== expected) throw Error('返回的记录数与选区不符，请重新查询后再下载。')
    downloadHistoryCsv(full)
    record('成功')
  } catch (e) {
    error.value = e instanceof Error ? e.message : '下载失败。'
    record('失败')
  } finally {
    exporting.value = false
  }
}
</script>

<template>
  <div class="workbench-stack admin-compact-stack history-query">
    <WorkbenchPanel
      compact
      title="查询条件"
      description="时间按浏览器时区选择。此预览使用模拟的时序记录，未连接真实 TDengine。"
    >
      <el-form
        label-position="top"
        class="workbench-query history-filter"
        :disabled="querying || exporting"
        @submit.prevent="query"
      >
        <div class="history-filter-targets">
          <el-form-item label="设备">
            <el-select v-model="deviceId" aria-label="设备" :disabled="!seeded">
              <el-option
                v-for="id in seeded ? analysisDevices : []"
                :key="id"
                :label="id"
                :value="id"
              />
            </el-select>
          </el-form-item>
          <el-form-item label="测点">
            <el-select
              v-model="pointIds"
              aria-label="测点"
              multiple
              filterable
              clearable
              placeholder="选择测点"
              :disabled="!seeded"
            >
              <template #tag>
                <el-tag
                  v-if="pointIds.length"
                  size="small"
                  type="info"
                  :title="
                    analysisPoints
                      .filter((p) => pointIds.includes(p.id))
                      .map((p) => p.label)
                      .join('、')
                  "
                  >已选 {{ pointIds.length }} 项</el-tag
                >
              </template>
              <el-option
                v-for="point in seeded ? analysisPoints : []"
                :key="point.id"
                :label="point.label"
                :value="point.id"
              />
            </el-select>
          </el-form-item>
        </div>
        <div class="history-filter-period">
          <el-form-item label="开始时间">
            <el-date-picker v-model="start" type="datetime" aria-label="开始时间" />
          </el-form-item>
          <el-form-item label="结束时间">
            <el-date-picker v-model="end" type="datetime" aria-label="结束时间" />
          </el-form-item>
          <div class="history-filter-submit">
            <el-button
              type="primary"
              class="app-primary-action"
              native-type="submit"
              :loading="querying"
              :disabled="!filter"
              >查询</el-button
            >
          </div>
        </div>
      </el-form>
      <p v-if="!seeded" class="app-caption">当前风场没有模拟历史记录。</p>
      <p v-else-if="!timeValid" class="app-caption">
        结束时间应晚于开始时间，Mock 单次查询最多 24 小时。
      </p>
    </WorkbenchPanel>
    <el-alert v-if="error" :title="error" type="error" :closable="false" show-icon />
    <template v-if="result?.rowCount">
      <div class="history-results-tools" role="group" aria-label="历史查询结果操作">
        <div v-if="durationSeconds > 0" class="history-selection">
          <span class="app-caption">时间选区</span>
          <el-slider
            v-model="sliderRange"
            range
            :max="durationSeconds"
            :disabled="exporting || querying"
            :format-tooltip="sliderTime"
            range-start-label="选择范围开始时间"
            range-end-label="选择范围结束时间"
          />
        </div>
        <div class="workbench-actions history-result-actions">
          <span
            v-if="selection"
            class="app-caption history-count"
            :title="time(selection.from) + ' 至 ' + time(selection.to)"
            aria-live="polite"
          >
            {{ number(count) }} / {{ number(result.rowCount) }} 条
          </span>
          <el-button v-if="range" size="small" text :disabled="exporting" @click="range = undefined"
            >恢复全范围</el-button
          >
          <el-button
            size="small"
            type="primary"
            plain
            title="下载选区内的全部记录（UTC），最多 50,000 条"
            :loading="exporting"
            :disabled="exceeds || !count || querying || queryDirty"
            @click="exportSamples"
            >下载 CSV</el-button
          >
        </div>
      </div>
      <p v-if="exceeds" class="app-caption" role="status">
        超过 50,000 条，请缩小时间选区或减少测点。
      </p>
      <p v-else-if="queryDirty" class="app-caption" role="status">
        查询条件已修改，请重新查询后再下载。
      </p>
    </template>
    <p v-else-if="result" class="app-caption" role="status">此范围没有样本。</p>
    <div v-if="result?.rowCount" class="history-series-grid">
      <HistorySeriesCard
        v-for="series in result.series"
        :key="resultRevision + ':' + series.pointId"
        :series="series"
        :extent="result.extent"
        :range="range"
      />
    </div>
  </div>
</template>

<style scoped>
.history-query {
  container-type: inline-size;
}
.history-filter {
  grid-template-columns: minmax(0, 1fr);
  column-gap: var(--app-space-3);
  row-gap: var(--app-space-2);
}
.history-filter-targets,
.history-filter-period {
  display: grid;
  align-items: end;
  gap: var(--app-space-2) var(--app-space-3);
  min-width: 0;
}
.history-filter-targets {
  grid-template-columns: repeat(2, minmax(0, 1fr));
}
.history-filter-period {
  grid-template-columns: repeat(2, minmax(0, 1fr)) max-content;
}
.history-filter-submit .el-button {
  padding-inline: var(--app-space-4);
}
@container (min-width: 50rem) {
  .history-filter {
    grid-template-columns: minmax(0, 3fr) minmax(0, 5fr);
  }
}
@container (max-width: 32rem) {
  .history-filter-period {
    grid-template-columns: minmax(0, 1fr) max-content;
  }
  .history-filter-period > :first-child {
    grid-column: 1 / -1;
  }
}
.history-results-tools {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--app-space-1) var(--app-space-3);
  min-width: 0;
}
.history-selection {
  display: flex;
  flex: 1 1 var(--app-field-width-md);
  align-items: center;
  gap: var(--app-space-2);
  min-width: 0;
  padding-inline-end: var(--app-space-2);
}
.history-selection .app-caption,
.history-count {
  white-space: nowrap;
}
.history-result-actions {
  margin-inline-start: auto;
}
.history-series-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: var(--app-space-2);
}
.history-series-grid > * {
  min-width: 0;
}
@container (min-width: 30rem) {
  .history-series-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
@container (min-width: 46rem) {
  .history-series-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}
@container (min-width: 62rem) {
  .history-series-grid {
    grid-template-columns: repeat(4, minmax(0, 1fr));
  }
}
</style>
