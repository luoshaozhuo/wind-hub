<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { WORKBENCH_MOCK } from '../api/workbench'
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
  runAnalysis,
} from '../domain/exploration'
import type { AnalysisResult, Method, Selection } from '../domain/exploration'
import type { PageId } from '../domain/workspaces'

const props = defineProps<{ page: PageId }>()
const emit = defineEmits<{ navigate: [page: PageId] }>()
const regimeTab = ref<'cluster' | 'load'>('cluster')
const selection = ref<Selection>({ device: 'WTG-01', signal: 'power', start: 0, length: 240 })
const method = ref<Method>('time')
const parameter = ref(0)
const saved = ref<{ selection: Selection; method: Method; parameter: number }>()
const result = ref<AnalysisResult>()
const error = ref('')
const category = computed(() => toolCategories.find((item) => item.id === props.page))
const methodsHere = computed(() => category.value?.methods ?? [method.value])
const theme = computed(() => analysisThemes.find(([id]) => id === props.page))
const title = computed(() => theme.value?.[1] ?? '分析工具')
const methodCategory = computed(() => categoryForMethod(method.value))
function openTool() {
  writeAnalysisSnapshot(
    { selection: { ...selection.value }, method: method.value, parameter: parameter.value },
    true,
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

saved.value = readAnalysisSnapshot()
function save() {
  saved.value = {
    selection: { ...selection.value },
    method: method.value,
    parameter: parameter.value,
  }
  writeAnalysisSnapshot(saved.value)
  ElMessage.success('当前样本范围已保存')
}
function restore() {
  if (saved.value) selection.value = { ...saved.value.selection }
}
</script>

<template>
  <AnalysisToolBoard v-if="category" :key="category.id" :category-id="category.id" />
  <div v-else class="workbench-stack admin-compact-stack">
    <WorkbenchHeader compact :title="title" :description="description" />
    <el-alert
      v-if="!WORKBENCH_MOCK"
      title="正式分析服务尚未接入"
      type="info"
      :closable="false"
      show-icon
    />
    <template v-else>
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
      <WorkbenchPanel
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
          <el-button type="primary" class="app-primary-action" @click="run">运行分析</el-button>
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
          ><el-button size="small" @click="downloadAnalysis(selection, method, parameter, result!)"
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
