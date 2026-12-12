<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useQuery } from '@tanstack/vue-query'
import { WORKBENCH_MOCK, workbenchApi } from '../api/workbench'
import { inventoryForSite, summarizeInventory } from '../mocks/dataInventory'
import WorkbenchPanel from '../components/workbench/WorkbenchPanel.vue'
import WorkbenchStatus from '../components/workbench/WorkbenchStatus.vue'
import WorkbenchConnection from '../components/workbench/WorkbenchConnection.vue'

const props = defineProps<{ siteId?: string; seeded?: boolean }>()
const enabled = computed(() => !!(WORKBENCH_MOCK && props.siteId && props.seeded))
const snapshot = computed(() =>
  summarizeInventory(inventoryForSite(props.siteId ?? '', enabled.value)),
)
const daily = computed(() => snapshot.value.daily.slice(-7))
const maximum = computed(() => Math.max(1, ...daily.value.map(({ records }) => records)))

const search = ref('')
const kind = ref('')
const page = ref(1)
const pageSize = 10
watch([search, kind, () => props.siteId], () => (page.value = 1))
const typeOptions = computed(() => [
  ...new Map(snapshot.value.inventory.map((r) => [r.type, r.typeName])),
])
const filtered = computed(() =>
  snapshot.value.inventory.filter(
    ({ id, type, typeName }) =>
      (!kind.value || type === kind.value) &&
      (id.toLowerCase().includes(search.value.trim().toLowerCase()) ||
        typeName.includes(search.value.trim())),
  ),
)

const number = new Intl.NumberFormat('zh-CN')
const shortNumber = (value: number) =>
  value < 10000 ? number.format(value) : (value / 10000).toFixed(1).replace(/\.0$/, '') + ' 万'
const formatBytes = (bytes: number) =>
  bytes >= 1024 ** 3
    ? (bytes / 1024 ** 3).toFixed(2) + ' GiB'
    : bytes >= 1024 ** 2
      ? (bytes / 1024 ** 2).toFixed(1) + ' MiB'
      : bytes >= 1024
        ? (bytes / 1024).toFixed(1) + ' KiB'
        : bytes + ' B'
const percentage = (n: number, total: number) => (total ? (100 * n) / total : 0)
const share = (n: number, total: number) => percentage(n, total).toFixed(1) + '%'

const storageOpen = ref<string[]>([])
const { data, error, isFetching, refetch } = useQuery({
  queryKey: ['workbench', 'storage'],
  queryFn: workbenchApi.storage,
  enabled: computed(() => enabled.value && storageOpen.value.includes('storage')),
  retry: false,
})
async function refreshStorage() {
  await refetch()
}
</script>

<template>
  <div class="workbench-stack">
    <header class="asset-header">
      <h2 class="app-panel-title">数据资产</h2>
      <p class="app-body">盘点当前风场已持有的数据，查看设备覆盖、留存范围和每日新增。</p>
    </header>
    <WorkbenchConnection v-if="!WORKBENCH_MOCK" feature="数据资产" />
    <el-empty
      v-else-if="!enabled"
      :description="siteId ? '当前风场暂无已登记数据资产' : '请先在系统配置选择风场'"
      :image-size="72"
    />
    <template v-else>
      <div class="asset-summary-note app-caption">
        <el-tag type="info" effect="plain" size="small">Mock 样例</el-tag>
        <span
          >统计范围：{{ snapshot.start }} 至
          {{ snapshot.end }}。仅统计已持有记录，容量为样例估算。</span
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
        <WorkbenchPanel
          compact
          title="每日新增记录"
          description="最近 7 天按落库日汇总；容量与记录数来自同一份盘点。"
        >
          <ol class="asset-trend" aria-label="最近七天每日新增记录">
            <li
              v-for="day in daily"
              :key="day.date"
              :title="
                day.date + ' · ' + number.format(day.records) + ' 条 · ' + formatBytes(day.bytes)
              "
            >
              <div class="asset-bar-track" aria-hidden="true">
                <div
                  class="asset-bar"
                  :style="{ blockSize: percentage(day.records, maximum) + '%' }"
                >
                  <span>{{ shortNumber(day.records) }}</span>
                </div>
              </div>
              <time
                :datetime="day.date"
                :aria-label="day.date + '，' + number.format(day.records) + ' 条'"
              >
                {{ day.date.slice(5) }}
              </time>
            </li>
          </ol>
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
        <el-table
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
        <el-pagination
          v-model:current-page="page"
          class="asset-pager"
          layout="total, prev, pager, next"
          :total="filtered.length"
          :page-size="pageSize"
          :pager-count="5"
          small
        />
      </WorkbenchPanel>
      <el-collapse v-model="storageOpen" aria-label="存储运行详情">
        <el-collapse-item title="存储运行详情（Kafka / TDengine）" name="storage">
          <WorkbenchPanel compact title="消费分区" description="这是运行状态，不计入上方数据盘点。">
            <template #actions
              ><el-button size="small" :loading="isFetching" @click="refreshStorage"
                >刷新</el-button
              ></template
            >
            <el-alert
              v-if="error"
              :title="error.message"
              type="error"
              :closable="false"
              show-icon
            />
            <template v-else-if="data">
              <p class="app-caption">
                已落库 {{ number.format(data.persistedRows) }} 行 · 缓冲
                {{ number.format(data.bufferRows) }} 行 · 写入结果未知
                {{ number.format(data.writeUnknown) }} 行
              </p>
              <el-table :data="data.partitions" size="small">
                <el-table-column prop="topic" label="Kafka Topic" min-width="164" />
                <el-table-column prop="partition" label="分区" width="70" />
                <el-table-column prop="lag" label="积压" width="75" />
                <el-table-column
                  prop="lastConfirmedOffset"
                  label="最后确认 Offset"
                  min-width="118"
                />
                <el-table-column label="状态" min-width="139">
                  <template #default="{ row }">
                    <WorkbenchStatus :state="row.blockReason ? 'blocked' : 'running'" />
                    <span v-if="row.blockReason">{{ row.blockReason }}</span>
                  </template>
                </el-table-column>
              </el-table>
            </template>
            <el-skeleton v-else-if="isFetching" animated />
          </WorkbenchPanel>
        </el-collapse-item>
      </el-collapse>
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
.asset-trend {
  display: grid;
  grid-template-columns: repeat(7, minmax(0, 1fr));
  align-items: end;
  gap: var(--app-space-2);
  margin: 0;
  padding: 0;
  list-style: none;
  text-align: center;
  font-size: var(--app-font-caption);
}
.asset-bar-track {
  display: flex;
  align-items: end;
  justify-content: center;
  block-size: 12rem;
  margin-block: var(--app-space-4) var(--app-space-2);
  border-block-end: 1px solid var(--app-border);
}
.asset-bar {
  position: relative;
  inline-size: 70%;
  max-inline-size: 2.5rem;
  background: var(--el-color-primary-light-5);
  border-start-start-radius: var(--el-border-radius-base);
  border-start-end-radius: var(--el-border-radius-base);
}
.asset-trend li:last-child .asset-bar {
  background: var(--el-color-primary);
}
.asset-bar span {
  display: block;
  position: absolute;
  inset-block-end: calc(100% + var(--app-space-1));
  inset-inline-start: 50%;
  transform: translateX(-50%);
  white-space: nowrap;
}
.asset-filter {
  width: var(--app-field-width-sm);
  max-width: 100%;
}
.asset-pager {
  margin-block-start: var(--app-space-2);
}
</style>
