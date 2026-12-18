<script setup lang="ts">
import TablePager from '../../components/workbench/TablePager.vue'
import { useTableViewport } from '../../composables/useTableViewport'
import { computed, onBeforeUnmount, reactive, ref, watch } from 'vue'
import { feedback } from '../../composables/feedback'
import { confirmAction } from '../../composables/useEditGuard'
import { ArrowLeft } from '@element-plus/icons-vue'
import { draftSchema, type DraftRow, type DraftTable } from '../../domain/configDraftSchema'
import { getFarmDraft, saveFarmDraft, workingFarmRows } from '../../mocks/configDraft'
import { useConfigStore } from '../../stores/config'
import { useAuditAttempt } from '../../composables/useAuditAttempt'
import {
  canUseSource,
  derivePointTable,
  editPointTable,
  modelsForType,
  serverModel,
  serverType,
} from '../../domain/configCatalog'
import { nextMockHost, readCompose, saveCompose, type Node } from '../../domain/composeDeployment'
import {
  failureSample,
  mockHostRegistration,
  type CheckResult,
} from '../../domain/hostRegistration'
import WorkbenchPanel from './WorkbenchPanel.vue'
import {
  dataTypesForProtocol,
  legacyPointCatalog,
  readPointAddress,
  validatePointEdit,
} from '../../domain/pointCatalog'
import {
  applyTableView,
  facetOptions,
  tableHeaderMinWidth,
  type TableFilters,
  type TableSort,
} from '../../domain/tableControls'
import { MODBUS_REGISTER_TYPES } from '../../domain/types'

const props = defineProps<{
  farm: string
  base: string
  tables: DraftTable[]
  drillPoints?: boolean
  guided?: boolean
  fillTable?: boolean
}>()
const store = useConfigStore()
const record = useAuditAttempt()
const table = ref<DraftTable>(props.tables[0]!)
watch(
  () => props.tables[0],
  (first) => {
    if (first) table.value = first
  },
)
const activePointTable = ref('')
function openPointTable(id: string) {
  activePointTable.value = id
  table.value = id ? 'points' : 'point_tables'
  resetFilter()
}
const scope = computed(() => (props.farm === props.base ? '' : props.farm))
const serverNodes = ref<Node[]>(props.farm ? readCompose(scope.value).nodes : [])
const serverRows = computed<DraftRow[]>(() =>
  serverNodes.value.map((node) => ({
    id: node.hostname,
    type_id: serverType,
    model: serverModel,
    host: node.address,
    enabled: '1',
  })),
)
const schema = computed(() => draftSchema[table.value])
const data = computed(() => {
  const rows = workingFarmRows(props.farm, props.base, store)
  if (!props.guided || getFarmDraft(props.farm)?.native) return rows
  return {
    ...rows,
    device_types: [
      ...rows.device_types,
      ...Object.entries({ turbine: '风力发电机', pv: '光伏', pcs: '储能' })
        .filter(([id]) => !rows.device_types.some((row) => row.id === id))
        .map(([id, name]) => ({ id, name })),
    ],
  }
})
const native = computed(() => getFarmDraft(props.farm)?.native === true)
const editable = computed(
  () =>
    !native.value ||
    (table.value === 'point_groups' && !!getFarmDraft(props.farm)?.nativePointGroupEdits),
)
const nativeMessage = computed(() =>
  getFarmDraft(props.farm)?.nativePointGroupEdits
    ? '原生配置库保留完整文件。当前仅支持编辑测点分组，其余表只读。'
    : '此原生配置库暂为只读。可下载完整 SQLite 文件。',
)

const search = ref('')
const searchRows = computed(() => {
  const q = search.value.trim().toLowerCase()
  let rows = data.value[table.value]
  if (table.value === 'instances' && !native.value) rows = [...rows, ...serverRows.value]
  if (activePointTable.value) rows = rows.filter((row) => row.table_id === activePointTable.value)
  return q
    ? rows.filter((row) => Object.values(row).some((v) => v.toLowerCase().includes(q)))
    : rows
})
const columnFilters = ref<TableFilters>({})
const columnSort = ref<TableSort>()
const shown = computed(() =>
  applyTableView(searchRows.value, cellValue, columnFilters.value, columnSort.value),
)
function cellValue(row: DraftRow, key: string) {
  if (key === '__pointCount')
    return String(data.value.points.filter((point) => point.table_id === row.id).length)
  return String(display(row, key) ?? '')
}
const facets = computed(() => {
  const fields = visibleFields.value.map((field) => field.id)
  if (props.drillPoints && table.value === 'point_tables') fields.push('__pointCount')
  return Object.fromEntries(
    fields.map((key) => [key, facetOptions(searchRows.value.map((row) => cellValue(row, key)))]),
  )
})
function changeFilter(next: TableFilters) {
  columnFilters.value = { ...columnFilters.value, ...next }
  page.value = 1
}
function changeSort(next: TableSort) {
  columnSort.value = next
  page.value = 1
}
const page = ref(1)
const { tableViewport, tableHeight, capacity, pageSize } = useTableViewport(
  page,
  20,
  () => !!props.fillTable,
)
watch([table, () => props.farm], () => {
  columnFilters.value = {}
  columnSort.value = undefined
})
watch([search, table, () => props.farm], () => {
  page.value = 1
})
watch(
  () => shown.value.length,
  (total) => {
    page.value = Math.min(page.value, Math.max(1, Math.ceil(total / pageSize.value)))
  },
)
const open = ref(false)
const error = ref('')
const notice = ref('')
function resetFilter() {
  search.value = ''
  notice.value = ''
}
const saving = ref(false)
const original = ref<DraftRow>()
const form = reactive<DraftRow>({})
const farmAtOpen = ref('')
const tableAtOpen = ref<DraftTable>(table.value)
let closed = false
onBeforeUnmount(() => {
  closed = true
})
const pointProtocol = computed(
  () =>
    data.value.point_tables.find((item) => item.id === activePointTable.value)?.protocol ??
    'generic',
)
const editingPoints = computed(() => table.value === 'points')
const pointsInEditedTable = computed(
  () => !!original.value && data.value.points.some((p) => p.table_id === original.value?.id),
)
const pointCatalog = computed(() => {
  const saved = getFarmDraft(props.farm)?.pointCatalog
  if (saved) return saved
  const catalog = legacyPointCatalog(data.value)
  if (props.farm && props.farm === props.base && !getFarmDraft(props.farm)) {
    catalog.units = Object.entries(store.units).map(([id, value]) => ({ id, label: value.name }))
  }
  return catalog
})
const addressFields = reactive<Record<string, string>>({})
const pointSelects = ['business', 'data_type', 'unit']
const addressInputs = computed(() => {
  switch (pointProtocol.value) {
    case 'modbus':
      return [
        { id: 'type', name: '寄存器类型', options: MODBUS_REGISTER_TYPES.map((id) => ({ id })) },
        { id: 'address', name: '寄存器地址' },
      ]
    case 'ads':
      return [
        { id: 'symbol', name: '符号名' },
        { id: 'index_group', name: '索引组' },
        { id: 'index_offset', name: '索引偏移' },
      ]
    case 'iec104':
      return [
        { id: 'ioa', name: '信息体地址 (IOA)' },
        { id: 'type', name: '类型标识', options: pointCatalog.value.iecTypes },
      ]
    default:
      return []
  }
})
const isInstance = computed(() => table.value === 'instances')
const editingServer = ref<Node>()
const steps = ref<CheckResult[]>([])
const inProgress = ref('')
const isServerForm = computed(() => isInstance.value && form.type_id === serverType)
const visibleFields = computed(() =>
  schema.value.fields.filter(
    (f) =>
      !(isInstance.value && f.id === 'port') && !(activePointTable.value && f.id === 'table_id'),
  ),
)
const formFields = computed(() =>
  visibleFields.value.filter(
    (f) =>
      !(editingPoints.value && f.id === 'address') &&
      !(isServerForm.value && !['id', 'type_id', 'host'].includes(f.id)),
  ),
)
const editingModbus = computed(() => editingPoints.value && pointProtocol.value === 'modbus')
const compactForm = computed(() => editingModbus.value || isInstance.value)
function requiredField(f: (typeof schema.value.fields)[number]) {
  return (
    f.required ||
    (editingPoints.value && f.id === 'business') ||
    editingModbus.value ||
    isInstance.value
  )
}
function optionsFor(f: (typeof schema.value.fields)[number]): DraftRow[] {
  if (f.id === 'derived_from')
    return data.value.point_tables.filter(
      (row) =>
        !original.value ||
        row.id === original.value.derived_from ||
        (canUseSource(data.value, original.value.id!, row.id!) &&
          (!pointsInEditedTable.value || row.protocol === original.value.protocol)),
    )
  if (editingPoints.value && pointSelects.includes(f.id)) {
    const options =
      f.id === 'business'
        ? pointCatalog.value.business
        : f.id === 'unit'
          ? pointCatalog.value.units
          : dataTypesForProtocol(pointCatalog.value, pointProtocol.value)
    const result = options.map(({ id, ...meta }) => ({
      id,
      name: 'label' in meta && typeof meta.label === 'string' ? meta.label : '',
    }))
    const old = original.value?.[f.id]
    if (old && !result.some(({ id }) => id === old)) result.unshift({ id: old, name: '现有配置' })
    return result
  }
  if (isInstance.value && f.id === 'model') return modelsForType(data.value, form.type_id ?? '')
  if (isInstance.value && f.id === 'type_id')
    return [
      ...data.value.device_types.filter((row) => row.id !== serverType),
      ...(original.value && !editingServer.value ? [] : [{ id: serverType, name: '服务器' }]),
    ]
  if (isInstance.value && f.id === 'group_id')
    return data.value.device_groups.filter((row) => !row.type_id || row.type_id === form.type_id)
  return f.ref ? data.value[f.ref] : (f.options ?? []).map((id) => ({ id }))
}
function fieldChange(id: string) {
  if (isInstance.value && id === 'type_id') {
    form.model = ''
    form.table_id = ''
    form.group_id = ''
    if (form.type_id === serverType && !original.value) {
      const next = nextMockHost(readCompose(scope.value).nodes)
      form.id ||= next.hostname
      form.host ||= next.address
    }
  }
  if (isInstance.value && id === 'model')
    form.table_id = data.value.device_models.find((row) => row.id === form.model)?.table_id ?? ''
  if (editingPoints.value && id === 'business') {
    const point = pointCatalog.value.business.find((entry) => entry.id === form.business)
    if (point?.unit && pointCatalog.value.units.some(({ id }) => id === point.unit))
      form.unit = point.unit
    if (
      !form.data_type &&
      point?.dtype &&
      dataTypesForProtocol(pointCatalog.value, pointProtocol.value).some(
        ({ id }) => id === point.dtype,
      )
    )
      form.data_type = point.dtype
  }
  if (id === 'derived_from') {
    const source = data.value.point_tables.find((row) => row.id === form.derived_from)
    if (source && !pointsInEditedTable.value) form.protocol = source.protocol ?? ''
  }
}
function display(row: DraftRow, id: string) {
  if (id === 'enabled') return row[id] === '1' ? '启用' : '停用'
  if (isInstance.value && id === 'type_id')
    return row[id] === serverType
      ? '服务器'
      : (data.value.device_types.find((item) => item.id === row[id])?.name ?? row[id])
  if (isInstance.value && id === 'model')
    return row.type_id === serverType
      ? '通用服务器'
      : (data.value.device_models.find((item) => item.id === row[id])?.name ?? row[id])
  return row[id] || '—'
}
function saveServerNodes(nodes: Node[]) {
  if (!saveCompose({ ...readCompose(scope.value), nodes }, scope.value, true))
    throw Error('保存服务器失败，原登记未更改。')
  serverNodes.value = nodes
}
async function saveServer() {
  if (saving.value || props.farm !== farmAtOpen.value) return
  saving.value = true
  error.value = ''
  steps.value = []
  const old = editingServer.value
  const plan = readCompose(scope.value)
  const current = old && plan.nodes.find((n) => n.hostname === old.hostname)
  const others = plan.nodes.filter((n) => n.hostname !== old?.hostname)
  const node = {
    hostname: (form.id ?? '').trim().toLowerCase(),
    address: (form.host ?? '').trim(),
    services: current?.services ?? [],
  }
  try {
    if (old && !current) throw Error('该服务器已变化，请重新打开。')
    if (
      node.services.length &&
      (node.hostname !== current?.hostname || node.address !== current?.address)
    )
      throw Error('该服务器已分配应用，请先移除应用再修改主机名或地址。')
    if (data.value.instances.some((row) => row.id === node.hostname))
      throw Error('设备编号已存在。')
    for (const step of mockHostRegistration(node, others)) {
      if (step.state !== 'skip') {
        inProgress.value = step.label
        await new Promise((resolve) => setTimeout(resolve, 260))
      }
      if (closed) return
      steps.value.push(step)
    }
    const failure = steps.value.find((step) => step.state === 'fail')
    if (failure) throw Error('未保存：' + failure.label + ' · ' + failure.detail)
    saveServerNodes(old ? plan.nodes.map((n) => (n === current ? node : n)) : [...others, node])
    record(
      old ? '编辑部署服务器' : '登记部署服务器',
      props.farm + ' / ' + node.hostname,
      '修改',
    )('成功')
    open.value = false
    feedback.success('服务器已保存，可在系统监控部署应用。')
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : '服务器未保存。'
  } finally {
    saving.value = false
    inProgress.value = ''
  }
}
function edit(row?: DraftRow) {
  if (!editable.value) return
  farmAtOpen.value = props.farm
  tableAtOpen.value = table.value
  original.value = row ? { ...row } : undefined
  editingServer.value =
    row && isInstance.value && row.type_id === serverType
      ? serverNodes.value.find((node) => node.hostname === row.id)
      : undefined
  steps.value = []
  for (const id of Object.keys(form)) delete form[id]
  for (const f of schema.value.fields) form[f.id] = row?.[f.id] ?? (f.id === 'enabled' ? '1' : '')
  if (activePointTable.value) {
    form.table_id = activePointTable.value
    for (const key of Object.keys(addressFields)) delete addressFields[key]
    Object.assign(addressFields, readPointAddress(row?.address))
  }
  error.value = ''
  notice.value = ''
  open.value = true
}
const idEquals = (name: DraftTable, a: DraftRow, b: DraftRow) =>
  draftSchema[name].key.every((field) => a[field] === b[field])
async function persist(
  farm: string,
  name: DraftTable,
  action: '新增' | '修改' | '删除',
  row: DraftRow,
  previous?: DraftRow,
) {
  if (!farm || saving.value || farm !== props.farm || !editable.value) return
  saving.value = true
  const log = record(action + '当前 DB', farm + ' / ' + draftSchema[name].label, '修改', '数据治理')
  try {
    const current = data.value
    if (
      name === 'instances' &&
      action !== '删除' &&
      serverNodes.value.some((n) => n.hostname === row.id?.trim())
    )
      throw Error('设备编号已存在。')
    if (
      name === 'device_types' &&
      action === '删除' &&
      row.id === serverType &&
      serverNodes.value.length
    )
      throw Error('该类型正在被服务器实例引用。')
    if (
      name === 'device_models' &&
      row.id === serverModel &&
      serverNodes.value.length &&
      (action === '删除' || row.type_id !== serverType)
    )
      throw Error('该型号正在被服务器实例引用。')
    if (name === 'points' && action !== '删除')
      row.address = validatePointEdit(
        row,
        previous,
        pointProtocol.value,
        pointCatalog.value,
        addressFields,
      )
    if (name === 'point_tables' && action === '修改' && previous) {
      await saveFarmDraft(
        farm,
        editPointTable(current, row, previous),
        undefined,
        pointCatalog.value,
      )
      log('成功')
      open.value = false
      feedback.success('已保存点表')
      return
    }
    if (
      name === 'point_tables' &&
      action === '删除' &&
      current.point_tables.some((x) => x.derived_from === row.id)
    )
      throw Error('该点表仍被用作源表，请先调整关联。')
    if (name === 'point_tables' && action === '新增' && row.derived_from) {
      await saveFarmDraft(farm, derivePointTable(current, row), undefined, pointCatalog.value)
      log('成功')
      open.value = false
      openPointTable(row.id!.trim())
      feedback.success('已派生点表并复制来源测点')
      return
    }
    const index = previous ? current[name].findIndex((x) => idEquals(name, x, previous)) : -1
    if (previous && index < 0) throw Error('该记录已变化，请重新打开。')
    const next = [...current[name]]
    if (action === '新增') next.push(row)
    else if (action === '删除') next.splice(index, 1)
    else next[index] = row
    const updated = { ...current, [name]: next }
    if (props.guided && action === '新增' && name === 'device_models') {
      const id = 'model_' + row.id?.trim()
      if (!current.device_groups.some((group) => group.id === id))
        updated.device_groups = [
          ...current.device_groups,
          { id, name: '机型 · ' + row.name, type_id: row.type_id ?? '' },
        ]
    }
    await saveFarmDraft(farm, updated, undefined, pointCatalog.value)
    log('成功')
    feedback.success('已保存到当前风场 DB')
    open.value = false
  } catch (e) {
    log('失败')
    const message = e instanceof Error ? e.message : '未能保存，原配置未更改。'
    if (open.value) error.value = message
    else notice.value = message
  } finally {
    saving.value = false
  }
}
function save() {
  if (saving.value || farmAtOpen.value !== props.farm || tableAtOpen.value !== table.value) return
  error.value = ''
  if (editingModbus.value || isInstance.value) {
    const missing = [
      ...formFields.value
        .filter((field) => requiredField(field) && !form[field.id]?.trim())
        .map((field) => field.label),
      ...(editingModbus.value
        ? addressInputs.value
            .filter((field) => !addressFields[field.id]?.trim())
            .map((field) => field.name)
        : []),
    ]
    if (missing.length) {
      error.value = '请填写必填项：' + missing.join('、') + '。'
      return
    }
  }
  if (isServerForm.value) return saveServer()
  return persist(
    farmAtOpen.value,
    tableAtOpen.value,
    original.value ? '修改' : '新增',
    { ...form },
    original.value,
  )
}
const isReady = computed(() => props.farm !== props.base || store.hydrated)
async function remove(row: DraftRow) {
  if (!editable.value) return
  const farm = props.farm
  const name = table.value
  try {
    await confirmAction(
      '删除「' + schema.value.key.map((k) => row[k]).join(' / ') + '」？仅影响当前风场的 DB。',
      '删除配置',
      {
        type: 'warning',
        confirmButtonText: '删除',
        cancelButtonText: '取消',
      },
    )
  } catch {
    return
  }
  if (name === 'instances' && row.type_id === serverType) {
    if (closed) return
    const nodes = readCompose(scope.value).nodes
    const target = nodes.find((n) => n.hostname === row.id)
    if (!target) {
      await persist(farm, name, '删除', row, row)
      return
    }
    if (target.services.length) {
      notice.value = '仍有部署分配，请先移除 ' + target.services.join('、')
      return
    }
    try {
      saveServerNodes(nodes.filter((n) => n !== target))
      record('删除部署服务器', farm + ' / ' + target.hostname, '修改')('成功')
    } catch (e) {
      notice.value = e instanceof Error ? e.message : '服务器未删除。'
    }
    return
  }
  await persist(farm, name, '删除', row, row)
}
</script>

<template>
  <WorkbenchPanel compact :title="activePointTable ? '测点 · ' + activePointTable : schema.label">
    <template v-if="activePointTable" #title>
      <span class="config-draft-title">
        <el-tooltip content="返回点表">
          <el-button
            :icon="ArrowLeft"
            text
            circle
            size="small"
            aria-label="返回点表"
            @click="openPointTable('')"
          />
        </el-tooltip>
        <span>测点 · {{ activePointTable }}</span>
      </span>
    </template>
    <template #actions>
      <el-button type="primary" plain :disabled="!farm || !isReady || !editable" @click="edit()"
        >新增{{ drillPoints || isInstance ? schema.label : '' }}</el-button
      >
    </template>
    <el-empty v-if="!farm" description="请先在项目设定选择风场。" :image-size="60" />
    <template v-else>
      <div class="config-draft-toolbar">
        <el-select
          v-if="tables.length > 1"
          v-model="table"
          aria-label="配置表"
          class="config-draft-input"
          @change="resetFilter"
        >
          <el-option
            v-for="name in tables"
            :key="name"
            :value="name"
            :label="draftSchema[name].label"
          />
        </el-select>
        <el-input
          v-model="search"
          placeholder="搜索记录"
          aria-label="搜索配置记录"
          clearable
          class="config-draft-input"
        />
      </div>
      <el-alert v-if="native" :title="nativeMessage" type="info" show-icon :closable="false" />
      <el-alert v-if="notice" :title="notice" type="warning" show-icon :closable="false" />
      <div ref="tableViewport" :class="{ 'app-fit-table': fillTable }">
        <el-table
          :height="tableHeight"
          :key="table + ':' + farm"
          :data="shown.slice((page - 1) * pageSize, page * pageSize)"
          @filter-change="changeFilter"
          @sort-change="changeSort"
          size="small"
          :empty-text="isReady ? '暂无记录' : '正在读取示例配置'"
        >
          <el-table-column
            v-for="f in visibleFields"
            :key="f.id"
            :label="f.label"
            :prop="f.id"
            :column-key="f.id"
            :filters="facets[f.id]"
            sortable="custom"
            :min-width="tableHeaderMinWidth(f.label, 108, 2)"
            show-overflow-tooltip
          >
            <template #default="{ row }">
              <el-button
                v-if="drillPoints && table === 'point_tables' && f.id === 'id'"
                link
                type="primary"
                @click="openPointTable(row.id)"
                >{{ row.id }}</el-button
              >
              <template v-else>{{ display(row, f.id) }}</template>
            </template>
          </el-table-column>
          <el-table-column
            v-if="drillPoints && table === 'point_tables'"
            label="测点数"
            prop="__pointCount"
            column-key="__pointCount"
            sortable="custom"
            :filters="facets.__pointCount"
            width="105"
          >
            <template #default="{ row }">{{
              data.points.filter((p) => p.table_id === row.id).length
            }}</template>
          </el-table-column>
          <el-table-column v-if="editable" label="操作" width="108" fixed="right">
            <template #default="{ row }">
              <el-button link type="primary" :disabled="saving" @click="edit(row)">编辑</el-button>
              <el-button link type="danger" :disabled="saving" @click="remove(row)">删除</el-button>
            </template>
          </el-table-column>
        </el-table>
        <TablePager
          automatic
          v-model:capacity="capacity"
          v-model:current-page="page"
          :page-size="pageSize"
          :total="shown.length"
        />
      </div>
    </template>
  </WorkbenchPanel>
  <el-dialog
    v-model="open"
    :title="(original ? '编辑' : '新增') + schema.label"
    width="min(34rem, 94vw)"
    :close-on-click-modal="false"
    :close-on-press-escape="!saving"
    :show-close="!saving"
    append-to-body
  >
    <el-form label-position="top" :disabled="saving" @submit.prevent="save">
      <p v-if="editingPoints" class="app-caption">
        {{ pointProtocol === 'generic' ? '通用点表' : pointProtocol.toUpperCase() }}
        <template v-if="!pointCatalog.business.length">
          · 请先在项目设定导入含测点字典的 SQLite。</template
        >
      </p>
      <p v-if="table === 'point_tables' && original" class="app-caption">
        更换源表会补入新源未重名的测点，保留本表已有测点。
      </p>
      <div :class="{ 'config-draft-form-grid': compactForm }">
        <el-form-item
          v-for="f in formFields"
          :key="f.id"
          :label="f.label"
          :required="requiredField(f)"
        >
          <el-select
            v-if="
              f.ref ||
              f.options ||
              f.id === 'derived_from' ||
              (editingPoints && pointSelects.includes(f.id))
            "
            v-model="form[f.id]"
            :aria-label="f.label"
            :aria-required="requiredField(f)"
            :disabled="
              (!!original && (schema.key.includes(f.id) || (isInstance && f.id === 'type_id'))) ||
              (f.id === 'protocol' && (!!form.derived_from || pointsInEditedTable))
            "
            @change="fieldChange(f.id)"
            :clearable="!requiredField(f)"
            filterable
          >
            <el-option
              v-for="option in optionsFor(f)"
              :key="option.id"
              :label="
                f.id === 'enabled'
                  ? option.id === '1'
                    ? '启用'
                    : '停用'
                  : option.name && option.name !== option.id
                    ? option.name + ' · ' + option.id
                    : option.id
              "
              :value="option.id ?? ''"
            />
          </el-select>
          <el-input
            v-else
            v-model="form[f.id]"
            :aria-label="f.label"
            :aria-required="requiredField(f)"
            maxlength="500"
            :disabled="!!original && schema.key.includes(f.id)"
          />
        </el-form-item>
        <template v-if="editingPoints">
          <el-form-item
            v-for="field in addressInputs"
            :key="field.id"
            :label="field.name"
            :required="editingModbus"
          >
            <el-select
              v-if="field.options"
              v-model="addressFields[field.id]"
              :aria-label="field.name"
              :aria-required="editingModbus"
              filterable
            >
              <el-option
                v-for="option in field.options"
                :key="option.id"
                :value="option.id"
                :label="
                  'label' in option && option.label ? option.id + ' · ' + option.label : option.id
                "
              />
            </el-select>
            <el-input
              v-else
              v-model="addressFields[field.id]"
              :aria-label="field.name"
              :aria-required="editingModbus"
            />
          </el-form-item>
        </template>
      </div>
      <el-alert v-if="error" :title="error" type="error" show-icon :closable="false" />
    </el-form>
    <template v-if="isServerForm">
      <el-button link type="primary" :disabled="saving" @click="form.host = failureSample"
        >填入失败样例</el-button
      >
      <p v-if="inProgress" role="status">正在检查：{{ inProgress }}</p>
      <el-table v-if="steps.length" size="small" :data="steps" aria-label="服务器检查结果">
        <el-table-column prop="label" label="检查项" width="100" />
        <el-table-column label="结果" width="88">
          <template #default="{ row }">{{
            row.state === 'pass' ? '通过' : row.state === 'fail' ? '未通过' : '跳过'
          }}</template>
        </el-table-column>
        <el-table-column prop="detail" label="说明" />
      </el-table>
    </template>
    <template #footer>
      <el-button :disabled="saving" @click="open = false">取消</el-button>
      <el-button type="primary" :loading="saving" @click="save">{{
        isServerForm ? '检查并保存' : '保存'
      }}</el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.config-draft-title {
  display: inline-flex;
  align-items: center;
  gap: var(--app-space-1);
}
.config-draft-toolbar {
  display: flex;
  flex-wrap: wrap;
  gap: var(--app-space-2);
  margin-block-end: var(--app-space-2);
}
.config-draft-form-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, var(--app-field-width-md)), 1fr));
  column-gap: var(--app-space-4);
}
.config-draft-form-grid > * {
  min-width: 0;
}
.config-draft-input {
  width: var(--app-field-width-md);
}
</style>
