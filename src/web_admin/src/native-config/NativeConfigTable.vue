<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import WorkbenchPanel from '../components/workbench/WorkbenchPanel.vue'
import serviceDefaults from './defaults.json'
import NativeConfigFields from './NativeConfigFields.vue'
import { configTables, fieldTitles, readonlyTables, childTables, type Table } from './catalog'
import {
  editConfig,
  getOptions,
  getTable,
  related,
  valueText,
  type Column,
  type Input,
  type Row,
} from './database'
import { nativeDraft, nativeFarm, persistNative } from './store'
const props = defineProps<{ tables: readonly Table[] }>()
const choices = computed(() =>
  props.tables.filter(
    (t) => !t.startsWith('serv_energy_manager') || nativeDraft.value?.version === '2.1.0',
  ),
)
const selected = ref<Table>()
const table = computed(() =>
  selected.value && choices.value.includes(selected.value) ? selected.value : choices.value[0]!,
)
const data = ref<Row[]>([]),
  cols = ref<Column[]>([]),
  total = ref(0),
  page = ref(1),
  search = ref('')
const error = ref(''),
  busy = ref(false),
  loading = ref(false),
  opened = ref(false)
const current = ref<Input>(),
  form = ref<Input>({}),
  extra = ref<Input>({}),
  baseUnit = ref<Input>({}),
  options = ref<Record<string, string[]>>({})
const children = ref<Awaited<ReturnType<typeof related>>>()
const editingCols = ref<Column[]>([]),
  editingTable = ref<Table>(),
  editingVersion = ref<typeof nativeDraft.value>()
const scope = ref(false),
  conflict = ref('')
const needsFarm = computed(() => scope.value && !nativeFarm.value)
const titles = computed(() => {
  const first = cols.value.filter(
    (c) =>
      c.key ||
      [
        'name',
        'protocol',
        'target_type',
        'hostname',
        'dtype',
        'unit',
        'raw_unit',
        'business_point_name',
        'symbol',
        'quantity',
        'device_id',
        'enabled',
        'delivery_mode',
        'data_level',
        'description',
      ].includes(c.name),
  )
  return (first.length ? first : cols.value).slice(0, 8)
})
const defaults: Partial<Record<Table, Input>> = serviceDefaults
const newQuantity = computed(() => editingTable.value === 'meta_quantity' && !current.value)
const unitFields: Column[] = [
  { name: 'symbol', required: true, type: 'TEXT', defaultSql: null, key: 0 },
  { name: 'scale_to_base', required: true, type: 'REAL', defaultSql: null, key: 0 },
  { name: 'offset_to_base', required: true, type: 'REAL', defaultSql: null, key: 0 },
]
watch(table, () => {
  page.value = 1
  search.value = ''
  opened.value = false
})
watch(
  [nativeDraft, table, nativeFarm, search, page],
  async ([draft, t, f, s, p], _, onCleanup) => {
    let active = true
    onCleanup(() => {
      active = false
    })
    if (!draft || !t) return
    loading.value = true
    error.value = ''
    try {
      const result = await getTable(draft, t, f, s, p)
      if (active) {
        cols.value = result.columns
        data.value = result.data
        total.value = result.total
        scope.value = result.scoped
      }
    } catch (cause) {
      if (active) error.value = cause instanceof Error ? cause.message : String(cause)
    } finally {
      if (active) loading.value = false
    }
  },
  { immediate: true },
)
const getInput = (input: Row) =>
  Object.fromEntries(
    Object.entries(input).map(([key, v]) => [key, v === null ? null : valueText(v)]),
  )
function start(row?: Row) {
  if (!nativeDraft.value || loading.value || needsFarm.value) return
  current.value = row ? getInput(row) : undefined
  form.value = row
    ? getInput(row)
    : Object.fromEntries(
        cols.value.map((c) => [
          c.name,
          c.name === 'farm_id'
            ? nativeFarm.value
            : c.name === 'configuration_id'
              ? 'configuration'
              : c.name === 'scale'
                ? '1'
                : c.name === 'offset'
                  ? '0'
                  : (defaults[table.value]?.[c.name] ?? ''),
        ]),
      )
  extra.value = {}
  baseUnit.value = { scale_to_base: '1', offset_to_base: '0' }
  children.value = undefined
  options.value = {}
  conflict.value = ''
  editingCols.value = cols.value
  editingTable.value = table.value
  editingVersion.value = nativeDraft.value
  opened.value = true
}
watch(
  [opened, editingTable, () => form.value['protocol'], () => form.value['target_type']],
  async ([open, t], _, onCleanup) => {
    const draft = editingVersion.value
    if (!open || !t || !draft) return
    let active = true
    onCleanup(() => {
      active = false
    })
    const columns = editingCols.value
    try {
      const child = await related(draft, t, form.value, Boolean(current.value))
      if (!active) return
      children.value = child
      extra.value = child?.previous
        ? getInput(child.previous)
        : Object.fromEntries((child?.columns ?? []).map((x) => [x.name, '']))
      const refs = [...columns, ...(child?.columns ?? [])].flatMap((c) =>
        c.reference ? [c.reference] : [],
      )
      const next = await getOptions(draft, refs, nativeFarm.value)
      if (active) options.value = next
    } catch (e) {
      if (active) conflict.value = e instanceof Error ? e.message : String(e)
    }
  },
)
async function save() {
  const draft = editingVersion.value,
    t = editingTable.value
  if (!draft || !t || busy.value) return
  busy.value = true
  try {
    const next = await editConfig(draft, {
      table: t,
      input: form.value,
      current: current.value,
      child: children.value ? extra.value : undefined,
      baseUnit: newQuantity.value ? baseUnit.value : undefined,
    })
    await persistNative(next, draft.hash)
    opened.value = false
    ElMessage.success('已写入原生 SQLite 草稿')
  } catch (error) {
    conflict.value = error instanceof Error ? error.message : String(error)
  } finally {
    busy.value = false
  }
}
async function remove(row: Row) {
  const draft = nativeDraft.value,
    t = table.value
  if (!draft || busy.value || loading.value) return
  try {
    await ElMessageBox.confirm(
      '将从当前原生草稿删除这条记录。仍被引用的记录不会删除。',
      '删除配置记录',
      { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' },
    )
    const input = getInput(row)
    await persistNative(
      await editConfig(draft, { table: t, input, current: input, remove: true }),
      draft.hash,
    )
    ElMessage.success('已删除')
  } catch (error) {
    if (error !== 'cancel' && error !== 'close')
      ElMessage.error(error instanceof Error ? error.message : String(error))
  }
}
</script>
<template>
  <WorkbenchPanel v-if="table" compact :title="configTables[table]">
    <template #actions>
      <el-tag v-if="readonlyTables.has(table)" effect="plain" type="info">系统只读</el-tag>
      <el-button v-else type="primary" :disabled="loading || needsFarm || !!error" @click="start()"
        >新增</el-button
      >
    </template>
    <div class="native-toolbar">
      <el-select
        v-if="choices.length > 1"
        v-model="selected"
        :placeholder="configTables[table]"
        aria-label="配置表"
        style="width: 240px"
      >
        <el-option v-for="t in choices" :key="t" :label="configTables[t]" :value="t" />
      </el-select>
      <el-input
        v-model="search"
        placeholder="搜索记录"
        aria-label="搜索记录"
        clearable
        style="width: 220px"
        @update:model-value="page = 1"
      />
      <el-tag size="small" effect="plain" type="info">{{
        scope ? nativeFarm || '未选风场' : '全库共享'
      }}</el-tag>
    </div>
    <el-alert v-if="error" :title="error" :closable="false" type="error" />
    <el-empty v-else-if="needsFarm" description="请在基本配置先创建并选择风场" :image-size="56" />
    <template v-else>
      <el-table v-loading="loading" :data="data" empty-text="暂无记录">
        <el-table-column
          v-for="c in titles"
          :key="c.name"
          :label="fieldTitles[c.name] ?? c.name"
          min-width="120"
          show-overflow-tooltip
        >
          <template #default="{ row }">{{
            c.name === 'enabled' ? (row[c.name] ? '启用' : '停用') : valueText(row[c.name]) || '—'
          }}</template>
        </el-table-column>
        <el-table-column v-if="!readonlyTables.has(table)" label="操作" width="122" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="start(row)">编辑</el-button>
            <el-button link type="danger" @click="remove(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
      <el-pagination
        v-if="total > 40"
        v-model:current-page="page"
        :page-size="40"
        :total="total"
        layout="total, prev, pager, next"
      />
    </template>
    <el-drawer
      v-model="opened"
      :title="(current ? '编辑' : '新增') + (editingTable ? configTables[editingTable] : '')"
      size="min(680px, 100vw)"
      :close-on-click-modal="false"
    >
      <el-alert v-if="conflict" :title="conflict" type="error" show-icon :closable="false" />
      <el-form label-position="top">
        <NativeConfigFields
          :columns="editingCols"
          :values="form"
          :options="options"
          :editing="!!current"
          :free="newQuantity ? ['base_unit'] : []"
          :locked="[
            'farm_id',
            ...(editingTable && current && childTables[editingTable]
              ? ['protocol', 'target_type']
              : []),
          ]"
        />
        <template v-if="children">
          <el-divider content-position="left">{{ configTables[children.table] }}</el-divider>
          <NativeConfigFields
            :columns="children.columns"
            :values="extra"
            :options="options"
            :editing="!!current"
          />
        </template>
        <template v-if="newQuantity">
          <el-divider content-position="left">同时建立基准单位</el-divider>
          <NativeConfigFields :columns="unitFields" :values="baseUnit" :options="{}" />
        </template>
      </el-form>
      <template #footer>
        <el-button @click="opened = false">取消</el-button>
        <el-button :loading="busy" type="primary" @click="save">保存</el-button>
      </template>
    </el-drawer>
  </WorkbenchPanel>
</template>
<style scoped>
.native-toolbar {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 0.65rem;
  margin-bottom: 0.65rem;
}
</style>
