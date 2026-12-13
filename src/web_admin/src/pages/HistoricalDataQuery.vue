<script setup lang="ts">
import { computed, ref, shallowRef } from 'vue'
import { Download } from '@element-plus/icons-vue'
import { workbenchApi } from '../api/workbench'
import { analysisDevices, analysisPoints } from '../domain/workbench'
import {
  maxHistoryExportRows,
  type HistoryFilter,
  type HistoryPreview,
} from '../domain/historyData'
import { useAuditAttempt } from '../composables/useAuditAttempt'
import { downloadHistoryCsv } from '../utils/historyCsv'
import WorkbenchPanel from '../components/workbench/WorkbenchPanel.vue'
import TurbineColumnSelect from '../components/workbench/TurbineColumnSelect.vue'
import TurbineTrendGrid from '../components/workbench/TurbineTrendGrid.vue'
import TurbineMultiAxisTrend from '../components/workbench/TurbineMultiAxisTrend.vue'
import TurbineScopeSelect from '../components/workbench/TurbineScopeSelect.vue'
import { workbenchScopeDevices, type TurbineTrendSeries } from '../domain/turbineScope'

const props = defineProps<{ farm: string; seeded: boolean }>()
const auditAttempt = useAuditAttempt()
const scope = ref<string>(props.seeded ? analysisDevices[0] : '')
const pointIds = ref<string[]>(props.seeded ? [analysisPoints[0].id] : [])
const now = new Date()
const start = ref<Date | null>(new Date(now.getTime() - 15 * 60_000))
const end = ref<Date | null>(now)
const result = shallowRef<HistoryPreview>()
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
    !props.seeded ||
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
  () => currentResult.value && !busy.value && !!count.value && !exceeds.value,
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
    const response = await workbenchApi.queryHistory(selectedFilter)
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
  const expected = count.value
  const record = auditAttempt(
    '下载历史测点 CSV',
    (snapshot.deviceIds ?? [snapshot.deviceId]).join('、') + ' / ' + snapshot.pointIds.join('、'),
    '下载',
    '数据治理',
  )
  error.value = ''
  exporting.value = true
  try {
    const full = await workbenchApi.exportHistory(snapshot)
    const expectedKeys = (snapshot.deviceIds ?? [snapshot.deviceId]).flatMap((id) =>
      snapshot.pointIds.map((point) => id + ':' + point),
    )
    const keys = new Set(full.series.map(({ deviceId, pointId }) => deviceId + ':' + pointId))
    if (
      full.rowCount !== expected ||
      JSON.stringify(full.filter) !== JSON.stringify(snapshot) ||
      keys.size !== expectedKeys.length ||
      full.series.length !== expectedKeys.length ||
      expectedKeys.some((key) => !keys.has(key))
    ) {
      needsRequery.value = true
      throw Error('返回的范围或记录数与查询结果不符，请重新查询后再下载。')
    }
    downloadHistoryCsv(full)
    record('成功')
  } catch (e) {
    error.value = e instanceof Error ? e.message : '下载失败。'
    record('失败')
  } finally {
    exporting.value = false
  }
}
const columns = ref(2)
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
        :disabled="busy"
        @submit.prevent="query"
      >
        <div class="history-filter-targets">
          <el-form-item label="机组或分组">
            <TurbineScopeSelect v-model="scope" :disabled="!seeded || busy" />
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
          <el-form-item label="每行机组数" class="trend-column-field">
            <TurbineColumnSelect v-model="columns" />
          </el-form-item>
        </div>
      </el-form>
      <p v-if="!seeded" class="app-caption">当前风场没有模拟历史记录。</p>
      <p v-else-if="!timeValid" class="app-caption">
        结束时间应晚于开始时间，Mock 单次查询最多 24 小时。
      </p>
    </WorkbenchPanel>
    <el-alert v-if="error" :title="error" type="error" :closable="false" show-icon />
    <p v-if="currentResult && !count" class="app-caption" role="status">此范围没有样本。</p>
    <TurbineTrendGrid :columns="columns" spacious>
      <TurbineMultiAxisTrend
        v-for="[id, series] in plots"
        :key="id"
        :device="id"
        :series="series"
        :extent="result?.extent"
        :preference="farm + ':history'"
        :cursor="cursor"
        @time-cursor="moveCursor(id, $event)"
      />
    </TurbineTrendGrid>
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
  grid-template-columns: repeat(2, minmax(0, 1fr)) max-content max-content;
}
.history-filter-submit {
  display: flex;
  flex-wrap: nowrap;
  justify-content: flex-end;
  align-items: center;
  gap: var(--app-space-2);
}
.history-download {
  display: inline-flex;
}
@container (min-width: 63rem) {
  .history-filter {
    grid-template-columns: minmax(0, 2fr) minmax(0, 6fr);
  }
}
@container (max-width: 40rem) {
  .history-filter-period {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .history-filter-submit {
    justify-content: flex-start;
  }
}
@container (max-width: 23rem) {
  .history-filter-period {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
