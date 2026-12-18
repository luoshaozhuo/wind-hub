<script setup lang="ts">
import { useElementSize } from '@vueuse/core'
import { useQuery } from '@tanstack/vue-query'
import { resource } from '../api/resource'
import TablePager from '../components/workbench/TablePager.vue'
import { computed, ref, watch } from 'vue'
import { useTableViewport } from '../composables/useTableViewport'
import WorkbenchPanel from '../components/workbench/WorkbenchPanel.vue'
import { auditActorType, dataAuditViews, filterDataAudit } from '../domain/dataAudit'
import type { DataAuditView } from '../domain/dataAudit'
import { auditResults, dataAuditActors, dataAuditScopes } from '../domain/admin'
import type { DataAuditActor, DataAuditScope } from '../domain/admin'
import { formatTimestamp } from '../utils/format'
import type { AuditEvent } from '../domain/admin'

const request = useQuery({
  queryKey: ['admin', 'audit'],
  queryFn: ({ signal }) => resource<AuditEvent[]>('admin/audit', undefined, signal),
  refetchInterval: 5000,
  retry: false,
  gcTime: 0,
})
const events = computed(() => request.data.value ?? [])
const view = ref<DataAuditView>('all')
const actorType = ref<DataAuditActor | 'all'>('all')
const scope = ref<DataAuditScope | 'all'>('all')
const outcome = ref('all')
const query = ref('')
const page = ref(1)
const selectedId = ref('')
const { tableViewport, tableHeight, capacity, pageSize: size } = useTableViewport(page, 15)
const { width: tableWidth } = useElementSize(tableViewport)
const compactTime = computed(() => tableWidth.value < 585)
const fullColumns = computed(() => tableWidth.value >= 1010)
const matches = computed(() =>
  filterDataAudit(events.value, {
    view: view.value,
    actorType: actorType.value,
    scope: scope.value,
    result: outcome.value,
    query: query.value,
  }),
)
const rows = computed(() =>
  matches.value.slice((page.value - 1) * size.value, page.value * size.value),
)
const selected = computed(() => events.value.find((row) => row.id === selectedId.value))
const drawer = computed({
  get: () => Boolean(selected.value),
  set: (open) => {
    if (!open) selectedId.value = ''
  },
})
const time = (at: string) => formatTimestamp(new Date(at))
watch([view, actorType, scope, outcome, query], () => {
  page.value = 1
})
watch(
  () => matches.value.length,
  (count) => {
    page.value = Math.min(page.value, Math.max(1, Math.ceil(count / size.value)))
  },
)
</script>

<template>
  <div class="workbench-stack admin-compact-stack">
    <el-skeleton v-if="request.isLoading.value" animated />
    <el-result
      v-else-if="request.isError.value"
      icon="error"
      title="加载失败"
      :sub-title="request.error.value?.message"
    >
      <template #extra><el-button @click="request.refetch()">重试</el-button></template>
    </el-result>
    <WorkbenchPanel
      v-else
      compact
      title="数据审计"
      description="仅记录手工或外部应用的数据访问、下载和修改。时间为浏览器本地时间。"
    >
      <div class="workbench-stack">
        <el-form class="workbench-query" label-position="top">
          <el-form-item label="搜索">
            <el-input
              v-model="query"
              aria-label="搜索数据审计"
              clearable
              placeholder="编号 / 操作者 / 操作 / 对象"
            />
          </el-form-item>
          <el-form-item label="记录类型">
            <el-select v-model="view" aria-label="记录类型">
              <el-option
                v-for="item in dataAuditViews"
                :key="item.value"
                :label="item.label"
                :value="item.value"
              />
            </el-select>
          </el-form-item>
          <el-form-item label="访问方式">
            <el-select v-model="actorType" aria-label="访问方式">
              <el-option label="全部" value="all" />
              <el-option v-for="item in dataAuditActors" :key="item" :label="item" :value="item" />
            </el-select>
          </el-form-item>
          <el-form-item label="范围">
            <el-select v-model="scope" aria-label="数据审计范围">
              <el-option label="全部" value="all" />
              <el-option v-for="item in dataAuditScopes" :key="item" :label="item" :value="item" />
            </el-select>
          </el-form-item>
          <el-form-item label="结果">
            <el-select v-model="outcome" aria-label="数据审计结果">
              <el-option label="全部" value="all" />
              <el-option v-for="item in auditResults" :key="item" :label="item" :value="item" />
            </el-select>
          </el-form-item>
        </el-form>
        <div ref="tableViewport" class="app-fit-table">
          <el-table
            :height="tableHeight"
            show-overflow-tooltip
            :data="rows"
            size="small"
            row-key="id"
            empty-text="没有符合条件的记录"
            aria-label="数据审计记录"
          >
            <el-table-column v-if="!compactTime" label="时间" min-width="155">
              <template #default="{ row }">{{ time(row.at) }}</template>
            </el-table-column>
            <el-table-column v-if="tableWidth >= 430" prop="actor" label="操作者" min-width="100" />
            <el-table-column v-if="fullColumns" prop="scope" label="范围" width="85" />
            <el-table-column v-if="fullColumns" prop="kind" label="类型" width="65" />
            <el-table-column v-if="fullColumns" label="访问方式" width="85">
              <template #default="{ row }">{{ auditActorType(row) }}</template>
            </el-table-column>
            <el-table-column prop="action" label="操作" min-width="125"
              ><template #default="{ row }"
                ><div>{{ row.action }}</div>
                <div class="app-caption" v-if="compactTime">{{ time(row.at) }}</div></template
              ></el-table-column
            >
            <el-table-column
              v-if="fullColumns"
              prop="target"
              label="对象"
              min-width="120"
              show-overflow-tooltip
            />
            <el-table-column label="结果" width="90">
              <template #default="{ row }">
                <el-tag
                  :type="
                    row.result === '成功' ? 'success' : row.result === '失败' ? 'danger' : 'warning'
                  "
                  effect="plain"
                  >{{ row.result }}</el-tag
                >
              </template>
            </el-table-column>
            <el-table-column v-if="fullColumns" prop="source" label="记录来源" width="90" />
            <el-table-column label="详情" width="70">
              <template #default="{ row }">
                <el-button link type="primary" @click="selectedId = row.id">查看</el-button>
              </template>
            </el-table-column>
          </el-table>
          <TablePager
            automatic
            v-model:capacity="capacity"
            v-model:current-page="page"
            :page-size="size"
            :total="matches.length"
          />
        </div>
      </div>
    </WorkbenchPanel>
    <el-drawer v-model="drawer" title="数据审计详情" size="min(30rem, 100vw)" append-to-body>
      <el-descriptions
        class="audit-detail"
        label-width="6.5rem"
        v-if="selected"
        :column="1"
        border
        size="small"
      >
        <el-descriptions-item label="事件编号">{{ selected.id }}</el-descriptions-item>
        <el-descriptions-item label="时间">{{ time(selected.at) }}</el-descriptions-item>
        <el-descriptions-item label="操作者">{{ selected.actor }}</el-descriptions-item>
        <el-descriptions-item label="访问方式">{{ auditActorType(selected) }}</el-descriptions-item>
        <el-descriptions-item label="范围">{{ selected.scope }}</el-descriptions-item>
        <el-descriptions-item label="分类">{{ selected.kind }}</el-descriptions-item>
        <el-descriptions-item label="操作">{{ selected.action }}</el-descriptions-item>
        <el-descriptions-item label="对象">{{ selected.target }}</el-descriptions-item>
        <el-descriptions-item label="结果">{{ selected.result }}</el-descriptions-item>
        <el-descriptions-item label="记录来源">{{ selected.source }}</el-descriptions-item>
      </el-descriptions>
    </el-drawer>
  </div>
</template>
