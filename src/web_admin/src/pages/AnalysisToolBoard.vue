<script setup lang="ts">
import { computed, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { Plus } from '@element-plus/icons-vue'
import type { EChartsOption } from 'echarts'
import { WORKBENCH_MOCK } from '../api/workbench'
import AnalysisToolCard from '../components/workbench/AnalysisToolCard.vue'
import ExplorationDataPicker from '../components/workbench/ExplorationDataPicker.vue'
import WorkbenchChart from '../components/workbench/WorkbenchChart.vue'
import WorkbenchHeader from '../components/workbench/WorkbenchHeader.vue'
import WorkbenchPanel from '../components/workbench/WorkbenchPanel.vue'
import { readAnalysisSnapshot, writeAnalysisSnapshot } from '../domain/analysisBoard'
import { getSamples, signalUnit, toolCategories } from '../domain/exploration'
import type { AnalysisToolPage, Method, Selection } from '../domain/exploration'
import {
  baseAxisLabel,
  baseAxisLine,
  baseChartOption,
  baseSplitLine,
  waveformLine,
} from '../utils/chartTheme'

const props = defineProps<{ categoryId: AnalysisToolPage }>()
type Category = (typeof toolCategories)[number]
type Card = { id: number; category: Category; method: Method; parameter?: number; wide: boolean }
const transfer = WORKBENCH_MOCK ? readAnalysisSnapshot(true) : undefined
const saved = ref(WORKBENCH_MOCK ? readAnalysisSnapshot() : undefined)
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
      wide: false,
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
  writeAnalysisSnapshot(saved.value)
  ElMessage.success('当前样本范围已保存')
}
function restore() {
  if (saved.value) selection.value = { ...saved.value.selection }
}
const rows = computed(() => getSamples(selection.value))
const signalName = computed(() => (selection.value.signal === 'power' ? '有功功率' : '塔筒载荷'))
const preview = computed<EChartsOption>(() => ({
  ...baseChartOption(),
  grid: { left: 7, right: 12, top: 24, bottom: 8, containLabel: true },
  tooltip: { trigger: 'axis' },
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
    <el-alert
      v-if="!WORKBENCH_MOCK"
      title="正式分析服务尚未接入"
      type="info"
      :closable="false"
      show-icon
    />
    <div v-else class="workbench-stack admin-compact-stack analysis-board">
      <div class="analysis-source">
        <ExplorationDataPicker v-model="selection" range-only>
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
          <p class="app-caption">每张卡独立设置和运行，结果图可拖动右下角调整高度。</p>
        </header>
        <div class="analysis-deck">
          <AnalysisToolCard
            v-for="card in cards"
            :key="card.id"
            :class="{ 'analysis-wide': card.wide }"
            :title="card.category.label"
            :methods="card.category.methods"
            :initial-method="card.method"
            :initial-parameter="card.parameter"
            :selection="selection"
            @remove="remove(card.id)"
            @width="card.wide = $event"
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
.analysis-source,
.analysis-deck {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: var(--app-space-3);
}
.analysis-deck {
  align-items: start;
}
.analysis-source :deep(.workbench-query) {
  grid-template-columns: repeat(auto-fit, minmax(min(100%, var(--app-field-width-sm)), 1fr));
  gap: 0 var(--app-space-3);
}
.analysis-wide {
  grid-column: 1 / -1;
}
.analysis-preview-chart {
  height: var(--app-chart-height-sm);
}
.analysis-add {
  display: flex;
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
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
