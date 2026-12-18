<script setup lang="ts">
import { useElementSize } from '@vueuse/core'
import { useQuery } from '@tanstack/vue-query'
import { readAll } from '../api/pages'
import TablePager from '../components/workbench/TablePager.vue'
import { computed, ref, watch } from 'vue'
import { useTableViewport } from '../composables/useTableViewport'
import { auditCategories, auditResults } from '../domain/admin'
import { exportAudit } from '../api/audit'
import { onBeforeUnmount } from 'vue'
import { feedback } from '../composables/feedback'
import { ElMessageBox } from 'element-plus'
import { formatTimestamp } from '../utils/format'
import WorkbenchHeader from '../components/workbench/WorkbenchHeader.vue'
import WorkbenchPanel from '../components/workbench/WorkbenchPanel.vue'
import type { AuditEvent } from '../domain/admin'

const request = useQuery({
  queryKey: ['admin', 'audit'],
  queryFn: ({ signal }) => readAll<AuditEvent>('audit', signal),
  refetchInterval: 1000,
  retry: false,
  gcTime: 0,
})
const events = computed(() => request.data.value ?? [])
const query = ref('')
const category = ref('all')
const result = ref('all')
const page = ref(1)
const period = ref<[Date, Date]>()
const selectedId = ref('')
const selected = computed(() => events.value.find((event) => event.id === selectedId.value))
const detail = computed({
  get: () => !!selected.value,
  set: (open: boolean) => {
    if (!open) selectedId.value = ''
  },
})
const { tableViewport, tableHeight, capacity, pageSize } = useTableViewport(page, 15)
const { width: tableWidth } = useElementSize(tableViewport)
const compactTime = computed(() => tableWidth.value < 585)
const fullColumns = computed(() => tableWidth.value >= 925)
watch([query, category, result, period], () => {
  page.value = 1
})
const filtered = computed(() => {
  const term = query.value.trim().toLowerCase()
  return events.value.filter(
    (event) =>
      (!period.value ||
        (Date.parse(event.at) >= period.value[0].getTime() &&
          Date.parse(event.at) <= period.value[1].getTime())) &&
      (category.value === 'all' || event.category === category.value) &&
      (result.value === 'all' || event.result === result.value) &&
      [event.actor, event.action, event.target].some((text) => text.toLowerCase().includes(term)),
  )
})
const rows = computed(() =>
  filtered.value.slice((page.value - 1) * pageSize.value, page.value * pageSize.value),
)
const exporting = ref(false)
const controller = new AbortController()
onBeforeUnmount(() => controller.abort())
async function download() {
  if (exporting.value || !filtered.value.length) return
  const rows = filtered.value
  exporting.value = true
  try {
    const range = period.value?.map((t) => t.toLocaleString()).join(' 至 ') ?? '全部时间'
    const label = [
      range,
      category.value === 'all' ? '全部类别' : category.value,
      result.value === 'all' ? '全部结果' : result.value,
      query.value.trim() || '全部关键词',
    ].join(' · ')
    if (
      !(await ElMessageBox.confirm(label + '，共 ' + rows.length + ' 条。', '导出操作审计', {
        confirmButtonText: '导出 CSV',
        cancelButtonText: '取消',
      }).then(
        () => true,
        () => false,
      ))
    )
      return
    if (controller.signal.aborted) return
    if (
      rows.length !== filtered.value.length ||
      rows.some((row, i) => row.id !== filtered.value[i]?.id)
    )
      throw Error('筛选结果已变化，请重新核对。')
    await exportAudit(rows, controller.signal)
  } catch (e) {
    if (!controller.signal.aborted) feedback.error(e instanceof Error ? e.message : '导出失败。')
  } finally {
    exporting.value = false
  }
}
</script>
<template>
  <div class="workbench-stack admin-compact-stack">
    <WorkbenchHeader
      compact
      title="操作审计"
      description="按操作者、操作对象和结果查询管理操作，与模块运行日志分开。"
    />
    <el-skeleton v-if="request.isLoading.value" animated />
    <el-result
      v-else-if="request.isError.value"
      icon="error"
      title="加载失败"
      :sub-title="request.error.value?.message"
    >
      <template #extra><el-button @click="request.refetch()">重试</el-button></template>
    </el-result>
    <WorkbenchPanel v-else compact title="操作记录" description="时间为浏览器本地时间。">
      <template #actions>
        <el-button size="small" :disabled="!filtered.length" :loading="exporting" @click="download"
          >导出筛选结果 CSV（{{ filtered.length }} 条）</el-button
        >
      </template>
      <el-form class="workbench-query" label-position="top">
        <el-form-item label="搜索"
          ><el-input v-model="query" clearable placeholder="操作者 / 操作 / 对象"
        /></el-form-item>
        <el-form-item label="时间范围（本地时间）"
          ><el-date-picker
            v-model="period"
            type="datetimerange"
            start-placeholder="开始时间"
            end-placeholder="结束时间"
        /></el-form-item>
        <el-form-item label="类别"
          ><el-select v-model="category" aria-label="审计类别">
            <el-option label="全部" value="all" /><el-option
              v-for="value in auditCategories"
              :key="value"
              :label="value"
              :value="value"
            /> </el-select
        ></el-form-item>
        <el-form-item label="结果"
          ><el-select v-model="result" aria-label="审计结果">
            <el-option label="全部" value="all" /><el-option
              v-for="value in auditResults"
              :key="value"
              :label="value"
              :value="value"
            /> </el-select
        ></el-form-item>
      </el-form>
      <div ref="tableViewport" class="app-fit-table">
        <el-table
          :height="tableHeight"
          show-overflow-tooltip
          :data="rows"
          empty-text="没有符合条件的记录"
          size="small"
          aria-label="审计记录"
        >
          <el-table-column v-if="!compactTime" label="时间" min-width="155"
            ><template #default="{ row }">{{
              formatTimestamp(new Date(row.at))
            }}</template></el-table-column
          >
          <el-table-column v-if="tableWidth >= 430" prop="actor" label="操作者" min-width="110" />
          <el-table-column v-if="fullColumns" prop="category" label="类别" width="70" />
          <el-table-column prop="action" label="操作" min-width="125"
            ><template #default="{ row }"
              ><div>{{ row.action }}</div>
              <div class="app-caption" v-if="compactTime">
                {{ formatTimestamp(new Date(row.at)) }}
              </div></template
            ></el-table-column
          >
          <el-table-column v-if="fullColumns" prop="target" label="对象" min-width="105" />
          <el-table-column label="结果" width="95"
            ><template #default="{ row }">
              <el-tag
                :type="
                  row.result === '成功' ? 'success' : row.result === '失败' ? 'danger' : 'warning'
                "
                effect="plain"
                >{{ row.result }}</el-tag
              >
            </template></el-table-column
          >
          <el-table-column v-if="fullColumns" prop="source" label="记录来源" min-width="95" />
          <el-table-column label="详情" width="76"
            ><template #default="{ row }"
              ><el-button
                link
                type="primary"
                :aria-label="'查看记录 ' + row.id"
                @click="selectedId = row.id"
                >查看</el-button
              ></template
            ></el-table-column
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
    <el-drawer v-model="detail" title="操作明细" size="min(460px,100vw)" append-to-body>
      <el-descriptions class="audit-detail" label-width="6.5rem" v-if="selected" :column="1" border>
        <el-descriptions-item label="事件标识">{{ selected.id }}</el-descriptions-item>
        <el-descriptions-item label="时间">{{
          formatTimestamp(new Date(selected.at))
        }}</el-descriptions-item>
        <el-descriptions-item label="操作人">{{ selected.actor }}</el-descriptions-item>
        <el-descriptions-item label="对象">{{ selected.target }}</el-descriptions-item>
        <el-descriptions-item label="操作">{{ selected.action }}</el-descriptions-item>
        <el-descriptions-item label="影响范围">{{
          selected.scope || '未提供'
        }}</el-descriptions-item>
        <el-descriptions-item label="结果">{{ selected.result }}</el-descriptions-item>
        <el-descriptions-item label="来源">{{ selected.source }}</el-descriptions-item>
      </el-descriptions>
    </el-drawer>
  </div>
</template>
