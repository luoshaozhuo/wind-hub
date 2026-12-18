<script setup lang="ts">
import TablePager from '../../components/workbench/TablePager.vue'
import { useTableViewport } from '../../composables/useTableViewport'

import { computed, ref, watch } from 'vue'
import { useConfigStore } from '../../stores/config'
import { pointsOfTable } from '../../domain/points'
import { rawPointDetails, protocolAccess, stringValue } from '../../domain/projectPointDetails'
import { unitSymbol } from '../../domain/devices'
import { useViewport } from '../../composables/useViewport'

type Selection = { kind: 'model' | 'table'; id: string }
const selected = defineModel<Selection | null>({ required: true })
const store = useConfigStore()
const { isMobile } = useViewport()
const model = computed(() =>
  selected.value?.kind === 'model'
    ? store.deviceModels.find((m) => m.id === selected.value?.id)
    : undefined,
)
const table = computed(() =>
  selected.value?.kind === 'table'
    ? store.pointTables.find((t) => t.id === selected.value?.id)
    : undefined,
)
const protocol = computed(() => {
  let current = table.value
  const seen = new Set<string>()
  while (current && !seen.has(current.id)) {
    seen.add(current.id)
    if (current.protocol !== 'generic') return current.protocol
    const parent = current.extends
    current = store.pointTables.find((t) => t.id === parent)
  }
  return ''
})
const page = ref(1)
const { tableViewport, tableHeight, pageSize, capacity } = useTableViewport(page, 20)
function unit(value: unknown) {
  const code = stringValue(value)
  return code && code !== 'none' ? unitSymbol(store, code) || code : '—'
}
const rows = computed(() =>
  table.value
    ? pointsOfTable(store, table.value.id).map((point) => {
        const raw = rawPointDetails(store.rawPointTables, table.value!.id, point.point_id)
        return {
          id: point.point_id,
          rawType: stringValue(raw.raw_dtype ?? raw.data_type) || '—',
          rawUnit: unit(raw.raw_unit),
          businessPoint: stringValue(raw.business_point_id ?? raw.business_point_name) || '—',
          businessUnit: unit(raw.business_unit),
          access: protocolAccess(protocol.value, raw.address ?? point.address),
        }
      })
    : [],
)
const paged = computed(() =>
  rows.value.slice((page.value - 1) * pageSize.value, page.value * pageSize.value),
)
watch(selected, () => {
  page.value = 1
})
watch(
  () => rows.value.length,
  (count) => {
    page.value = Math.min(page.value, Math.max(1, Math.ceil(count / pageSize.value)))
  },
)
const title = computed(() =>
  selected.value?.kind === 'model'
    ? '设备型号 · ' + (model.value?.model || selected.value.id)
    : '点表 · ' + (selected.value?.id ?? ''),
)
</script>

<template>
  <el-drawer
    :model-value="Boolean(selected)"
    :title="title"
    :size="
      isMobile
        ? '100%'
        : selected?.kind === 'table'
          ? 'var(--app-drawer-width-md)'
          : 'var(--app-drawer-width-sm)'
    "
    @update:model-value="
      (open: boolean) => {
        if (!open) selected = null
      }
    "
  >
    <el-descriptions v-if="model" :column="1" size="small" border>
      <el-descriptions-item label="型号 ID">{{ model.id }}</el-descriptions-item>
      <el-descriptions-item label="型号">{{ model.model || '—' }}</el-descriptions-item>
      <el-descriptions-item label="厂商">{{ model.manufacturer || '—' }}</el-descriptions-item>
      <el-descriptions-item label="设备类型">{{
        store.deviceTypes.find((t) => t.id === model?.device_type)?.name || model.device_type || '—'
      }}</el-descriptions-item>
      <el-descriptions-item label="协议">{{ model.protocol.toUpperCase() }}</el-descriptions-item>
      <el-descriptions-item label="绑定点表">{{ model.point_table || '—' }}</el-descriptions-item>
      <el-descriptions-item label="默认端口">{{
        typeof model.connection_defaults.port === 'number' ? model.connection_defaults.port : '—'
      }}</el-descriptions-item>
    </el-descriptions>
    <template v-else-if="table">
      <div class="point-summary app-actions">
        <span class="app-panel-title">协议类型</span>
        <el-tag type="info" effect="plain" size="small">{{
          protocol.toUpperCase() || '未配置'
        }}</el-tag>
        <span class="app-caption">{{ rows.length }} 个测点</span>
      </div>
      <p class="app-caption">
        读写标志表示配置中的协议用途，不授予写入权限。未提供的单位以「—」显示。
      </p>
      <div ref="tableViewport" class="app-fit-table">
        <el-table
          :height="tableHeight"
          :data="paged"
          size="small"
          row-key="id"
          empty-text="该点表没有已配置测点"
        >
          <el-table-column label="Point ID" prop="id" min-width="140" />
          <el-table-column label="原始类型" prop="rawType" min-width="86" />
          <el-table-column label="原始单位" prop="rawUnit" min-width="84" />
          <el-table-column label="业务点" prop="businessPoint" min-width="135" />
          <el-table-column label="业务单位" prop="businessUnit" min-width="84" />
          <el-table-column label="读写标志" min-width="138">
            <template #default="{ row }">
              <el-tag :type="row.access.tone" size="small">{{ row.access.label }}</el-tag>
              <div class="app-caption">{{ row.access.description }}</div>
            </template>
          </el-table-column>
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
    <el-empty v-else description="暂无此对象的配置定义" :image-size="60" />
  </el-drawer>
</template>
<style scoped>
.point-summary {
  flex-wrap: wrap;
}
</style>
