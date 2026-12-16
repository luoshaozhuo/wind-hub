<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, Search } from '@element-plus/icons-vue'
import { facetOptions, type TableFilters, type TableSort } from '../domain/tableControls'
import WorkbenchPanel from '../components/workbench/WorkbenchPanel.vue'
import { modelGroupName, modelTypes } from './configMap'
import serviceDefaults from './defaults.json'
import NativeEditorShell from './NativeEditorShell.vue'
import NativeConfigFields from './NativeConfigFields.vue'
import {
  configTables,
  graphFieldTitle,
  graphDictionaryFields,
  readonlyTables,
  childTables,
  type GraphDictionaryTable,
  type Table,
} from './catalog'
import {
  editConfig,
  getOptions,
  getUnitSymbols,
  getMembership,
  getPointGroups,
  getTableFacets,
  pointAttached,
  getDeviceModelChoices,
  getDeliveryCollectorPairs,
  getDeliveryOutputs,
  type PointIdentity,
  getTable,
  related,
  valueText,
  type Column,
  type Input,
  type Row,
} from './database'
import { nativeDraft, nativeFarm, persistNative } from './store'
const props = defineProps<{
  tables: readonly Table[]
  guided?: boolean
  blocked?: boolean
  inDrawer?: boolean
}>()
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
  options = ref<Record<string, string[]>>({})
const unitSymbols = ref<Record<string, string>>({})
const children = ref<Awaited<ReturnType<typeof related>>>()
const editingCols = ref<Column[]>([]),
  editingTable = ref<Table>(),
  editingVersion = ref<typeof nativeDraft.value>()
const memberOptions = ref<{ label: string; value: string; protocol: string }[]>([])
const members = ref<string[]>([])
const pointGroups = ref<string[]>([])
const pointGroupsReady = ref(false)
const pointGroupChoices = ref<{ label: string; value: string }[]>([])
const columnFilters = ref<TableFilters>({})
const columnSort = ref<TableSort>()
const facetValues = ref<Record<string, string[]>>({})
const facets = computed(() =>
  Object.fromEntries(
    Object.entries(facetValues.value).map(([key, values]) => [
      key,
      facetOptions(values, (v) =>
        key === 'enabled' && v
          ? v === '1'
            ? '启用'
            : '停用'
          : key === 'device_type'
            ? (modelTypes[v] ?? v)
            : v,
      ),
    ]),
  ),
)
function filterColumns(next: TableFilters) {
  columnFilters.value = { ...columnFilters.value, ...next }
  page.value = 1
}
function sortColumns(next: TableSort) {
  columnSort.value = next
  page.value = 1
}

const loadingForm = ref(false)
const loadingMembers = ref(false)
const attached = ref(false)
const editFarm = ref('')
const membership = computed(
  () => editingTable.value === 'pt_table' || (!props.guided && editingTable.value === 'pt_group'),
)
const memberChoices = computed(() =>
  memberOptions.value.filter(
    (option) => editingTable.value !== 'pt_table' || option.protocol === form.value.protocol,
  ),
)
const deviceModels = ref<Awaited<ReturnType<typeof getDeviceModelChoices>>>([])
const deliveryPairs = ref<Awaited<ReturnType<typeof getDeliveryCollectorPairs>>>([])
const deliveryOutputs = ref<Awaited<ReturnType<typeof getDeliveryOutputs>>>([])
const outputChoices = computed(() =>
  deliveryOutputs.value
    .filter((output) => output.mode === form.value.delivery_mode)
    .map((output) => output.id),
)
const groupManuallySet = ref(false)
const collectorGroups = computed(() =>
  deliveryPairs.value.filter((p) => p.collector === form.value.collector_id).map((p) => p.group),
)
const fieldOptions = computed(() => {
  const fields = { ...options.value }
  if (editingTable.value === 'inst_device') {
    fields['dev_model.id'] = deviceModels.value
      .filter((m) => !current.value || m.protocol === current.value.protocol)
      .map((m) => m.id)
  }
  if (editingTable.value === 'task_delivery') {
    fields['serv_collector.id'] = [...new Set(deliveryPairs.value.map((p) => p.collector))]
    fields['dev_group.group'] = collectorGroups.value
    fields['inst_sink.id'] = outputChoices.value
  }
  return fields
})
const relationshipIssue = computed(() => {
  if (loadingForm.value || loadingMembers.value) return ''
  if (props.guided && editingTable.value === 'pt_point') {
    if (!pointGroupsReady.value) return '未能读取测点分组。'
    if (!current.value && !pointGroups.value.length) return '请选择一个已有测点分组。'
  }
  if (editingTable.value === 'inst_device' && form.value.model_id) {
    const model = deviceModels.value.find((m) => m.id === form.value.model_id)
    if (!model || model.protocol !== form.value.protocol) return '请选择与设备协议匹配的型号。'
  }
  if (editingTable.value === 'task_delivery') {
    if (!deliveryPairs.value.length) return '请先在当前风场配置对应设备分组的采集任务。'
    if (
      !form.value.collector_id ||
      !form.value.device_group ||
      !collectorGroups.value.includes(form.value.device_group)
    ) {
      return '请选择已有采集任务的采集服务和设备分组。'
    }
    if (!form.value.delivery_mode) return '请先选择传输模式。'
    if (!outputChoices.value.length) return '当前风场没有与传输模式匹配的输出目标。'
    if (form.value.sink_id && !outputChoices.value.includes(form.value.sink_id))
      return '当前输出目标不匹配，请选择与传输模式和风场匹配的输出目标。'
  }
  return ''
})
function onFieldChange(name: string, value: string | null | undefined) {
  if (editingTable.value === 'inst_device' && !current.value) {
    if (name === 'group') groupManuallySet.value = true
    if (name === 'model_id') {
      const model = deviceModels.value.find((item) => item.id === value)
      form.value.protocol = model?.protocol ?? ''
      if (!groupManuallySet.value) {
        const suggestion = model ? modelGroupName(model.id) : ''
        form.value.group = fieldsContainGroup(suggestion) ? suggestion : ''
      }
    }
  }
  if (
    editingTable.value === 'task_delivery' &&
    name === 'collector_id' &&
    !deliveryPairs.value.some((p) => p.collector === value && p.group === form.value.device_group)
  )
    form.value.device_group = ''
}
function fieldsContainGroup(group: string) {
  return !!group && !!options.value['dev_group.group']?.includes(group)
}
const scope = ref(false),
  conflict = ref('')
const needsFarm = computed(() => scope.value && !nativeFarm.value)
const pageSize = computed(() => (props.guided ? 12 : 40))
const titles = computed(() => {
  const dictionary = graphDictionaryFields[table.value as GraphDictionaryTable] as
    readonly string[] | undefined
  if (dictionary) return dictionary.flatMap((name) => cols.value.filter((c) => c.name === name))
  const taskColumns: Partial<Record<Table, string[]>> = {
    task_collector: ['id', 'collector_id', 'device_group', 'point_group', 'interval_ms', 'enabled'],
    task_delivery: [
      'id',
      'sink_service_id',
      'collector_id',
      'device_group',
      'point_group',
      'sink_id',
      'delivery_mode',
      'enabled',
    ],
    task_gateway: ['id', 'gateway_id', 'device_id', 'listen_host', 'listen_port', 'enabled'],
    task_commander: ['id', 'commander_id', 'device_id', 'gateway_task_id', 'enabled'],
    task_data_generator: ['id', 'generator_id', 'enabled', 'description'],
  }
  const display = taskColumns[table.value]
  if (display) return display.flatMap((name) => cols.value.filter((c) => c.name === name))

  const first = cols.value.filter(
    (c) =>
      c.key ||
      [
        'name',
        'protocol',
        'target_type',
        'hostname',
        'device_type',
        'point_table_name',
        'group',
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
const outputColumnWidths: Record<string, number> = {
  id: 96,
  target_type: 104,
  hostname: 98,
  ip: 105,
  port: 72,
  enabled: 72,
  description: 96,
}
const hasTableQuery = computed(
  () =>
    !!search.value.trim() || Object.values(columnFilters.value).some((values) => values.length > 0),
)
const isOutputTable = computed(() => table.value === 'inst_sink')
const defaults: Partial<Record<Table, Input>> = serviceDefaults
watch(table, () => {
  page.value = 1
  search.value = ''
  opened.value = false
  columnFilters.value = {}
  columnSort.value = undefined
  facetValues.value = {}
})
watch(
  [nativeDraft, table, nativeFarm, search, page, columnFilters, columnSort],
  async ([draft, t, f, s, p, filters, sort], _, onCleanup) => {
    let active = true
    onCleanup(() => {
      active = false
    })
    if (!draft || !t) return
    loading.value = true
    error.value = ''
    try {
      const result = await getTable(draft, t, f, s, p, pageSize.value, { filters, sort })
      if (active) {
        cols.value = result.columns
        data.value = result.data
        total.value = result.total
        scope.value = result.scoped
        if (p > 1 && p > Math.ceil(result.total / pageSize.value))
          page.value = Math.max(1, Math.ceil(result.total / pageSize.value))
      }
    } catch (cause) {
      if (active) error.value = cause instanceof Error ? cause.message : String(cause)
    } finally {
      if (active) loading.value = false
    }
  },
  { immediate: true },
)
const facetFields = computed(() => titles.value.map((field) => field.name).join(','))
watch(
  [nativeDraft, table, nativeFarm, facetFields],
  async ([file, t, farm, fields], _, onCleanup) => {
    if (!file || !t || !fields) return
    let active = true
    onCleanup(() => {
      active = false
    })
    try {
      const values = await getTableFacets(file, t, farm, fields.split(','))
      if (active) facetValues.value = values
    } catch (cause) {
      if (active) error.value = cause instanceof Error ? cause.message : String(cause)
    }
  },
  { immediate: true },
)

let inlineTrigger: HTMLElement | undefined
watch(opened, async (value) => {
  if (value || !props.inDrawer) return
  const trigger = inlineTrigger
  inlineTrigger = undefined
  await nextTick()
  if (trigger?.isConnected) trigger.focus({ preventScroll: true })
})
const getInput = (input: Row) =>
  Object.fromEntries(
    Object.entries(input).map(([key, v]) => [key, v === null ? null : valueText(v)]),
  )
function start(row?: Row, trigger?: EventTarget | null) {
  if (!nativeDraft.value || loading.value || needsFarm.value || (!row && props.blocked)) return
  inlineTrigger = trigger instanceof HTMLElement ? trigger : undefined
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
                  : table.value === 'inst_broker' && c.name === 'type'
                    ? 'nats'
                    : table.value === 'inst_broker' && c.name === 'port'
                      ? '4222'
                      : (defaults[table.value]?.[c.name] ?? ''),
        ]),
      )
  editFarm.value = nativeFarm.value
  loadingForm.value = true
  loadingMembers.value = props.guided === true && ['pt_table', 'pt_point'].includes(table.value)
  attached.value = false
  memberOptions.value = []
  members.value = []
  extra.value = {}
  pointGroupsReady.value = false
  pointGroups.value = []
  pointGroupChoices.value = []
  children.value = undefined
  options.value = {}
  unitSymbols.value = {}
  deviceModels.value = []
  deliveryPairs.value = []
  deliveryOutputs.value = []
  groupManuallySet.value = false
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
    loadingForm.value = true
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
      const [next, models, pairs, outputs, symbols] = await Promise.all([
        getOptions(draft, refs, editFarm.value, form.value['protocol'] ?? undefined),
        t === 'inst_device' ? getDeviceModelChoices(draft) : [],
        t === 'task_delivery' ? getDeliveryCollectorPairs(draft, editFarm.value) : [],
        t === 'task_delivery' ? getDeliveryOutputs(draft, editFarm.value) : [],
        refs.some(([table]) => table === 'meta_unit') ? getUnitSymbols(draft) : {},
      ])
      if (active) {
        options.value = next
        deviceModels.value = models
        deliveryPairs.value = pairs
        deliveryOutputs.value = outputs
        unitSymbols.value = symbols
      }
    } catch (e) {
      if (active) conflict.value = e instanceof Error ? e.message : String(e)
    } finally {
      if (active) loadingForm.value = false
    }
  },
)
watch([opened, editingTable, editingVersion], async ([open, t, draft], _, onCleanup) => {
  if (!open || !draft || !props.guided) return
  let active = true
  onCleanup(() => {
    active = false
  })
  try {
    if (t === 'pt_table') {
      const result = await getMembership(draft, t, form.value, !!current.value)
      if (active) {
        memberOptions.value = result.options
        members.value = result.selected
      }
    } else if (t === 'pt_point') {
      const [groups, locked] = await Promise.all([
        getPointGroups(draft, current.value),
        current.value ? pointAttached(draft, current.value) : false,
      ])
      if (active) {
        attached.value = locked
        pointGroups.value = groups.selected
        pointGroupChoices.value = groups.options
        pointGroupsReady.value = true
      }
    }
  } catch (e) {
    if (active) conflict.value = e instanceof Error ? e.message : String(e)
  } finally {
    if (active) loadingMembers.value = false
  }
})
watch(
  () => form.value.protocol,
  (protocol, previous) => {
    if (!opened.value || current.value || !previous || !protocol || !props.guided) return
    if (editingTable.value === 'pt_point') form.value.raw_dtype = ''
    if (editingTable.value === 'pt_table')
      members.value = members.value.filter((v) =>
        memberChoices.value.some((item) => item.value === v),
      )
  },
)
async function save() {
  const draft = editingVersion.value,
    t = editingTable.value
  if (
    !draft ||
    !t ||
    busy.value ||
    loadingForm.value ||
    loadingMembers.value ||
    relationshipIssue.value ||
    editFarm.value !== nativeFarm.value
  )
    return
  busy.value = true
  try {
    const next = await editConfig(draft, {
      table: t,
      input: form.value,
      current: current.value,
      child: children.value ? extra.value : undefined,
      pointGroups: props.guided && t === 'pt_point' ? pointGroups.value : undefined,
      modelFarm: props.guided && t === 'dev_model' ? editFarm.value : undefined,
      members:
        props.guided && membership.value
          ? members.value.map((v) => JSON.parse(v) as PointIdentity)
          : undefined,
    })
    if (next !== draft) await persistNative(next, draft.hash)
    opened.value = false
    ElMessage.success(next === draft ? '没有修改' : '已写入原生 SQLite 草稿')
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
  <WorkbenchPanel
    v-if="table"
    v-show="!inDrawer || !opened"
    compact
    :title="configTables[table]"
    :hide-header="inDrawer"
    :class="{ 'drawer-list': inDrawer }"
  >
    <template #actions>
      <el-tag v-if="readonlyTables.has(table)" effect="plain" type="info">系统只读</el-tag>
      <el-button
        v-else
        type="primary"
        :disabled="loading || needsFarm || !!error || blocked"
        @click="start(undefined, $event.currentTarget)"
        >新增</el-button
      >
    </template>
    <div v-if="$slots.intro" class="native-drawer-intro"><slot name="intro" /></div>
    <div class="native-toolbar">
      <el-select
        v-if="choices.length > 1"
        v-model="selected"
        :placeholder="configTables[table]"
        aria-label="配置表"
        class="native-table-picker"
      >
        <el-option v-for="t in choices" :key="t" :label="configTables[t]" :value="t" />
      </el-select>
      <el-input
        v-model="search"
        placeholder="搜索记录"
        aria-label="搜索记录"
        clearable
        class="native-table-search"
        :prefix-icon="Search"
        @update:model-value="page = 1"
      />
      <el-tag size="small" effect="plain" type="info">{{
        scope ? nativeFarm || '未选风场' : '全库共享'
      }}</el-tag>
      <template v-if="inDrawer">
        <el-tag
          v-if="readonlyTables.has(table)"
          class="native-toolbar-end"
          effect="plain"
          type="info"
          >系统只读</el-tag
        >
        <el-button
          v-else
          class="native-toolbar-end"
          type="primary"
          :icon="Plus"
          :disabled="loading || needsFarm || !!error || blocked"
          @click="start(undefined, $event.currentTarget)"
          >新增</el-button
        >
      </template>
    </div>
    <el-alert v-if="error" :title="error" :closable="false" type="error" />
    <el-empty v-else-if="needsFarm" description="请在基本配置先创建并选择风场" :image-size="56" />
    <template v-else>
      <el-table
        v-loading="loading"
        :key="table"
        :data="data"
        :class="{ 'output-table': isOutputTable }"
        :empty-text="hasTableQuery ? '没有匹配记录' : '暂无记录'"
        @sort-change="sortColumns"
        @filter-change="filterColumns"
      >
        <el-table-column
          v-for="c in titles"
          :key="c.name"
          :label="graphFieldTitle(table, c.name)"
          :prop="c.name"
          :column-key="c.name"
          sortable="custom"
          :filters="facets[c.name]"
          :width="c.name === 'code' ? 80 : undefined"
          :min-width="
            isOutputTable ? outputColumnWidths[c.name] : c.name === 'description' ? 180 : 104
          "
          show-overflow-tooltip
        >
          <template #default="{ row }">{{
            c.name === 'enabled'
              ? row[c.name]
                ? '启用'
                : '停用'
              : c.name === 'device_type'
                ? (modelTypes[valueText(row[c.name])] ?? valueText(row[c.name]))
                : valueText(row[c.name]) || '—'
          }}</template>
        </el-table-column>
        <el-table-column
          v-if="!readonlyTables.has(table)"
          label="操作"
          :width="isOutputTable ? 96 : 122"
          :fixed="isOutputTable ? false : 'right'"
        >
          <template #default="{ row }">
            <el-button
              link
              type="primary"
              :disabled="loading || busy"
              @click="start(row, $event.currentTarget)"
              >编辑</el-button
            >
            <el-button link type="danger" :disabled="loading || busy" @click="remove(row)"
              >删除</el-button
            >
          </template>
        </el-table-column>
        <template #empty>
          <div v-if="isOutputTable && !hasTableQuery && !loading" class="output-empty">
            <strong>还没有输出目标</strong>
            <span>点「新增」配置 Redis、Kafka、网关或 Modbus。</span>
          </div>
          <span v-else>{{ hasTableQuery ? '没有匹配记录' : '暂无记录' }}</span>
        </template>
      </el-table>
      <div class="native-catalog-footer">
        <span aria-live="polite">共 {{ total }} 条</span>
        <el-pagination
          v-if="total > pageSize"
          v-model:current-page="page"
          :page-size="pageSize"
          :total="total"
          layout="prev, pager, next"
        />
      </div>
    </template>
  </WorkbenchPanel>
  <NativeEditorShell
    v-model="opened"
    :inline="inDrawer"
    :busy="busy"
    :title="(current ? '编辑' : '新增') + (editingTable ? configTables[editingTable] : '')"
  >
    <el-alert v-if="conflict" :title="conflict" type="error" show-icon :closable="false" />
    <el-form v-loading="loadingForm" label-position="top" @submit.prevent="save">
      <p v-if="relationshipIssue" class="app-caption" role="status">{{ relationshipIssue }}</p>
      <p v-if="guided && editingTable === 'dev_model' && !current" class="app-caption">
        保存时会在当前风场建立或复用「{{
          form.id ? modelGroupName(form.id) : '机型 · 型号编号'
        }}」分组。
      </p>
      <p v-if="guided && editingTable === 'pt_point' && current" class="app-caption">
        {{
          attached
            ? '该测点已被点表使用，定义和协议地址不可直接更改。'
            : '测点定义不可直接更改；尚未加入点表，可更改协议地址。'
        }}
      </p>
      <NativeConfigFields
        :table="editingTable"
        :columns="editingCols"
        :presets="guided"
        :values="form"
        :options="fieldOptions"
        :unit-symbols="unitSymbols"
        @field-change="onFieldChange"
        :editing="!!current"
        :locked="[
          'farm_id',
          ...(editingTable === 'inst_device' ? ['protocol'] : []),
          ...(editingTable === 'task_delivery' && !form.collector_id ? ['device_group'] : []),
          ...(guided && editingTable === 'inst_broker' ? ['type'] : []),
          ...(guided && editingTable === 'pt_point' && current
            ? editingCols.map((c) => c.name)
            : []),
          ...(editingTable && current && childTables[editingTable]
            ? ['protocol', 'target_type']
            : []),
        ]"
      />
      <template v-if="children">
        <el-divider content-position="left">{{ configTables[children.table] }}</el-divider>
        <NativeConfigFields
          :table="children.table"
          :columns="children.columns"
          :locked="attached ? children.columns.map((c) => c.name) : []"
          :values="extra"
          :options="options"
          :editing="!!current"
        />
      </template>
      <el-form-item v-if="guided && membership" label="包含测点">
        <el-select-v2
          v-model="members"
          :options="memberChoices"
          :disabled="loadingForm || loadingMembers"
          multiple
          filterable
          collapse-tags
          collapse-tags-tooltip
          :max-collapse-tags="3"
          aria-label="包含测点"
          style="width: 100%"
          :placeholder="
            memberChoices.length ? '按测点名或测点集查找' : '暂无可选测点，可先保存，再补充测点'
          "
        />
      </el-form-item>
      <el-form-item
        v-if="guided && editingTable === 'pt_point'"
        label="所属测点分组"
        :required="!current"
      >
        <el-select-v2
          v-model="pointGroups"
          :options="pointGroupChoices"
          :disabled="loadingMembers"
          multiple
          filterable
          collapse-tags
          collapse-tags-tooltip
          aria-label="所属测点分组"
          placeholder="选择已有测点分组"
          style="width: 100%"
        />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button v-if="!inDrawer" :disabled="busy" @click="opened = false">取消</el-button>
      <el-button
        :loading="busy"
        :disabled="loadingForm || loadingMembers || !!relationshipIssue"
        type="primary"
        @click="save"
        >保存</el-button
      >
    </template>
  </NativeEditorShell>
</template>
<style scoped>
.native-catalog-footer {
  display: flex;
  align-items: center;
  min-height: 36px;
  gap: 0.6rem;
}
.native-toolbar {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 0.65rem;
  margin-bottom: 0.65rem;
}

.drawer-list {
  border: 0;
  border-radius: 0;
  overflow: visible;
}
.drawer-list :deep(.el-card__body) {
  padding: 0;
}
.native-drawer-intro {
  margin-bottom: 12px;
}
.native-table-picker {
  width: min(224px, 100%);
}
.native-table-search {
  width: min(210px, 100%);
}
.native-toolbar-end {
  margin-inline-start: auto;
}
.output-table :deep(th.el-table__cell > .cell) {
  display: flex;
  align-items: center;
  gap: 2px;
  padding-inline: 8px;
  white-space: nowrap;
}
.output-table :deep(th .caret-wrapper) {
  width: 14px;
  flex: none;
}
.output-table :deep(th .sort-caret) {
  left: 2px;
}
.output-table :deep(th .el-table__column-filter-trigger) {
  flex: none;
  padding-inline: 1px;
}
.output-table :deep(.el-table__fixed-right-patch) {
  display: none;
}
.output-empty {
  display: grid;
  gap: 3px;
  padding: 20px 8px;
  line-height: 1.55;
  color: var(--el-text-color-secondary);
}
.output-empty strong {
  font-weight: var(--app-font-weight-medium);
  color: var(--el-text-color-primary);
}
</style>
