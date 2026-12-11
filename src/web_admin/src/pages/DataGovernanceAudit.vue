<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { WORKBENCH_MOCK } from '../api/workbench'
import WorkbenchHeader from '../components/workbench/WorkbenchHeader.vue'
import WorkbenchPanel from '../components/workbench/WorkbenchPanel.vue'
import { dataAuditViews, filterDataAudit } from '../domain/dataAudit'
import type { DataAuditView } from '../domain/dataAudit'
import { auditResults, dataAuditScopes, useAuditPreview } from '../stores/auditPreview'
import type { DataAuditScope } from '../stores/auditPreview'
import { formatTimestamp } from '../utils/format'

const audit = useAuditPreview()
const view = ref<DataAuditView>('访问')
const scope = ref<DataAuditScope | 'all'>('all')
const outcome = ref('all')
const query = ref('')
const page = ref(1)
const selectedId = ref('')
const size = 15
const matches = computed(() =>
  filterDataAudit(audit.events, {
    view: view.value,
    scope: scope.value,
    result: outcome.value,
    query: query.value,
  }),
)
const rows = computed(() => matches.value.slice((page.value - 1) * size, page.value * size))
const selected = computed(() => audit.events.find((row) => row.id === selectedId.value))
const drawer = computed({
  get: () => Boolean(selected.value),
  set: (open) => {
    if (!open) selectedId.value = ''
  },
})
const time = (at: string) => formatTimestamp(new Date(at))
watch([view, scope, outcome, query], () => {
  page.value = 1
})
watch(
  () => matches.value.length,
  (count) => {
    page.value = Math.min(page.value, Math.max(1, Math.ceil(count / size)))
  },
)
</script>

<template>
  <div class="workbench-stack">
    <WorkbenchHeader
      title="数据审计"
      description="查询数据治理各视图及配置文件操作，不包含账号操作或模块运行日志。"
    />
    <el-alert
      v-if="!WORKBENCH_MOCK"
      title="正式数据审计服务尚未接入"
      type="info"
      show-icon
      :closable="false"
    />
    <WorkbenchPanel
      v-else
      compact
      title="审计记录"
      description="时间按浏览器本地时区显示。样例与当前预览记录分别标记，不记录配置正文或数据内容。"
    >
      <div class="workbench-stack">
        <el-segmented v-model="view" :options="dataAuditViews.slice()" aria-label="记录类型" />
        <el-form class="workbench-query" label-position="top">
          <el-form-item label="搜索">
            <el-input
              v-model="query"
              aria-label="搜索数据审计"
              clearable
              placeholder="编号 / 操作者 / 操作 / 对象"
            />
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
        <el-table
          :data="rows"
          size="small"
          row-key="id"
          empty-text="没有符合条件的记录"
          aria-label="数据审计记录"
        >
          <el-table-column label="时间" min-width="155">
            <template #default="{ row }">{{ time(row.at) }}</template>
          </el-table-column>
          <el-table-column prop="actor" label="操作者" min-width="100" />
          <el-table-column prop="scope" label="范围" width="85" />
          <el-table-column v-if="view === 'all'" prop="kind" label="分类" width="65" />
          <el-table-column prop="action" label="操作" min-width="125" />
          <el-table-column prop="target" label="对象" min-width="120" show-overflow-tooltip />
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
          <el-table-column prop="source" label="记录来源" width="90" />
          <el-table-column label="详情" width="70">
            <template #default="{ row }">
              <el-button link type="primary" @click="selectedId = row.id">查看</el-button>
            </template>
          </el-table-column>
        </el-table>
        <el-pagination
          v-if="matches.length > size"
          v-model:current-page="page"
          :total="matches.length"
          :page-size="size"
          layout="prev, pager, next"
          :pager-count="5"
          small
        />
      </div>
    </WorkbenchPanel>
    <el-drawer v-model="drawer" title="操作追溯" size="min(30rem, 100vw)" append-to-body>
      <el-descriptions v-if="selected" :column="1" border size="small">
        <el-descriptions-item label="事件编号">{{ selected.id }}</el-descriptions-item>
        <el-descriptions-item label="时间">{{ time(selected.at) }}</el-descriptions-item>
        <el-descriptions-item label="操作者">{{ selected.actor }}</el-descriptions-item>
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
