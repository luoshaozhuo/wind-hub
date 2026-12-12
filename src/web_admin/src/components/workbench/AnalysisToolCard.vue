<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { Delete } from '@element-plus/icons-vue'
import WorkbenchPanel from './WorkbenchPanel.vue'
import ExplorationResult from './ExplorationResult.vue'
import {
  analysisDefaults,
  downloadAnalysis,
  parameterLabels,
  parameterOptionsFor,
} from '../../domain/analysisBoard'
import { explorationMethods, runAnalysis } from '../../domain/exploration'
import type { AnalysisResult, Method, Selection } from '../../domain/exploration'

const props = defineProps<{
  title: string
  methods: readonly Method[]
  initialMethod: Method
  initialParameter?: number
  selection: Selection
}>()
defineEmits<{ remove: []; width: [wide: boolean] }>()
const width = ref('half')
const method = ref(props.initialMethod)
const parameter = ref(props.initialParameter ?? analysisDefaults[method.value] ?? 0)
const options = computed(() => parameterOptionsFor(method.value))
const result = ref<AnalysisResult>()
const error = ref('')
const widths = [
  { label: '半宽', value: 'half' },
  { label: '通栏', value: 'full' },
]
watch(
  method,
  (value) => {
    parameter.value = analysisDefaults[value] ?? 0
  },
  { flush: 'sync' },
)
watch(
  [() => props.selection, method, parameter],
  () => {
    result.value = undefined
    error.value = ''
  },
  { deep: true, flush: 'sync' },
)
function run() {
  try {
    result.value = runAnalysis({ ...props.selection }, method.value, parameter.value)
    error.value = ''
  } catch (cause) {
    result.value = undefined
    error.value = cause instanceof Error ? cause.message : '该数据无法分析。'
  }
}
function download() {
  if (result.value) downloadAnalysis(props.selection, method.value, parameter.value, result.value)
}
</script>
<template>
  <WorkbenchPanel compact :title="title">
    <template #actions>
      <el-segmented
        v-model="width"
        size="small"
        :options="widths"
        :aria-label="title + '宽度'"
        @change="$emit('width', $event === 'full')"
      />
      <el-button
        type="danger"
        text
        circle
        :icon="Delete"
        size="small"
        :aria-label="'移除' + title"
        @click="$emit('remove')"
      />
    </template>
    <div class="workbench-stack">
      <el-form label-position="top" @submit.prevent="run">
        <div class="workbench-query tool-form">
          <el-form-item label="方法">
            <el-select v-model="method" :aria-label="title + '方法'">
              <el-option
                v-for="id in methods"
                :key="id"
                :value="id"
                :label="explorationMethods[id]"
              />
            </el-select>
          </el-form-item>
          <el-form-item v-if="options.length" :label="parameterLabels[method]">
            <el-select v-model="parameter" :aria-label="parameterLabels[method]">
              <el-option
                v-for="option in options"
                :key="option"
                :value="option"
                :label="String(option)"
              />
            </el-select>
          </el-form-item>
        </div>
        <div class="tool-actions">
          <el-button type="primary" class="app-primary-action" size="small" native-type="submit"
            >运行分析</el-button
          >
          <el-button v-if="result" size="small" @click="download">下载分析记录</el-button>
        </div>
      </el-form>
      <el-alert v-if="error" :title="error" type="warning" :closable="false" show-icon />
      <ExplorationResult
        v-if="result"
        :result="result"
        :label="explorationMethods[method] + '结果图'"
        resizable
      />
    </div>
  </WorkbenchPanel>
</template>
<style scoped>
.tool-form {
  grid-template-columns: repeat(auto-fit, minmax(min(100%, var(--app-field-width-sm)), 1fr));
  gap: 0 var(--app-space-2);
}
.tool-actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--app-space-2);
}
.tool-actions .el-button + .el-button {
  margin-left: 0;
}
</style>
