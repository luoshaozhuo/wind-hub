<script setup lang="ts">
import { exportAnalysis } from '../api/history'
import { useAnalysisJob } from '../composables/useAnalysisJob'
import { useAnalysisSeries } from '../composables/useAnalysisSeries'
import { useTaskTab } from '../composables/useTaskTab'
import { computed, ref, watch } from 'vue'
import { feedback } from '../composables/feedback'

import ExplorationDataPicker from '../components/workbench/ExplorationDataPicker.vue'
import ExplorationResult from '../components/workbench/ExplorationResult.vue'
import AnalysisToolBoard from './AnalysisToolBoard.vue'
import {
  analysisDefaults,
  downloadAnalysis,
  parameterLabels,
  parameterOptionsFor,
  readAnalysisSnapshot,
  writeAnalysisSnapshot,
} from '../domain/analysisBoard'
import WorkbenchHeader from '../components/workbench/WorkbenchHeader.vue'
import WorkbenchPanel from '../components/workbench/WorkbenchPanel.vue'
import {
  analysisThemes,
  categoryForMethod,
  toolCategories,
  explorationMethods,
} from '../domain/exploration'
import type { Method, Selection } from '../domain/exploration'
import type { PageId } from '../domain/workspaces'

const props = defineProps<{ farm: string; page: PageId }>()
const emit = defineEmits<{ navigate: [page: PageId] }>()
const regimeTab = useTaskTab('analysis/AnalysisRegime')
const selection = ref<Selection>({ device: 'WTG-01', signal: 'power', start: 0, length: 240 })
const method = ref<Method>('time')
const parameter = ref(0)
const saved = ref<{ selection: Selection; method: Method; parameter: number }>()
const category = computed(() => toolCategories.find((item) => item.id === props.page))
const methodsHere = computed(() => category.value?.methods ?? [method.value])
const theme = computed(() => analysisThemes.find(([id]) => id === props.page))
const title = computed(() => theme.value?.[1] ?? '分析工具')
const methodCategory = computed(() => categoryForMethod(method.value))
function openTool() {
  writeAnalysisSnapshot(
    { selection: { ...selection.value }, method: method.value, parameter: parameter.value },
    true,
    props.farm,
  )
  emit('navigate', (methodCategory.value ?? toolCategories[0]).id)
}
const description = computed(() => theme.value?.[2] ?? '选择工具类别和方法，设置参数后运行分析。')
const parameterLabel = computed(() => parameterLabels[method.value] ?? '')
const parameterOptions = computed(() => parameterOptionsFor(method.value))

function setMethod(value: Method) {
  method.value = value
  parameter.value = analysisDefaults[value] ?? 0
}

watch(
  () => [props.page, regimeTab.value],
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

function optionLabel(value: number) {
  return method.value === 'load' ? ['全部工况', '低风区', '中风区', '高风区'][value] : String(value)
}
const {
  data: series,
  error: seriesError,
  refetch,
} = useAnalysisSeries(props.farm, selection, () => !category.value)
const { result, error, run, running, cancel, job, progress, cancelling } = useAnalysisJob(() => ({
  farm: props.farm,
  selection: selection.value,
  series: series.value,
  method: method.value,
  parameter: parameter.value,
}))
const workbookEnabled = import.meta.env.VITE_API_MODE !== 'mock'
const exporting = ref(false)
watch(job, (_, __, cleanup) => {
  const controller = new AbortController()
  exportSignal = controller.signal
  cleanup(() => controller.abort())
})
let exportSignal: AbortSignal | undefined
async function downloadWorkbook() {
  const current = job.value
  if (!current || current.state !== 'completed' || !exportSignal || exporting.value) return
  const signal = exportSignal
  exporting.value = true
  try {
    await exportAnalysis(props.farm, current.job_id, current.dataset_version, signal)
  } catch {
    if (!signal.aborted) feedback.error('分析表格导出失败，请核对下载权限和任务状态。')
  } finally {
    exporting.value = false
  }
}
saved.value = readAnalysisSnapshot(false, props.farm)
function save() {
  saved.value = {
    selection: { ...selection.value },
    method: method.value,
    parameter: parameter.value,
  }
  writeAnalysisSnapshot(saved.value, false, props.farm)
  feedback.success('当前样本范围已保存')
}
function restore() {
  if (saved.value) selection.value = { ...saved.value.selection }
}
</script>

<template>
  <AnalysisToolBoard v-if="category" :key="category.id" :category-id="category.id" :farm="farm" />
  <div v-else class="workbench-stack admin-compact-stack">
    <WorkbenchHeader compact :title="title" :description="description" />
    <el-empty v-if="!farm" description="请先选择风场" />
    <template v-else>
      <el-tabs v-if="page === 'AnalysisRegime'" v-model="regimeTab" aria-label="工况归集视图">
        <el-tab-pane label="工况分组" name="cluster" />
        <el-tab-pane label="载荷谱" name="load" />
      </el-tabs>
      <div v-if="seriesError" role="alert">
        {{ seriesError.message }} <el-button @click="refetch()">重试</el-button>
      </div>
      <ExplorationDataPicker v-model="selection" :rows="series?.samples ?? []">
        <template #actions>
          <el-button v-if="saved" size="small" @click="restore">恢复已存范围</el-button>
          <el-button size="small" @click="save">保存数据范围</el-button>
        </template>
      </ExplorationDataPicker>
      <WorkbenchPanel
        compact
        title="分析设置"
        :description="
          theme
            ? methodCategory
              ? '已选用主题预设；可携带当前数据及参数转到工具页。'
              : '已选用此主题的专属方法。'
            : '请选择方法；计算在浏览器内完成。'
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
          <el-button
            type="primary"
            class="app-primary-action"
            :disabled="!series || running"
            @click="run"
            >{{ running ? '分析中 ' + progress + '%' : '运行分析' }}</el-button
          >
          <el-button v-if="running && job" :loading="cancelling" @click="cancel"
            >取消分析</el-button
          >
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
          ><el-button
            v-if="job?.state === 'completed' && workbookEnabled"
            size="small"
            :loading="exporting"
            @click="downloadWorkbook"
            >导出表格</el-button
          ><el-button
            size="small"
            @click="series && downloadAnalysis(selection, method, parameter, result!, series)"
            >下载分析记录</el-button
          ></template
        >
        <ExplorationResult :result="result" :label="explorationMethods[method] + '结果图'" />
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
