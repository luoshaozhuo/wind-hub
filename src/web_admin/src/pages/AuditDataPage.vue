<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useTableViewport } from '../composables/useTableViewport'
import { WORKBENCH_MOCK } from '../api/workbench'
import { auditCategories, auditResults, useAuditPreview } from '../stores/auditPreview'
import { downloadAuditCsv } from '../utils/auditExport'
import { formatTimestamp } from '../utils/format'
import WorkbenchHeader from '../components/workbench/WorkbenchHeader.vue'
import WorkbenchPanel from '../components/workbench/WorkbenchPanel.vue'

const audit = useAuditPreview()
const query = ref('')
const category = ref('all')
const result = ref('all')
const page = ref(1)
const { tableViewport, tableHeight, pageSize } = useTableViewport(page, 15)
watch([query, category, result], () => {
  page.value = 1
})
const filtered = computed(() => {
  const term = query.value.trim().toLowerCase()
  return audit.events.filter(
    (event) =>
      (category.value === 'all' || event.category === category.value) &&
      (result.value === 'all' || event.result === result.value) &&
      [event.actor, event.action, event.target].some((text) => text.toLowerCase().includes(term)),
  )
})
const rows = computed(() =>
  filtered.value.slice((page.value - 1) * pageSize.value, page.value * pageSize.value),
)
</script>
<template>
  <div class="workbench-stack admin-compact-stack">
    <WorkbenchHeader
      compact
      title="操作审计"
      description="按操作者、操作对象和结果查询管理操作，与模块运行日志分开。"
    />
    <el-alert
      v-if="!WORKBENCH_MOCK"
      title="正式审计日志服务尚未接入"
      type="info"
      show-icon
      :closable="false"
    />
    <WorkbenchPanel
      v-else
      compact
      title="操作记录"
      description="「样例」用于展示；「本次预览」来自此标签页内发生的演示操作。时间为浏览器本地时间。"
    >
      <template #actions>
        <el-button size="small" :disabled="!filtered.length" @click="downloadAuditCsv(filtered)"
          >导出 CSV（{{ filtered.length }} 条）</el-button
        >
      </template>
      <el-form class="workbench-query" label-position="top">
        <el-form-item label="搜索"
          ><el-input v-model="query" clearable placeholder="操作者 / 操作 / 对象"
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
          <el-table-column label="时间" min-width="155"
            ><template #default="{ row }">{{
              formatTimestamp(new Date(row.at))
            }}</template></el-table-column
          >
          <el-table-column prop="actor" label="操作者" min-width="110" />
          <el-table-column prop="category" label="类别" width="70" />
          <el-table-column prop="action" label="操作" min-width="125" />
          <el-table-column prop="target" label="对象" min-width="105" />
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
          <el-table-column prop="source" label="记录来源" min-width="95" />
        </el-table>
        <el-pagination
          v-if="filtered.length > pageSize"
          class="app-fit-table-footer"
          v-model:current-page="page"
          :total="filtered.length"
          :page-size="pageSize"
          layout="prev, pager, next"
          :pager-count="5"
          small
        />
      </div>
    </WorkbenchPanel>
  </div>
</template>
