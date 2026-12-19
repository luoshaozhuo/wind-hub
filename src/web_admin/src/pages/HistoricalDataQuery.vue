<script setup lang="ts">
import { computed, ref, shallowRef, onBeforeUnmount, watch } from 'vue'
import { Download } from '@element-plus/icons-vue'
import { queryHistory, exportHistory, type HistoryResult } from '../api/history'
import { analysisDevices, analysisPoints } from '../domain/workbench'
import { maxHistoryExportRows, type HistoryFilter } from '../domain/historyData'
import { useAuditAttempt } from '../composables/useAuditAttempt'

import WorkbenchPanel from '../components/workbench/WorkbenchPanel.vue'
import TurbinePlotOptions from '../components/workbench/TurbinePlotOptions.vue'
import type { TrendLaneHeight } from '../utils/chartTheme'
import TurbineTrendGrid from '../components/workbench/TurbineTrendGrid.vue'
import TurbineMultiAxisTrend from '../components/workbench/TurbineMultiAxisTrend.vue'
import TurbineScopeSelect from '../components/workbench/TurbineScopeSelect.vue'
import { workbenchScopeDevices, type TurbineTrendSeries } from '../domain/turbineScope'

const props = defineProps<{ farm: string }>()
const auditAttempt = useAuditAttempt()
const scope = ref<string>(props.farm ? analysisDevices[0] : '')
const pointIds = ref<string[]>(props.farm ? [analysisPoints[0].id] : [])
const now = new Date()
const start = ref<Date | null>(new Date(now.getTime() - 15 * 60_000))
const end = ref<Date | null>(now)
const result = shallowRef<HistoryResult>()
let controller = new AbortController()
onBeforeUnmount(() => controller.abort())
watch(
  () => props.farm,
  () => {
    controller.abort()
    controller = new AbortController()
    result.value = undefined
    error.value = ''
  },
)
const cursor = ref<{ source: string; at: number }>()
const querying = ref(false)
const exporting = ref(false)
const error = ref('')
const needsRequery = ref(false)
const number = (value: number) => value.toLocaleString('en-US')
const count = computed(() => result.value?.rowCount ?? 0)
const exceeds = computed(() => count.value > maxHistoryExportRows)
const timeValid = computed(
  () =>
    !!start.value &&
    !!end.value &&
    end.value.getTime() > start.value.getTime() &&
    end.value.getTime() - start.value.getTime() <= 86_400_000,
)
const plots = computed(() => {
  const charts = new Map<string, TurbineTrendSeries[]>()
  for (const { deviceId, pointId, unit, rows } of result.value?.series ?? []) {
    const items = charts.get(deviceId) ?? []
    items.push({
      pointId,
      unit,
      data: rows.map(({ time, value }) => [
        Date.parse(time),
        typeof value === 'number' ? value : null,
      ]),
    })
    charts.set(deviceId, items)
  }
  return [...charts]
})
function moveCursor(source: string, at?: number) {
  if (at !== undefined) {
    if (cursor.value?.at !== at || cursor.value.source !== source) cursor.value = { source, at }
  } else if (cursor.value?.source === source) cursor.value = undefined
}
const filter = computed<HistoryFilter | undefined>(() => {
  const ids = workbenchScopeDevices(scope.value)
  if (
    !props.farm ||
    !ids[0] ||
    !timeValid.value ||
    !start.value ||
    !end.value ||
    !pointIds.value.length
  )
    return
  return {
    farm: props.farm,
    deviceId: ids[0],
    ...(ids.length > 1 ? { deviceIds: [...ids] } : {}),
    pointIds: [...pointIds.value],
    startTime: start.value.toISOString(),
    endTime: end.value.toISOString(),
  }
})
const currentResult = computed(
  () =>
    !!result.value &&
    !needsRequery.value &&
    JSON.stringify(result.value.filter) === JSON.stringify(filter.value),
)
const busy = computed(() => querying.value || exporting.value)
const canQuery = computed(() => !!filter.value && !busy.value && !currentResult.value)
const canDownload = computed(
  () =>
    currentResult.value &&
    result.value?.complete &&
    result.value?.exact &&
    !busy.value &&
    !!count.value &&
    !exceeds.value,
)
const downloadTitle = computed(() => {
  if (!currentResult.value) return '下载 CSV'
  if (exceeds.value) return number(count.value) + ' 条，超过 50,000 条。请缩短时间范围或减少测点。'
  return count.value ? '下载 ' + number(count.value) + ' 条记录（UTC）' : '此范围没有样本'
})
async function query() {
  if (!filter.value || !canQuery.value) return
  const selectedFilter = filter.value
  const record = auditAttempt(
    '查询历史测点',
    (selectedFilter.deviceIds ?? [selectedFilter.deviceId]).join('、') +
      ' / ' +
      selectedFilter.pointIds.join('、'),
    '访问',
    '数据治理',
  )
  error.value = ''
  querying.value = true
  try {
    const { signal } = controller
    const response = await queryHistory(selectedFilter, signal)
    signal.throwIfAborted()
    result.value = response
    needsRequery.value = false
    cursor.value = undefined
    record('成功')
  } catch (e) {
    error.value = e instanceof Error ? e.message : '查询失败。'
    record('失败')
  } finally {
    querying.value = false
  }
}
async function exportSamples() {
  if (!result.value || !canDownload.value) return
  const snapshot = result.value.filter

  const record = auditAttempt(
    '下载历史测点 CSV',
    (snapshot.deviceIds ?? [snapshot.deviceId]).join('、') + ' / ' + snapshot.pointIds.join('、'),
    '下载',
    '数据治理',
  )
  error.value = ''
  exporting.value = true
  try {
    await exportHistory(result.value, controller.signal)
    record('成功')
  } catch (e) {
    needsRequery.value = true
    error.value = e instanceof Error ? e.message : '下载失败。'
    record('失败')
  } finally {
    exporting.value = false
  }
}
const columns = ref(2)
const laneHeight = ref<TrendLaneHeight>('standard')
</script>

<template>
  <WorkbenchPanel compact title="历史数据" hide-header class="history-query">
    <div class="history-query-body">
      <el-form
        label-position="top"
        size="default"
        class="workbench-query history-filter"
        :disabled="busy"
        @submit.prevent="query"
      >
        <el-form-item label="机组或分组">
          <TurbineScopeSelect v-model="scope" :disabled="!farm || busy" />
        </el-form-item>
        <el-form-item label="测点">
          <el-select
            v-model="pointIds"
            aria-label="测点"
            multiple
            filterable
            clearable
            placeholder="选择测点"
            :disabled="!farm"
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
              v-for="point in farm ? analysisPoints : []"
              :key="point.id"
              :label="point.label"
              :value="point.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="开始时间">
          <el-date-picker v-model="start" type="datetime" aria-label="开始时间" />
        </el-form-item>
        <el-form-item label="结束时间">
          <el-date-picker v-model="end" type="datetime" aria-label="结束时间" />
        </el-form-item>
        <div class="history-filter-submit" role="group" aria-label="查询与下载">
          <el-button
            type="primary"
            class="app-primary-action"
            native-type="submit"
            :loading="querying"
            :disabled="!canQuery"
            >查询</el-button
          >
          <span class="history-download" :title="downloadTitle">
            <el-button
              :icon="Download"
              :loading="exporting"
              :disabled="!canDownload"
              @click="exportSamples"
            >
              下载 CSV
            </el-button>
          </span>
        </div>
        <div class="history-plot-field">
          <TurbinePlotOptions v-model:columns="columns" v-model:lane-height="laneHeight" />
        </div>
      </el-form>
      <p v-if="!farm" class="app-caption">请先选择风场。</p>
      <p v-else-if="!timeValid" class="app-caption">
        结束时间应晚于开始时间，单次查询最多 24 小时。
      </p>
      <el-alert v-if="error" :title="error" type="error" :closable="false" show-icon />
      <p v-if="currentResult && !count" class="app-caption" role="status">此范围没有样本。</p>
      <p v-if="currentResult && result && count" class="app-caption" role="status">
        {{ result.exact ? '范围内共' : '已载入' }} {{ number(count) }} 条 · 趋势显示
        {{ result.series.reduce((n, g) => n + g.rows.length, 0) }} 条 ·
        {{ result.complete ? '查询完成' : '存在覆盖缺口，禁止导出'
        }}{{ !result.exact ? ' · 总数未知，禁止导出' : '' }}
      </p>
      <TurbineTrendGrid v-if="currentResult && plots.length" :columns="columns" spacious>
        <TurbineMultiAxisTrend
          v-for="[id, series] in plots"
          :key="id"
          :device="id"
          :series="series"
          :extent="result?.extent"
          :lane-height="laneHeight"
          :preference="farm + ':history'"
          :cursor="cursor"
          @time-cursor="moveCursor(id, $event)"
        />
      </TurbineTrendGrid>
    </div>
  </WorkbenchPanel>
</template>

<style scoped>
.history-query {
  container-type: inline-size;
}
.history-query-body {
  display: grid;
  gap: var(--app-space-3);
  min-width: 0;
}
.history-query-body > p {
  margin: 0;
}
.history-filter {
  grid-template-columns: repeat(2, minmax(0, 1fr));
  column-gap: var(--app-space-3);
  row-gap: var(--app-space-2);
  align-items: end;
}
.history-filter > * {
  min-inline-size: 0;
}
.history-filter-submit {
  display: flex;
  align-items: center;
  flex-wrap: nowrap;
  gap: var(--app-space-2);
  min-block-size: var(--app-control-height);
}
.history-download {
  display: inline-flex;
}
.history-plot-field {
  justify-self: end;
}
@container (min-width: 49rem) {
  .history-filter {
    grid-template-columns: repeat(4, minmax(0, 1fr));
  }
  .history-filter-submit,
  .history-plot-field {
    grid-column: span 2;
  }
}
@container (min-width: 64rem) {
  .history-filter {
    grid-template-columns:
      repeat(2, minmax(0, 1fr))
      repeat(2, minmax(0, 1.25fr))
      repeat(2, max-content);
  }
  .history-filter-submit,
  .history-plot-field {
    grid-column: auto;
  }
}
@container (max-width: 25rem) {
  .history-filter {
    grid-template-columns: minmax(0, 1fr);
  }
  .history-plot-field {
    justify-self: start;
  }
}
</style>
