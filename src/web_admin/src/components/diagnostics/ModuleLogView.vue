<script setup lang="ts">
import ConfigurationHint from '../workbench/ConfigurationHint.vue'
import TablePager from '../../components/workbench/TablePager.vue'
import { useTableViewport } from '../../composables/useTableViewport'

import { computed, onBeforeUnmount, ref } from 'vue'
import { useQuery } from '@tanstack/vue-query'
import { overviewApi } from '../../api/workbench'
import { deployment } from '../../api/deployment'

const props = defineProps<{ siteId: string }>()
const farm = props.siteId
const hostId = ref('')
const unitId = ref('')
const start = ref<Date | null>(new Date(Date.now() - 86400000))
const end = ref<Date | null>(null)
const level = ref('')
const keyword = ref('')
const inventory = useQuery({
  queryKey: ['diagnostics', props.siteId, 'archive-inventory'],
  queryFn: ({ signal }) => deployment(farm, signal),
  retry: false,
  refetchOnWindowFocus: false,
  refetchOnReconnect: false,
})
const observed = inventory.data
const units = computed(
  () =>
    observed.value?.units.filter(
      (unit) => (!hostId.value || unit.hostId === hostId.value) && unit.runtime !== 'not-installed',
    ) ?? [],
)
const rows = ref<Awaited<ReturnType<typeof overviewApi.historicalLogs>> | null>(null)
const page = ref(1)
const { tableViewport, tableHeight, pageSize, capacity } = useTableViewport(page, 20)
const pageRows = computed(() =>
  rows.value?.slice((page.value - 1) * pageSize.value, page.value * pageSize.value),
)
const error = ref('')
const busy = ref(false)
let request: AbortController | undefined

onBeforeUnmount(() => request?.abort())
function changeHost() {
  unitId.value = ''
}
function reset() {
  changeHost()
  hostId.value = ''
  level.value = ''
  keyword.value = ''
  start.value = new Date(Date.now() - 86400000)
  end.value = null
  rows.value = null
  error.value = ''
  page.value = 1
}
async function search() {
  if (busy.value) return
  rows.value = null
  page.value = 1
  error.value = ''
  if (start.value && end.value && start.value.getTime() > end.value.getTime()) {
    error.value = '开始时间不能晚于结束时间。'
    return
  }
  const own = new AbortController()
  request = own
  busy.value = true
  try {
    rows.value = await overviewApi.historicalLogs(
      {
        host: hostId.value,
        unit: unitId.value,
        start: start.value ? new Date(start.value).toISOString() : '',
        end: end.value ? new Date(end.value).toISOString() : new Date().toISOString(),
        level: level.value,
        keyword: keyword.value.trim(),
      },
      own.signal,
      farm,
    )
  } catch {
    if (!own.signal.aborted) error.value = '历史日志查询失败，请重试。'
  } finally {
    if (request === own) request = undefined
    busy.value = false
  }
}
const timestamp = new Intl.DateTimeFormat('zh-CN', {
  dateStyle: 'short',
  timeStyle: 'medium',
  hour12: false,
})
</script>

<template>
  <el-card shadow="never">
    <template #header>
      <h2 class="app-panel-title">历史日志查询</h2>
      <p class="app-caption">按浏览器本地时间查询当前风场的日志，不实时更新。</p>
    </template>
    <el-alert
      v-if="inventory.isError.value"
      type="warning"
      title="无法读取模块实例筛选项。"
      :closable="false"
    />
    <ConfigurationHint
      v-if="
        inventory.isSuccess.value &&
        observed &&
        !observed.units.some((unit) => unit.runtime !== 'not-installed')
      "
      message="当前风场尚无已部署的应用，仍可按时间查询历史日志。"
      to="deployment"
    />
    <el-form label-position="top" class="module-filters" :disabled="busy" @submit.prevent="search">
      <el-form-item label="开始时间">
        <el-date-picker v-model="start" type="datetime" placeholder="不限" class="app-full-width" />
      </el-form-item>
      <el-form-item label="结束时间">
        <el-date-picker
          v-model="end"
          type="datetime"
          placeholder="截至查询时"
          class="app-full-width"
        />
      </el-form-item>
      <el-form-item label="宿主机">
        <el-select
          v-model="hostId"
          class="app-full-width"
          :loading="inventory.isPending.value"
          @change="changeHost"
        >
          <el-option label="全部宿主机" value="" />
          <el-option
            v-for="host in observed?.hosts"
            :key="host.id"
            :label="host.id + ' · ' + host.address"
            :value="host.id"
          />
        </el-select>
      </el-form-item>
      <el-form-item label="模块实例">
        <el-select v-model="unitId" class="app-full-width">
          <el-option label="全部模块" value="" />
          <el-option
            v-for="unit in units"
            :key="unit.id"
            :label="unit.hostname + ' · ' + unit.hostId"
            :value="unit.id"
          />
        </el-select>
      </el-form-item>
      <el-form-item label="级别">
        <el-select v-model="level" class="app-full-width">
          <el-option label="全部级别" value="" />
          <el-option
            v-for="option in ['INFO', 'WARN', 'ERROR']"
            :key="option"
            :label="option"
            :value="option"
          />
        </el-select>
      </el-form-item>
      <el-form-item label="关键词">
        <el-input v-model="keyword" clearable placeholder="搜索日志消息" />
      </el-form-item>
      <div class="module-actions app-actions">
        <el-button @click="reset">重置</el-button>
        <el-button native-type="submit" type="primary" class="app-primary-action" :loading="busy"
          >查询</el-button
        >
      </div>
    </el-form>
    <el-alert v-if="error" :title="error" type="warning" :closable="false" />
    <el-skeleton v-else-if="busy" :rows="3" animated />
    <el-empty v-else-if="rows === null" description="设置筛选条件后，点击查询" :image-size="60" />
    <template v-else>
      <p class="app-caption" role="status">查询结果 · {{ rows.length }} 条</p>
      <div ref="tableViewport" class="app-fit-table">
        <el-table
          :height="tableHeight"
          :data="pageRows"
          row-key="id"
          size="small"
          empty-text="没有符合条件的历史日志"
        >
          <el-table-column label="时间" min-width="150">
            <template #default="{ row }">
              <time :datetime="row.time">{{ timestamp.format(new Date(row.time)) }}</time>
            </template>
          </el-table-column>
          <el-table-column label="宿主机" prop="host" min-width="100" />
          <el-table-column label="模块实例" prop="module" min-width="125" />
          <el-table-column label="级别" width="76">
            <template #default="{ row }">
              <el-tag
                :type="row.level === 'ERROR' ? 'danger' : row.level === 'WARN' ? 'warning' : 'info'"
                size="small"
              >
                {{ row.level }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="消息" prop="message" min-width="180" />
        </el-table>
        <TablePager
          automatic
          v-model:capacity="capacity"
          v-model:current-page="page"
          :page-size="pageSize"
          :total="rows.length"
        />
      </div>
    </template>
  </el-card>
</template>

<style scoped>
.module-filters {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  column-gap: var(--app-space-3);
}
.module-actions {
  grid-column: 1/-1;
  justify-content: flex-end;
  margin-bottom: var(--app-space-3);
}
.app-caption {
  margin: var(--app-space-1) 0 0;
}
.module-filters :deep(.el-date-editor) {
  width: 100%;
}
@media (max-width: 1199px) {
  .module-filters {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
@media (max-width: 600px) {
  .module-filters {
    grid-template-columns: 1fr;
  }
}
</style>
