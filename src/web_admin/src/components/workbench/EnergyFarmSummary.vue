<script setup lang="ts">
import { computed, ref } from 'vue'
import { Compass, DataLine, Lightning, Operation, WindPower } from '@element-plus/icons-vue'
import { formatMeasurement as fmt } from '../../utils/format'
import WorkbenchPanel from './WorkbenchPanel.vue'
import { summarizeControlScope, summarizeFarmDevices } from '../../domain/energyFarmOverview'
import type { EnergyDevice } from '../../domain/workbench'

const props = defineProps<{
  devices: readonly EnergyDevice[]
  controlDevices: readonly string[]
  locked: boolean
  busy: boolean
  measuredKw: number | null
  metMast: { windSpeed: number; direction: number; temperature: number }
}>()
const summary = computed(() => summarizeFarmDevices(props.devices))
const scope = computed(() => summarizeControlScope(props.devices, props.controlDevices))
const emit = defineEmits<{ save: [ids: string[], done: () => void] }>()
const opened = ref(false)
const group = ref('all')
const draft = ref<string[]>([])
const groups = computed(() => [...new Set(props.devices.map(({ group }) => group))])
const rows = computed(() =>
  props.devices.filter((unit) => group.value === 'all' || unit.group === group.value),
)
const ratedKw = computed(() => props.devices.reduce((sum, unit) => sum + unit.ratedKw, 0))
const changed = computed(
  () =>
    draft.value.length !== props.controlDevices.length ||
    draft.value.some((id) => !props.controlDevices.includes(id)),
)
const editable = computed(() => !props.locked && !props.busy)
function open() {
  draft.value = [...props.controlDevices]
  group.value = 'all'
  opened.value = true
}
function set(ids: string[], include: boolean) {
  if (!editable.value) return
  draft.value = include
    ? [...new Set([...draft.value, ...ids])]
    : draft.value.filter((id) => !ids.includes(id))
}
function save() {
  if (editable.value && changed.value)
    emit('save', [...draft.value], () => {
      opened.value = false
    })
}
const deg = computed(() => {
  const value = props.metMast.direction
  if (!Number.isFinite(value)) return '—'
  const index = Math.round((((value % 360) + 360) % 360) / 45) % 8
  return (
    ['北', '东北', '东', '东南', '南', '西南', '西', '西北'][index] + '风 · ' + fmt(value) + '°'
  )
})
const statsLabels = [
  ['最小', '最小值', 0],
  ['P25', '下四分位数', 1],
  ['P75', '上四分位数', 3],
  ['最大', '最大值', 4],
] as const
</script>

<template>
  <section class="farm-summary" aria-label="全场运行概览">
    <div class="farm-kpis">
      <WorkbenchPanel
        compact
        title="机组状态"
        body-class="farm-kpi-body"
        class="farm-kpi-card farm-engagement-card"
      >
        <template #title
          ><el-icon><WindPower /></el-icon>机组状态</template
        >
        <button
          type="button"
          class="farm-engagement-hit"
          aria-label="查看机组状态与投入"
          @click="open"
        />
        <div class="farm-leading">
          <span
            ><b class="app-metric">{{ summary.online.length }}</b
            ><span class="app-caption"> / {{ devices.length }}</span></span
          >
          <span class="app-caption">通信正常 / 全部机组</span>
        </div>
        <dl class="farm-secondary">
          <div>
            <dt class="app-caption">可控 / 已选投入</dt>
            <dd>{{ summary.ready.length }} / {{ controlDevices.length }}</dd>
          </div>
        </dl>
      </WorkbenchPanel>
      <WorkbenchPanel compact title="并网功率" body-class="farm-kpi-body" class="farm-kpi-card">
        <template #title
          ><el-icon><Lightning /></el-icon>并网功率</template
        >
        <template #actions>
          <span class="app-caption app-reading farm-rated" title="全场额定容量">
            额定 {{ fmt(ratedKw / 1000, 4) }} MW
          </span>
        </template>
        <div class="farm-leading">
          <span
            ><b class="app-metric">{{ fmt(summary.readyKw, 7) }}</b>
            <span class="app-caption">/ {{ fmt(measuredKw, 7) }} kW</span></span
          >
          <span class="app-caption">可控有功 / 并网总有功</span>
        </div>
        <dl class="farm-secondary farm-power-detail">
          <div>
            <dt class="app-caption">可控无功 / 不可控无功</dt>
            <dd>
              {{ fmt(summary.readyKvar, 5) }} / {{ fmt(summary.blockedKvar, 5) }}
              <small class="app-caption">kvar</small>
            </dd>
          </div>
        </dl>
      </WorkbenchPanel>
      <WorkbenchPanel compact title="纳入控制机组" body-class="farm-kpi-body" class="farm-kpi-card">
        <template #title
          ><el-icon><Operation /></el-icon>纳入控制机组</template
        >
        <template #actions>
          <span class="app-caption app-reading farm-rated" title="纳入控制机组总额定容量">
            {{ scope.ratedKw === null ? '额定 —' : '额定 ' + fmt(scope.ratedKw / 1000, 4) + ' MW' }}
          </span>
        </template>
        <div class="farm-leading">
          <span :title="scope.activeKw === null ? '有机组缺少实时有功读数，无法汇总' : undefined"
            ><b class="app-metric">{{ fmt(scope.activeKw, 7) }}</b>
            <small class="app-caption">kW</small></span
          >
          <span class="app-caption">实时总有功 · {{ scope.count }} 台</span>
        </div>
        <dl class="farm-secondary farm-power-detail">
          <div>
            <dt class="app-caption">实时总无功</dt>
            <dd
              :title="scope.reactiveKvar === null ? '有机组缺少实时无功读数，无法汇总' : undefined"
            >
              {{ fmt(scope.reactiveKvar, 5) }} <small class="app-caption">kvar</small>
            </dd>
          </div>
        </dl>
      </WorkbenchPanel>
      <WorkbenchPanel compact title="机舱风速" body-class="farm-kpi-body" class="farm-kpi-card">
        <template #title
          ><el-icon><DataLine /></el-icon>机舱风速</template
        >
        <div class="farm-leading">
          <span
            ><b class="app-metric">{{ fmt(summary.wind[2], 4) }}</b>
            <small class="app-caption">m/s</small></span
          >
          <span class="app-caption" title="统计有有效读数的全场机组">全场机组中位数</span>
        </div>
        <dl class="farm-secondary farm-quartiles">
          <div v-for="[key, title, i] in statsLabels" :key="key" :title="title">
            <dt class="app-caption">{{ key }}</dt>
            <dd>{{ fmt(summary.wind[i]) }}</dd>
          </div>
        </dl>
      </WorkbenchPanel>
      <WorkbenchPanel compact title="测风塔" body-class="farm-kpi-body" class="farm-kpi-card">
        <template #title
          ><el-icon><Compass /></el-icon>测风塔</template
        >
        <div class="farm-leading">
          <span
            ><b class="app-metric">{{ fmt(metMast.windSpeed, 4) }}</b>
            <small class="app-caption">m/s</small></span
          >
          <span class="app-caption">平均风速</span>
        </div>
        <dl class="farm-secondary farm-mast">
          <div>
            <dt class="app-caption">风向</dt>
            <dd>{{ deg }}</dd>
          </div>
          <div>
            <dt class="app-caption">气温</dt>
            <dd>{{ fmt(metMast.temperature) }} <small class="app-caption">°C</small></dd>
          </div>
        </dl>
      </WorkbenchPanel>
    </div>
    <el-drawer
      v-model="opened"
      title="机组状态与投入"
      size="min(100%, var(--app-drawer-width-md))"
      append-to-body
      destroy-on-close
    >
      <div class="farm-engagement-toolbar">
        <el-select v-model="group" size="small" aria-label="控制机组分组">
          <el-option label="全部分组" value="all" />
          <el-option v-for="id in groups" :key="id" :label="id" :value="id" />
        </el-select>
        <el-button
          size="small"
          :disabled="!editable || !rows.length"
          @click="
            set(
              rows.map(({ id }) => id),
              true,
            )
          "
          >选中当前组</el-button
        >
        <el-button
          size="small"
          :disabled="!editable || !rows.length"
          @click="
            set(
              rows.map(({ id }) => id),
              false,
            )
          "
          >取消当前组</el-button
        >
        <span class="app-caption">{{
          locked ? '退出全场自动投入后可更改' : '已选 ' + draft.length + ' 台'
        }}</span>
      </div>
      <el-table :data="rows" row-key="id" aria-label="机组状态明细" size="small">
        <el-table-column prop="id" label="机组" min-width="90" />
        <el-table-column prop="group" label="分组" min-width="66" />
        <el-table-column prop="model" label="型号" min-width="115" />
        <el-table-column label="额定功率" min-width="100">
          <template #default="{ row }">{{ fmt(row.ratedKw) }} kW</template>
        </el-table-column>
        <el-table-column label="通信状态" min-width="95">
          <template #default="{ row }"
            ><el-tag size="small" :type="row.communicating ? 'success' : 'info'" effect="plain">{{
              row.communicating ? '正常' : '中断'
            }}</el-tag></template
          >
        </el-table-column>
        <el-table-column label="可控状态" min-width="95">
          <template #default="{ row }"
            ><el-tag
              size="small"
              :type="row.communicating && row.ready ? 'success' : 'info'"
              effect="plain"
              >{{ row.communicating && row.ready ? '可控' : '不可控' }}</el-tag
            ></template
          >
        </el-table-column>
        <el-table-column label="投入控制" min-width="88" align="center">
          <template #default="{ row }"
            ><el-switch
              size="small"
              :aria-label="row.id + ' 投入控制'"
              :model-value="draft.includes(row.id)"
              :disabled="!editable"
              @change="set([row.id], $event === true)"
          /></template>
        </el-table-column>
      </el-table>
      <template #footer>
        <el-button size="small" :disabled="busy" @click="opened = false">取消</el-button>
        <el-button size="small" type="primary" :disabled="!changed || !editable" @click="save"
          >保存</el-button
        >
      </template>
    </el-drawer>
  </section>
</template>

<style scoped>
.farm-summary {
  container-type: inline-size;
  min-width: 0;
}
.farm-kpis {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: var(--app-space-3);
}
.farm-kpi-card {
  display: grid;
  grid-row: span 3;
  grid-template-rows: subgrid;
  row-gap: 0;
  min-width: 0;
}
.farm-kpi-card :deep(.farm-kpi-body) {
  display: grid;
  grid-row: span 2;
  grid-template-rows: subgrid;
  row-gap: 0;
}
.farm-kpi-card :deep(.app-panel-title) {
  display: flex;
  align-items: center;
  gap: var(--app-space-2);
}
.farm-kpi-card :deep(.app-panel-title .el-icon) {
  color: var(--app-text-secondary);
}
.farm-rated {
  white-space: nowrap;
}
.farm-leading {
  display: grid;
  gap: var(--app-space-1);
  align-items: baseline;
  align-content: start;
}
.farm-engagement-card {
  position: relative;
}
.farm-engagement-hit {
  position: absolute;
  inset: 0;
  outline-offset: calc(-1 * var(--app-space-1));
  border: 0;
  background: transparent;
  cursor: pointer;
}
.farm-engagement-card:has(.farm-engagement-hit:hover) {
  border-color: var(--app-action-primary);
}
.farm-engagement-toolbar {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: var(--app-space-2);
  margin-block-end: var(--app-space-3);
}
.farm-engagement-toolbar .el-select {
  width: var(--app-field-width-sm);
}
.farm-engagement-toolbar .el-button {
  margin: 0;
}
.farm-secondary {
  border-block-start: var(--app-line-thin) var(--app-border-soft);
  margin-block: var(--app-space-2) 0;
  padding-block-start: var(--app-space-2);
}
.farm-power-detail {
  display: flex;
  flex-wrap: wrap;
  gap: var(--app-space-1) var(--app-space-3);
}
.farm-mast,
.farm-quartiles {
  display: grid;
  gap: var(--app-space-1);
}
.farm-mast {
  grid-template-columns: minmax(0, 2fr) minmax(0, 1fr);
}
.farm-quartiles {
  grid-template-columns: repeat(4, minmax(0, 1fr));
}
.farm-summary dd {
  margin: 0;
  color: var(--app-text-primary);
  font-size: var(--app-font-label);
  font-weight: var(--app-font-weight-medium);
}
.farm-summary dd,
.farm-summary .app-metric,
.farm-summary .farm-leading {
  font-variant-numeric: tabular-nums;
}
@container (max-width: 59rem) {
  .farm-kpis {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}
@container (max-width: 42rem) {
  .farm-kpis {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
@container (max-width: 27rem) {
  .farm-kpis {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
