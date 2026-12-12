<script setup lang="ts">
import { computed, ref } from 'vue'
import { Compass, DataLine, Lightning, WindPower } from '@element-plus/icons-vue'
import WorkbenchPanel from './WorkbenchPanel.vue'
import { summarizeFarmDevices } from '../../domain/energyFarmOverview'
import type { FarmOverviewDevice } from '../../domain/energyFarmOverview'

const props = defineProps<{
  devices: readonly FarmOverviewDevice[]
  measuredKw: number
  metMast: { windSpeed: number; direction: number; temperature: number }
}>()
const summary = computed(() => summarizeFarmDevices(props.devices))
const detail = ref<'all' | 'online' | 'ready' | 'blocked'>()
const selected = computed({
  get: () => detail.value !== undefined,
  set: (open: boolean) => {
    if (!open) detail.value = undefined
  },
})
const scopeLabels = {
  all: '全部机组',
  online: '通信正常机组',
  ready: '可控机组',
  blocked: '不可控机组',
}
const detailRows = computed(() =>
  detail.value === undefined || detail.value === 'all'
    ? props.devices
    : summary.value[detail.value],
)
const number = new Intl.NumberFormat('zh-CN', { maximumFractionDigits: 1 })
const fmt = (value?: number) =>
  value !== undefined && Number.isFinite(value) ? number.format(value) : '—'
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
const boxStyle = computed(() => {
  const [min, low, middle, high, max] = summary.value.wind
  const pos = (value?: number) =>
    value === undefined || min === undefined || max === undefined || max === min
      ? 50
      : ((value - min) / (max - min)) * 100
  return {
    '--wind-low': pos(low) + '%',
    '--wind-high': pos(high) + '%',
    '--wind-middle': pos(middle) + '%',
  }
})
</script>

<template>
  <section class="farm-summary" aria-label="全场运行概览">
    <div class="farm-kpis">
      <WorkbenchPanel compact title="机组状态" class="farm-kpi-card">
        <template #title
          ><el-icon><WindPower /></el-icon>机组状态</template
        >
        <div class="farm-leading">
          <span>
            <el-button link aria-label="查看通信正常机组" @click="detail = 'online'">
              <span class="app-metric">{{ summary.online.length }}</span>
            </el-button>
            <span class="app-caption"> / </span>
            <el-button link aria-label="查看全部机组" @click="detail = 'all'">
              <span class="app-metric">{{ devices.length }}</span>
            </el-button>
          </span>
          <span class="app-caption">通信正常 / 全部机组</span>
        </div>
        <div class="farm-status-list">
          <el-button
            link
            type="success"
            aria-label="查看可控机组"
            title="通信正常且远程就绪；P / Q 授权另计"
            @click="detail = 'ready'"
          >
            可控 <strong>{{ summary.ready.length }}</strong>
          </el-button>
          <el-button
            link
            type="warning"
            aria-label="查看不可控机组"
            title="通信正常但当前不可控的机组"
            @click="detail = 'blocked'"
          >
            不可控 <strong>{{ summary.blocked.length }}</strong>
          </el-button>
        </div>
      </WorkbenchPanel>
      <WorkbenchPanel compact title="功率分布" class="farm-kpi-card">
        <template #title
          ><el-icon><Lightning /></el-icon>功率分布</template
        >
        <div class="farm-leading">
          <span
            ><b class="app-metric">{{ fmt(summary.readyKw) }}</b>
            <span class="app-caption">/ {{ fmt(measuredKw) }} kW</span></span
          >
          <span class="app-caption">可控有功 / 并网总有功</span>
        </div>
        <dl class="farm-secondary">
          <div>
            <dt class="app-caption">可控无功 / 不可控无功</dt>
            <dd>
              {{ fmt(summary.readyKvar) }} / {{ fmt(summary.blockedKvar) }}
              <small class="app-caption">kvar</small>
            </dd>
          </div>
        </dl>
      </WorkbenchPanel>
      <WorkbenchPanel compact title="机舱平均风速" class="farm-kpi-card">
        <template #title
          ><el-icon><DataLine /></el-icon>机舱平均风速</template
        >
        <div class="farm-leading">
          <span
            ><b class="app-metric">{{ fmt(summary.wind[2]) }}</b>
            <small class="app-caption">m/s</small></span
          >
          <span class="app-caption">中位数</span>
        </div>
        <div
          v-if="summary.wind[2] !== undefined"
          class="farm-wind-spread"
          :style="boxStyle"
          aria-hidden="true"
        >
          <span /><i />
        </div>
        <dl class="farm-quartiles">
          <div v-for="[key, title, i] in statsLabels" :key="key" :title="title">
            <dt class="app-caption">{{ key }}</dt>
            <dd>{{ fmt(summary.wind[i]) }}</dd>
          </div>
        </dl>
      </WorkbenchPanel>
      <WorkbenchPanel compact title="测风塔" class="farm-kpi-card">
        <template #title
          ><el-icon><Compass /></el-icon>测风塔</template
        >
        <div class="farm-leading">
          <span
            ><b class="app-metric">{{ fmt(metMast.windSpeed) }}</b>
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
      v-model="selected"
      :title="detail ? scopeLabels[detail] : '机组状态'"
      size="min(100%, var(--app-drawer-width-sm))"
      append-to-body
      destroy-on-close
    >
      <el-table
        :data="detailRows"
        aria-label="机组状态明细"
        size="small"
        empty-text="无符合条件的机组"
      >
        <el-table-column prop="id" label="机组" min-width="92" />
        <el-table-column prop="group" label="分组" min-width="86" />
        <el-table-column label="通信 / 能力" min-width="130">
          <template #default="{ row }">
            <el-tag
              :type="!row.communicating ? 'info' : row.ready ? 'success' : 'warning'"
              effect="plain"
            >
              {{ !row.communicating ? '通信中断' : row.ready ? '可控' : '在线不可控' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="P / Q 授权" min-width="114">
          <template #default="{ row }">{{
            row.communicating
              ? (row.authorized.P ? '开' : '关') + ' / ' + (row.authorized.Q ? '开' : '关')
              : '—'
          }}</template>
        </el-table-column>
        <el-table-column label="状态说明" min-width="144">
          <template #default="{ row }">{{
            row.reason || (row.communicating && row.ready ? '运行正常' : '—')
          }}</template>
        </el-table-column>
      </el-table>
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
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: var(--app-space-3);
}
.farm-kpi-card {
  min-width: 0;
}
.farm-kpi-card :deep(.app-panel-title) {
  display: flex;
  align-items: center;
  gap: var(--app-space-2);
}
.farm-kpi-card :deep(.app-panel-title .el-icon) {
  color: var(--app-text-secondary);
}
.farm-leading {
  display: grid;
  gap: var(--app-space-1);
  align-items: baseline;
}
.farm-leading .el-button {
  padding: 0;
  vertical-align: baseline;
}
.farm-leading .el-button:hover .app-metric {
  color: var(--app-action-primary);
}
.farm-status-list,
.farm-secondary {
  border-block-start: 1px solid var(--app-border-soft);
  margin-block: var(--app-space-2) 0;
  padding-block-start: var(--app-space-2);
}
.farm-status-list {
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: var(--app-space-1) var(--app-space-3);
}
.farm-status-list .el-button {
  margin: 0;
  padding: 0;
}
.farm-status-list strong {
  margin-inline-start: var(--app-space-1);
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
  margin: var(--app-space-1) 0 0;
}
.farm-summary dd {
  margin: 0;
  color: var(--app-text-primary);
  font-size: var(--app-font-label);
  font-weight: var(--app-font-weight-medium);
}
.farm-summary dd,
.farm-summary .app-metric {
  font-variant-numeric: tabular-nums;
}
.farm-wind-spread {
  position: relative;
  margin-block: var(--app-space-3) var(--app-space-2);
  border-block-start: 1px solid var(--app-border);
  height: var(--app-space-1);
}
.farm-wind-spread span,
.farm-wind-spread i {
  position: absolute;
  background: var(--app-action-primary);
}
.farm-wind-spread span {
  inset-inline-start: var(--wind-low);
  inset-inline-end: calc(100% - var(--wind-high));
  inset-block-start: calc(-1 * var(--app-space-1) / 2);
  height: var(--app-space-1);
  border-radius: var(--app-radius-pill);
  background: var(--el-color-primary-light-5);
}
.farm-wind-spread i {
  inset-inline-start: var(--wind-middle);
  inset-block-start: calc(-1 * var(--app-space-1));
  width: var(--app-accent-height);
  height: calc(2 * var(--app-space-1));
}
@container (max-width: 53rem) {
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
