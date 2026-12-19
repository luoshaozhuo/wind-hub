<script setup lang="ts">
import { useAnalysisSeries } from '../composables/useAnalysisSeries'
import { computed, ref } from 'vue'
import { feedback } from '../composables/feedback'

import { Plus } from '@element-plus/icons-vue'
import type { EChartsOption } from 'echarts'
import AnalysisToolCard from '../components/workbench/AnalysisToolCard.vue'
import ExplorationDataPicker from '../components/workbench/ExplorationDataPicker.vue'
import WorkbenchChart from '../components/workbench/WorkbenchChart.vue'
import WorkbenchHeader from '../components/workbench/WorkbenchHeader.vue'
import WorkbenchPanel from '../components/workbench/WorkbenchPanel.vue'
import { readAnalysisSnapshot, writeAnalysisSnapshot } from '../domain/analysisBoard'
import { signalUnit, toolCategories } from '../domain/exploration'
import type { AnalysisToolPage, Method, Selection } from '../domain/exploration'
import {
  baseAxisLabel,
  baseAxisLine,
  baseChartOption,
  baseSplitLine,
  waveformLine,
} from '../utils/chartTheme'

const props = defineProps<{ farm: string; categoryId: AnalysisToolPage }>()
type Category = (typeof toolCategories)[number]
type Card = { id: number; category: Category; method: Method; parameter?: number }
const transfer = readAnalysisSnapshot(true, props.farm)
const saved = ref(readAnalysisSnapshot(false, props.farm))
const selection = ref<Selection>(
  transfer?.selection ?? { device: 'WTG-01', signal: 'power', start: 0, length: 240 },
)
const cards = ref<Card[]>([])
let nextCardId = 0
function add(categoryId: AnalysisToolPage, method?: Method, parameter?: number) {
  const category = toolCategories.find((item) => item.id === categoryId)
  if (category)
    cards.value.push({
      id: ++nextCardId,
      category,
      method: method && category.methods.some((m) => m === method) ? method : category.methods[0],
      parameter,
    })
}
add(props.categoryId, transfer?.method, transfer?.parameter)
function remove(id: number) {
  cards.value = cards.value.filter((card) => card.id !== id)
}
function save() {
  saved.value = {
    selection: { ...selection.value },
    method: cards.value[0]?.method ?? 'time',
    parameter: cards.value[0]?.parameter ?? 0,
  }
  writeAnalysisSnapshot(saved.value, false, props.farm)
  feedback.success('当前样本范围已保存')
}
function restore() {
  if (saved.value) selection.value = { ...saved.value.selection }
}
const { data: series, error: seriesError, refetch } = useAnalysisSeries(props.farm, selection)
const rows = computed(() => series.value?.samples ?? [])
const signalName = computed(() => (selection.value.signal === 'power' ? '有功功率' : '塔筒载荷'))
const preview = computed<EChartsOption>(() => ({
  ...baseChartOption(),
  grid: { left: 7, right: 12, top: 24, bottom: 8, containLabel: true },
  xAxis: {
    type: 'value',
    name: 's',
    min: 'dataMin',
    max: 'dataMax',
    splitNumber: 4,
    axisLabel: baseAxisLabel(),
    axisLine: baseAxisLine(),
  },
  yAxis: {
    type: 'value',
    name: signalUnit(selection.value.signal),
    scale: true,
    splitNumber: 3,
    axisLabel: baseAxisLabel(),
    splitLine: baseSplitLine(),
  },
  series: [
    {
      ...waveformLine,
      name: signalName.value,
      showSymbol: false,
      data: rows.value.map((row) => [row.time, row[selection.value.signal]]),
    },
  ],
}))
</script>
<template>
  <section class="workbench-stack admin-compact-stack">
    <WorkbenchHeader
      compact
      title="分析工具"
      description="选定一份样本，同时运行多个工具。改变范围后，需重新运行各卡。"
    />
    <el-empty v-if="!farm" description="请先选择风场" />
    <div v-else class="workbench-stack admin-compact-stack analysis-board">
      <div class="analysis-source">
        <div v-if="seriesError" role="alert">
          {{ seriesError.message }} <el-button @click="refetch()">重试</el-button>
        </div>
        <ExplorationDataPicker v-model="selection" :rows="series?.samples ?? []" range-only>
          <template #actions>
            <el-button size="small" @click="save">保存范围</el-button>
            <el-button v-if="saved" size="small" @click="restore">恢复</el-button>
          </template>
        </ExplorationDataPicker>
        <WorkbenchPanel
          compact
          title="数据预览"
          :description="selection.device + ' · ' + signalName + ' · ' + rows.length + ' 点'"
        >
          <WorkbenchChart
            :option="preview"
            :label="signalName + '样本预览'"
            class="analysis-preview-chart"
          />
        </WorkbenchPanel>
      </div>
      <section class="workbench-stack admin-compact-stack" aria-label="工具卡">
        <header>
          <h2 class="app-section-title">工具卡</h2>
          <p class="app-caption">拖动卡片右下角，自由调整宽高。</p>
        </header>
        <div class="analysis-deck">
          <AnalysisToolCard
            :farm="farm"
            v-for="card in cards"
            :key="card.id"
            :title="card.category.label"
            :methods="card.category.methods"
            :initial-method="card.method"
            :initial-parameter="card.parameter"
            :selection="selection"
            :series="series"
            @remove="remove(card.id)"
          />
          <el-dropdown
            trigger="click"
            placement="bottom-start"
            class="analysis-add"
            @command="add($event)"
          >
            <el-button :icon="Plus" plain>添加工具</el-button>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item
                  v-for="item in toolCategories"
                  :key="item.id"
                  :command="item.id"
                  >{{ item.label }}</el-dropdown-item
                >
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </section>
    </div>
  </section>
</template>
<style scoped>
.analysis-board {
  container-type: inline-size;
}
.analysis-source {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: var(--app-space-3);
}
.analysis-deck {
  --analysis-card-width: 100%;
  display: flex;
  flex-wrap: wrap;
  align-items: flex-start;
  gap: var(--app-space-3);
}
.analysis-source :deep(.workbench-query) {
  grid-template-columns: repeat(auto-fit, minmax(min(100%, var(--app-field-width-sm)), 1fr));
  gap: 0 var(--app-space-3);
}
.analysis-preview-chart {
  height: var(--app-chart-height-sm);
}
.analysis-add {
  display: flex;
  width: var(--analysis-card-width);
  min-width: 0;
}
.analysis-add .el-button {
  width: 100%;
  min-height: var(--app-control-width-short);
  border-style: dashed;
}
@container (min-width:43rem) {
  .analysis-source {
    grid-template-columns: minmax(0, 2fr) minmax(0, 3fr);
  }
  .analysis-deck {
    --analysis-card-width: calc((100% - var(--app-space-3)) / 2);
  }
}
</style>
