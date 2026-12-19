<script setup lang="ts">
import { useQuery } from '@tanstack/vue-query'
import { resource } from '../api/resource'
import TablePager from '../components/workbench/TablePager.vue'
import { useTableViewport } from '../composables/useTableViewport'

import { computed, ref, watch } from 'vue'
import type { EChartsOption } from 'echarts'
import WorkbenchChart from '../components/workbench/WorkbenchChart.vue'
import { baseAxisLabel, baseAxisLine, baseChartOption, baseSplitLine } from '../utils/chartTheme'
import type { summarizeInventory } from '../domain/dataInventory'
import WorkbenchPanel from '../components/workbench/WorkbenchPanel.vue'

const props = defineProps<{ siteId?: string }>()
const request = useQuery({
  queryKey: computed(() => ['inventory', props.siteId]),
  enabled: computed(() => !!props.siteId),
  queryFn: ({ signal }) =>
    resource<ReturnType<typeof summarizeInventory>>(
      `assets?farm_id=${encodeURIComponent(props.siteId ?? '')}`,
      undefined,
      signal,
    ),
  retry: false,
})
const snapshot = request.data
const daily = computed(() => snapshot.value?.daily.slice(-7) ?? [])
const dailyChart = computed<EChartsOption>(() => ({
  ...baseChartOption(),
  grid: { left: 12, right: 12, top: 24, bottom: 18, containLabel: true },
  xAxis: {
    type: 'category',
    data: daily.value.map(({ date }) => date.slice(5)),
    axisLabel: baseAxisLabel(),
    axisLine: baseAxisLine(),
  },
  yAxis: { type: 'value', axisLabel: baseAxisLabel(), splitLine: baseSplitLine() },
  series: [
    {
      name: '新增记录',
      type: 'bar',
      data: daily.value.map(({ records }) => records),
      barMaxWidth: 36,
    },
  ],
}))

const search = ref('')
const kind = ref('')
const page = ref(1)
const { tableViewport, tableHeight, pageSize, capacity } = useTableViewport(page, 20)
watch([search, kind, () => props.siteId], () => (page.value = 1))
const typeOptions = computed(() => [
  ...new Map((snapshot.value?.inventory ?? []).map((r) => [r.type, r.typeName])),
])
const filtered = computed(() =>
  (snapshot.value?.inventory ?? []).filter(
    ({ id, type, typeName }) =>
      (!kind.value || type === kind.value) &&
      (id.toLowerCase().includes(search.value.trim().toLowerCase()) ||
        typeName.includes(search.value.trim())),
  ),
)

const number = new Intl.NumberFormat('zh-CN')
const formatBytes = (bytes: number | null) =>
  bytes === null
    ? '未提供'
    : bytes >= 1024 ** 3
      ? (bytes / 1024 ** 3).toFixed(2) + ' GiB'
      : bytes >= 1024 ** 2
        ? (bytes / 1024 ** 2).toFixed(1) + ' MiB'
        : bytes >= 1024
          ? (bytes / 1024).toFixed(1) + ' KiB'
          : bytes + ' B'
const percentage = (n: number, total: number) => (total ? (100 * n) / total : 0)
const share = (n: number, total: number) => percentage(n, total).toFixed(1) + '%'
</script>

<template>
  <div class="workbench-stack">
    <header class="asset-header">
      <h2 class="app-panel-title">数据资产</h2>
      <p class="app-body">盘点当前风场已持有的数据，查看设备覆盖、留存范围和每日新增。</p>
    </header>
    <el-skeleton v-if="request.isLoading.value" animated />
    <el-result v-else-if="request.isError.value" icon="error" title="资产加载失败"
      ><template #extra><el-button @click="request.refetch()">重试</el-button></template></el-result
    >
    <el-empty
      v-else-if="!snapshot?.inventory.length"
      :description="siteId ? '当前风场暂无已登记数据资产' : '请先在基本配置选择风场'"
      :image-size="72"
    />
    <template v-else>
      <div class="asset-summary-note app-caption">
        <span
          >统计范围：{{ snapshot.start }} 至 {{ snapshot.end }}。{{
            snapshot.totals.bytes == null
              ? '按 UTC 采样日统计有效点值，存储服务未提供占用字节数。'
              : '容量为估算值。'
          }}</span
        >
      </div>
      <div class="asset-metrics" aria-label="数据资产汇总">
        <el-card shadow="never"
          ><el-statistic title="总容量" :value="formatBytes(snapshot.totals.bytes)"
        /></el-card>
        <el-card shadow="never"
          ><el-statistic title="累计记录" :value="snapshot.totals.records"
        /></el-card>
        <el-card shadow="never">
          <el-statistic title="最新日新增记录" :value="snapshot.latest.records" />
          <div class="app-caption">
            {{ snapshot.end }} · {{ formatBytes(snapshot.latest.bytes) }}
          </div>
        </el-card>
        <el-card shadow="never">
          <el-statistic title="有留存数据的设备" :value="snapshot.assetDevices" />
          <div class="app-caption">
            {{ snapshot.deviceTypes.length }} 种设备 · {{ snapshot.inventory.length }} 台已配置
          </div>
        </el-card>
      </div>

      <div class="asset-overview">
        <WorkbenchPanel compact title="每日新增记录" description="最近 7 天按采样日汇总。">
          <WorkbenchChart
            :option="dailyChart"
            label="最近七天每日新增记录"
            class="asset-inventory-chart"
          />
        </WorkbenchPanel>
        <div class="asset-shares">
          <WorkbenchPanel compact title="数据类型占比" description="按各数据层留存记录数。">
            <div v-for="item in snapshot.dataTypes" :key="item.label" class="asset-share-item">
              <div class="asset-share-label app-caption">
                <span>{{ item.label }} · {{ number.format(item.records) }} 条</span>
                <b>{{ share(item.records, snapshot.totals.records) }}</b>
              </div>
              <el-progress
                :percentage="percentage(item.records, snapshot.totals.records)"
                :show-text="false"
                :stroke-width="5"
              />
            </div>
          </WorkbenchPanel>
          <WorkbenchPanel compact title="设备类型占比" description="按已有留存数据的设备台数。">
            <div v-for="item in snapshot.deviceTypes" :key="item.label" class="asset-share-item">
              <div class="asset-share-label app-caption">
                <span>{{ item.label }} · {{ number.format(item.count) }} 台</span>
                <b>{{ share(item.count, snapshot.assetDevices) }}</b>
              </div>
              <el-progress
                :percentage="percentage(item.count, snapshot.assetDevices)"
                :show-text="false"
                :stroke-width="5"
              />
            </div>
          </WorkbenchPanel>
        </div>
      </div>
      <WorkbenchPanel
        compact
        title="设备数据清单"
        description="起止日期为已有记录覆盖期；字段数按设备的唯一测点计。各层已持有记录分别计数。"
      >
        <template #actions>
          <el-input
            v-model="search"
            class="asset-filter"
            clearable
            aria-label="搜索设备资产"
            placeholder="搜索设备编号或类型"
          />
          <el-select
            v-model="kind"
            class="asset-filter"
            clearable
            aria-label="按设备类型筛选"
            placeholder="全部设备类型"
          >
            <el-option
              v-for="[type, label] in typeOptions"
              :key="type"
              :label="label"
              :value="type"
            />
          </el-select>
        </template>
        <div ref="tableViewport" class="app-fit-table">
          <el-table
            :height="tableHeight"
            :data="filtered.slice((page - 1) * pageSize, page * pageSize)"
            size="small"
            row-key="id"
            empty-text="没有符合条件的设备"
          >
            <el-table-column prop="id" label="设备编号" min-width="104" />
            <el-table-column prop="typeName" label="设备类型" min-width="115" />
            <el-table-column label="开始日期" min-width="105"
              ><template #default="{ row }">{{ row.start ?? '—' }}</template></el-table-column
            >
            <el-table-column label="结束日期" min-width="105"
              ><template #default="{ row }">{{ row.end ?? '—' }}</template></el-table-column
            >
            <el-table-column label="记录数" min-width="89" align="right"
              ><template #default="{ row }">{{
                number.format(row.records)
              }}</template></el-table-column
            >
            <el-table-column label="字段数" width="76" align="right"
              ><template #default="{ row }">{{
                number.format(row.fields)
              }}</template></el-table-column
            >
            <el-table-column label="容量" min-width="94" align="right"
              ><template #default="{ row }">{{ formatBytes(row.bytes) }}</template></el-table-column
            >
          </el-table>
          <TablePager
            automatic
            v-model:capacity="capacity"
            v-model:current-page="page"
            :page-size="pageSize"
            :total="filtered.length"
          />
        </div>
      </WorkbenchPanel>
    </template>
  </div>
</template>

<style scoped>
.asset-header h1,
.asset-header p {
  margin: 0;
}
.asset-header p {
  margin-block-start: var(--app-space-1);
}
.asset-summary-note {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--app-space-2);
}
.asset-metrics,
.asset-overview,
.asset-shares {
  display: grid;
  gap: var(--app-card-gap);
  min-width: 0;
}
.asset-metrics {
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 12rem), 1fr));
}
.asset-overview {
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 24rem), 1fr));
}
.asset-overview > .el-card {
  align-self: stretch;
}
.asset-shares {
  grid-template-columns: minmax(0, 1fr);
}
.asset-share-item + .asset-share-item {
  margin-block-start: var(--app-space-2);
}
.asset-share-label {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: var(--app-space-2);
  margin-block-end: var(--app-space-1);
}
.asset-inventory-chart {
  height: var(--app-chart-height-md);
}
.asset-filter {
  width: var(--app-field-width-sm);
  max-width: 100%;
}
</style>
