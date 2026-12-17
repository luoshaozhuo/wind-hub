<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useTableViewport } from '../composables/useTableViewport'
import {
  applyTableView,
  facetOptions,
  tableHeaderMinWidth,
  type TableFilters,
  type TableSort,
} from '../domain/tableControls'
import { graphFieldTitle } from './catalog'
import { valueText } from './database'
import type { CatalogView } from './compatibleCatalog'
const props = defineProps<{
  views: CatalogView[]
  referenceStatus?: '' | 'loading' | 'unavailable'
}>()
const selected = ref('')
const query = ref('')
const page = ref(1)
const filters = ref<TableFilters>({})
const sort = ref<TableSort>()
const { tableViewport, tableHeight, pageSize: size } = useTableViewport(page, 12)
const active = computed(() => props.views.find((v) => v.key === selected.value) ?? props.views[0])
const table = computed(() =>
  active.value?.key === 'used_iec104_type' ? 'meta_iec104_type' : (active.value?.key ?? ''),
)
const searchRows = computed(() => {
  const term = query.value.trim().toLowerCase()
  return (active.value?.rows ?? []).filter(
    (r) =>
      !term ||
      (active.value?.fields ?? []).some((key) => valueText(r[key]).toLowerCase().includes(term)),
  )
})
const display = (row: CatalogView['rows'][number], key: string) =>
  key === 'enabled' && row[key] !== undefined
    ? Number(row[key]) === 1
      ? '启用'
      : '停用'
    : valueText(row[key])
const matches = computed(() => applyTableView(searchRows.value, display, filters.value, sort.value))
const facets = computed(() =>
  Object.fromEntries(
    (active.value?.fields ?? []).map((key) => [
      key,
      facetOptions((active.value?.rows ?? []).map((row) => display(row, key))),
    ]),
  ),
)
function changeFilter(next: TableFilters) {
  filters.value = { ...filters.value, ...next }
  page.value = 1
}
function changeSort(next: TableSort) {
  sort.value = next
  page.value = 1
}
const slice = computed(() =>
  matches.value.slice((page.value - 1) * size.value, page.value * size.value),
)
watch(
  () => active.value?.key,
  () => {
    filters.value = {}
    sort.value = undefined
  },
)
watch([() => active.value?.key, query], () => {
  page.value = 1
})
watch(
  () => matches.value.length,
  (length) => {
    page.value = Math.min(page.value, Math.max(1, Math.ceil(length / size.value)))
  },
)
const source = computed(
  () =>
    ({
      current: '当前 DB · 只读',
      release: '内置字典 · 只读',
      observed: '当前配置引用 · 只读',
      unavailable: '当前视图未读取',
    })[active.value?.source ?? 'unavailable'],
)
</script>

<template>
  <div class="compatible-catalog">
    <div class="catalog-toolbar">
      <el-select
        v-if="views.length > 1"
        v-model="selected"
        :placeholder="active?.title"
        aria-label="字典分类"
      >
        <el-option v-for="v in views" :key="v.key" :label="v.title" :value="v.key" />
      </el-select>
      <el-input v-model="query" aria-label="搜索当前字典" placeholder="搜索" clearable />
      <el-tag effect="plain" type="info">{{ source }}</el-tag>
    </div>
    <div ref="tableViewport" class="app-fit-table">
      <el-table
        :height="tableHeight"
        v-loading="referenceStatus === 'loading' && active?.source === 'unavailable'"
        :key="active?.key"
        :data="slice"
        @filter-change="changeFilter"
        @sort-change="changeSort"
        :empty-text="
          active?.source === 'unavailable'
            ? referenceStatus === 'unavailable'
              ? '内置字典暂不可用'
              : '兼容视图未读取到这张表'
            : query
              ? '没有匹配记录'
              : '没有记录'
        "
      >
        <el-table-column
          v-for="key in active?.fields ?? []"
          :key="key"
          :label="graphFieldTitle(table, key)"
          :prop="key"
          :column-key="key"
          :filters="facets[key]"
          sortable="custom"
          :min-width="
            tableHeaderMinWidth(
              graphFieldTitle(table, key),
              key === 'description' ? 200 : key === 'name' ? 180 : key === 'code' ? 86 : 108,
              2,
            )
          "
          show-overflow-tooltip
        >
          <template #default="{ row }">{{ display(row, key) || '—' }}</template>
        </el-table-column>
      </el-table>
      <div v-if="active?.source !== 'unavailable'" class="catalog-foot app-fit-table-footer">
        <span aria-live="polite">共 {{ matches.length }} 条</span>
        <el-pagination
          v-if="matches.length > size"
          v-model:current-page="page"
          :page-size="size"
          :total="matches.length"
          layout="prev, pager, next"
        />
      </div>
    </div>
  </div>
</template>

<style scoped>
.catalog-toolbar,
.catalog-foot {
  display: flex;
  align-items: center;
  gap: 0.6rem;
  flex-wrap: wrap;
}
.catalog-toolbar {
  margin-bottom: 0.65rem;
}
.catalog-toolbar .el-select,
.catalog-toolbar .el-input {
  width: min(220px, 100%);
}
.catalog-foot {
  min-height: 36px;
  padding-top: 0.35rem;
}
</style>
