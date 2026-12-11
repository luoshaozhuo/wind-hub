<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import type { EChartsOption } from 'echarts'
import { WORKBENCH_MOCK } from '../api/workbench'
import DataExplorePage from './DataExplorePage.vue'
import ExplorationDataPicker from '../components/workbench/ExplorationDataPicker.vue'
import WorkbenchChart from '../components/workbench/WorkbenchChart.vue'
import WorkbenchHeader from '../components/workbench/WorkbenchHeader.vue'
import WorkbenchPanel from '../components/workbench/WorkbenchPanel.vue'
import {
  analysisThemes,
  categoryForMethod,
  toolCategories,
  datasetVersion,
  explorationMethods,
  runAnalysis,
  windowSizes,
} from '../domain/exploration'
import type { AnalysisResult, Method, Selection } from '../domain/exploration'
import type { PageId } from '../domain/workspaces'

const props = defineProps<{ page: PageId }>()
const emit = defineEmits<{ navigate: [page: PageId] }>()
const regimeTab = ref<'cluster' | 'load'>('cluster')
const sourceTab = ref<'sample' | 'history'>('sample')
const selection = ref<Selection>({ device: 'WTG-01', signal: 'power', start: 0, length: 240 })
const method = ref<Method>('time')
const defaults: Partial<Record<Method, number>> = {
  spectrum: 32,
  spectrogram: 32,
  stats: 10,
  association: 12,
  cluster: 3,
  anomaly: 3,
  fatigue: 3,
}
const parameter = ref(0)
const saved = ref<{ selection: Selection; method: Method; parameter: number }>()
const result = ref<AnalysisResult>()
const error = ref('')
const category = computed(() => toolCategories.find((item) => item.id === props.page))
const methodsHere = computed(() => category.value?.methods ?? [method.value])
const theme = computed(() => analysisThemes.find(([id]) => id === props.page))
const title = computed(
  () => theme.value?.[1] ?? (props.page === 'Explore' ? '数据工作台' : '分析工具'),
)
const methodCategory = computed(() => categoryForMethod(method.value))
function selectToolTab(value: string | number) {
  const tab = toolCategories.find(({ id }) => id === value)
  if (tab && tab.id !== props.page) emit('navigate', tab.id)
}
function openTool() {
  emit('navigate', (methodCategory.value ?? toolCategories[0]).id)
}
const description = computed(
  () =>
    theme.value?.[2] ??
    (props.page === 'Explore'
      ? '预览数据、保存样本范围，再进入分析。'
      : '选择工具类别和方法，设置参数后运行分析。'),
)
const parameterLabels: Partial<Record<Method, string>> = {
  spectrum: '窗长（点）',
  spectrogram: '窗长（点）',
  stats: '分箱数',
  association: '最大滞后（秒）',
  cluster: '组数',
  anomaly: '阈值（σ）',
  load: '载荷谱工况',
  fatigue: '示例 S–N 斜率 m',
}
const parameterLabel = computed(() => parameterLabels[method.value] ?? '')
const parameterOptions = computed(() => {
  switch (method.value) {
    case 'spectrum':
    case 'spectrogram':
      return [32, 64]
    case 'stats':
      return [6, 10, 16, 20]
    case 'association':
      return [6, 12, 24, 30]
    case 'cluster':
      return [2, 3, 4]
    case 'anomaly':
      return [2, 3, 4, 5]
    case 'load':
      return [0, 1, 2, 3]
    case 'fatigue':
      return [3, 4, 5]
    default:
      return []
  }
})

function setMethod(value: Method) {
  method.value = value
  parameter.value = defaults[value] ?? 0
}

watch(
  [selection, method, parameter],
  () => {
    result.value = undefined
    error.value = ''
  },
  { deep: true, flush: 'sync' },
)

watch(
  () => props.page,
  () => {
    const configured = props.page === 'AnalysisRegime' ? regimeTab.value : theme.value?.[3]
    if (!configured) {
      const target = category.value
      if (target && !target.methods.some((id) => id === method.value)) setMethod(target.methods[0])
      return
    }
    setMethod(configured)
    if (configured === 'load' || configured === 'fatigue') selection.value.signal = 'load'
    if (configured === 'bias') selection.value.signal = 'power'
  },
  { immediate: true },
)

function selectRegimeTab(value: string | number) {
  if (value !== 'load' && value !== 'cluster') return
  setMethod(value)
  if (value === 'load') selection.value.signal = 'load'
}
function optionLabel(value: number) {
  return method.value === 'load'
    ? ['全部工况', '样例低风区', '样例中风区', '样例高风区'][value]
    : String(value)
}
function run() {
  error.value = ''
  try {
    result.value = runAnalysis(selection.value, method.value, parameter.value)
  } catch (cause) {
    result.value = undefined
    error.value = cause instanceof Error ? cause.message : '该数据无法分析。'
  }
}

const storageKey = 'wind-hub:explore:' + datasetVersion
try {
  const snapshot = JSON.parse(sessionStorage.getItem(storageKey) ?? 'null')
  if (
    snapshot &&
    ['WTG-01', 'WTG-02'].includes(snapshot.selection?.device) &&
    ['power', 'load'].includes(snapshot.selection.signal) &&
    [0, 30, 60].includes(snapshot.selection.start) &&
    windowSizes.includes(snapshot.selection.length) &&
    Object.prototype.hasOwnProperty.call(explorationMethods, snapshot.method) &&
    Number.isFinite(snapshot.parameter)
  )
    saved.value = snapshot
} catch {
  /* Local storage is optional. */
}

function save() {
  saved.value = {
    selection: { ...selection.value },
    method: method.value,
    parameter: parameter.value,
  }
  try {
    sessionStorage.setItem(storageKey, JSON.stringify(saved.value))
  } catch {
    /* Keep the selection in memory. */
  }
  ElMessage.success('当前样本范围已保存')
}

function restore() {
  if (!saved.value) return
  selection.value = { ...saved.value.selection }
  if (!theme.value) {
    const target = categoryForMethod(saved.value.method)
    if (category.value && !target) return
    method.value = saved.value.method
    parameter.value = saved.value.parameter
    if (category.value && target) emit('navigate', target.id)
  }
}

function exportAnalysis() {
  if (!result.value) return
  const record = {
    source: 'synthetic',
    datasetVersion,
    selection: selection.value,
    method: method.value,
    parameter: parameter.value,
    result: result.value,
  }
  const blob = new Blob([JSON.stringify(record, null, 2)], {
    type: 'application/json;charset=utf-8',
  })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = 'wind-hub-analysis-' + method.value + '.json'
  link.click()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}
const chart = computed<EChartsOption>(() => {
  const value = result.value
  if (!value) return {}
  const h = value.heat
  const base: EChartsOption = {
    animation: false,
    tooltip: { trigger: 'item' },
    grid: { left: 14, right: 25, top: 48, bottom: h ? 82 : 50, containLabel: true },
    xAxis: {
      type: h ? 'category' : 'value',
      name: value.x,
      nameLocation: 'middle',
      nameGap: 32,
      data: h?.x,
      scale: true,
    },
    yAxis: {
      type: h ? 'category' : 'value',
      name: value.y,
      data: h?.y.map((v) => Number(v.toFixed(3))),
      scale: true,
    },
  }
  if (h)
    return {
      ...base,
      visualMap: {
        min: 0,
        max: Math.max(...h.points.map((p) => p[2]), 1),
        orient: 'horizontal',
        left: 'center',
        bottom: 0,
      },
      series: [{ name: '相对谱幅', type: 'heatmap', data: h.points }],
    }
  return {
    ...base,
    legend: value.series.length > 1 ? { top: 0 } : undefined,
    series: value.series.map((s) => ({
      name: s.name,
      type: s.kind ?? 'line',
      data: s.data,
      symbolSize: 7,
      showSymbol: false,
    })),
  }
})
</script>

<template>
  <div class="workbench-stack">
    <WorkbenchHeader :title="title" :description="description" />
    <el-tabs
      v-if="category"
      :model-value="category.id"
      aria-label="分析工具类别"
      @update:model-value="selectToolTab"
    >
      <el-tab-pane v-for="tab in toolCategories" :key="tab.id" :label="tab.label" :name="tab.id" />
    </el-tabs>
    <template v-if="page === 'Explore'">
      <el-tabs v-model="sourceTab" aria-label="数据来源">
        <el-tab-pane label="分析样例" name="sample" />
        <el-tab-pane label="历史数据查询与导出" name="history" />
      </el-tabs>
      <DataExplorePage v-if="sourceTab === 'history'" />
    </template>
    <el-alert
      v-if="!WORKBENCH_MOCK && (page !== 'Explore' || sourceTab !== 'history')"
      title="正式分析服务尚未接入"
      type="info"
      :closable="false"
      show-icon
    />
    <template v-else-if="WORKBENCH_MOCK && (page !== 'Explore' || sourceTab === 'sample')">
      <el-tabs
        v-if="page === 'AnalysisRegime'"
        v-model="regimeTab"
        aria-label="工况归集视图"
        @tab-change="selectRegimeTab"
      >
        <el-tab-pane label="工况分组" name="cluster" />
        <el-tab-pane label="载荷谱" name="load" />
      </el-tabs>
      <ExplorationDataPicker v-model="selection">
        <template #actions>
          <el-button v-if="saved" size="small" @click="restore">恢复已存范围</el-button>
          <el-button size="small" @click="save">保存数据范围</el-button>
        </template>
      </ExplorationDataPicker>
      <WorkbenchPanel v-if="page === 'Explore'" compact title="从哪里开始">
        <div class="workbench-actions exploration-start">
          <el-button type="primary" @click="openTool">进入分析工具</el-button>
          <el-button @click="emit('navigate', 'AnalysisCompare')">用这组数据做对比验证</el-button>
        </div>
        <p class="app-caption">
          本页的分析样例与历史查询独立；正式 SciPy / scikit-learn 服务尚未接入。
        </p>
      </WorkbenchPanel>
      <WorkbenchPanel
        v-else
        compact
        title="分析设置"
        :description="
          theme
            ? methodCategory
              ? '已选用主题预设；可携带当前数据及参数转到工具页。'
              : '已选用此主题的专属方法。'
            : '请选择方法；计算在浏览器内完成，仅用于合成样例。'
        "
      >
        <el-form class="workbench-query" label-position="top">
          <el-form-item label="方法">
            <el-select
              :model-value="method"
              aria-label="分析方法"
              :disabled="Boolean(theme)"
              @change="setMethod"
            >
              <el-option
                v-for="id in methodsHere"
                :key="id"
                :label="explorationMethods[id]"
                :value="id"
              />
            </el-select>
          </el-form-item>
          <el-form-item v-if="parameterOptions.length" :label="parameterLabel">
            <el-select v-model="parameter" :aria-label="parameterLabel">
              <el-option
                v-for="option in parameterOptions"
                :key="option"
                :label="optionLabel(option)"
                :value="option"
              />
            </el-select>
          </el-form-item>
        </el-form>
        <div class="workbench-actions exploration-start">
          <el-button type="primary" @click="run">运行分析</el-button>
          <el-button v-if="theme && methodCategory" @click="openTool">带到分析工具</el-button>
        </div>
      </WorkbenchPanel>
      <el-alert v-if="error" :title="error" type="warning" :closable="false" show-icon />
      <WorkbenchPanel
        v-if="result"
        compact
        title="分析结果"
        :description="
          selection.device +
          ' · ' +
          selection.start +
          '–' +
          (selection.start + selection.length - 1) +
          ' s · ' +
          explorationMethods[method]
        "
      >
        <template #actions
          ><el-button size="small" @click="exportAnalysis">下载分析记录</el-button></template
        >
        <el-descriptions v-if="result.metrics.length" border :column="2" size="small">
          <el-descriptions-item v-for="[key, value] in result.metrics" :key="key" :label="key">{{
            value
          }}</el-descriptions-item>
        </el-descriptions>
        <WorkbenchChart :option="chart" :label="explorationMethods[method] + '结果图'" />
        <p class="app-caption">{{ result.caption }}</p>
      </WorkbenchPanel>
    </template>
  </div>
</template>

<style scoped>
.exploration-start {
  justify-content: flex-start;
  margin-top: var(--app-space-3);
}
</style>
