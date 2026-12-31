<script setup lang="ts">
import { workbenchApi } from '../api/workbench'
import type { ModuleSummary } from '../domain/workbench'
import { projectRowReader } from '../api/projectRows'
import { useTaskRuntime } from '../composables/useTaskRuntime'
import ConfigurationHint from '../components/workbench/ConfigurationHint.vue'
import TablePager from '../components/workbench/TablePager.vue'
import { computed, nextTick, ref, shallowRef, watch } from 'vue'
import { useTableViewport } from '../composables/useTableViewport'
import { feedback } from '../composables/feedback'
import { confirmAction, useEditGuard } from '../composables/useEditGuard'
import type { TableInstance } from 'element-plus'
import { Plus, Search } from '@element-plus/icons-vue'
import {
  facetOptions,
  tableHeaderMinWidth,
  type TableFilters,
  type TableSort,
} from '../domain/tableControls'
import WorkbenchPanel from '../components/workbench/WorkbenchPanel.vue'
import { modelGroupName, modelTypes } from './configMap'
import { cacheFields, displayCache, encodeCache } from './sinkCache'
import serviceDefaults from './defaults.json'
import { farmPolicy, farmPowerOptions } from './farmPower'
import NativeEditorShell from './NativeEditorShell.vue'
import { gatewayCatalog, decodeRoutes, validateRoutes, type Catalog } from './gatewayMapping'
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
  deviceMembership,
  collectionMembers,
  editPointBatch,
  type PointBatchPatch,
  getOptions,
  getUnitSymbols,
  getCommanderDeviceCount,
  getMembership,
  getPointGroups,
  getTableFacets,
  getDeviceModelChoices,
  getDeliveryCollectorPairs,
  getDeliveryOutputs,
  type PointIdentity,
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
  noTableFit?: boolean
}>()
const choices = computed(() =>
  props.tables.filter(
    (t) => !t.startsWith('serv_energy_manager') || nativeDraft.value?.version === 'wind-hub',
  ),
)
const selected = ref<Table>()
const table = computed(() =>
  selected.value && choices.value.includes(selected.value) ? selected.value : choices.value[0]!,
)
const {
  isTask,
  states,
  status: taskStatus,
  allowed: canToggle,
  toggle,
  pending: taskPending,
} = useTaskRuntime(table)
const data = ref<Row[]>([]),
  cols = ref<Column[]>([]),
  total = ref(0),
  page = ref(1),
  search = ref('')
const readError = ref('')
const facetError = ref('')
const error = computed(() => readError.value || facetError.value)
const retry = ref(0)
const busy = ref(false),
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
const memberList = ref<Awaited<ReturnType<typeof collectionMembers>>>([])
const matchingMembers = computed(() =>
  memberList.value.filter(
    (m) => m.model === form.value.model_id && m.group === form.value.device_group,
  ),
)
const groupChoices = ref<string[]>([])
const assignedGroups = ref<string[]>([])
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
    if (editingVersion.value?.version === 'wind-hub')
      fields['task_collector.id'] = deliveryPairs.value
        .filter(
          (p) =>
            editingVersion.value?.version === 'wind-hub' ||
            (p.collector === form.value.collector_id && p.group === form.value.device_group),
        )
        .map((p) => p.id)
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
    if (
      editingVersion.value?.version === 'wind-hub' &&
      (!/^[1-9]\d*$/.test(form.value.sampling_multiplier ?? '') ||
        Number(form.value.sampling_multiplier) > 2147483647)
    )
      return '采样周期倍数应为 1 至 2147483647 的整数。'
    if (!deliveryPairs.value.length) return '请先在当前风场配置对应设备分组的采集任务。'
    if (
      !form.value.collector_id ||
      !form.value.device_group ||
      !collectorGroups.value.includes(form.value.device_group)
    ) {
      return '请选择已有采集任务的采集服务和设备分组。'
    }
    if (
      editingVersion.value?.version === 'wind-hub' &&
      !fieldOptions.value['task_collector.id']?.includes(form.value.collector_task_id ?? '')
    )
      return '请选择与采集服务和设备分组对应的来源任务。'
    if (!form.value.delivery_mode) return '请先选择传输模式。'
    if (!outputChoices.value.length) return '当前风场没有与传输模式匹配的输出目标。'
    if (form.value.sink_id && !outputChoices.value.includes(form.value.sink_id))
      return '当前输出目标不匹配，请选择与传输模式和风场匹配的输出目标。'
  }
  return ''
})
function onFieldChange(name: string, value: string | null | undefined) {
  if (
    editingTable.value === 'task_delivery' &&
    !current.value &&
    ['sink_id', 'collector_task_id', 'data_level', 'delivery_mode'].includes(name)
  )
    form.value.target_mappings = null
  if (
    editingVersion.value?.version === 'wind-hub' &&
    editingTable.value === 'task_delivery' &&
    name === 'collector_task_id'
  ) {
    const source = deliveryPairs.value.find((p) => p.id === value)
    form.value.collector_id = source?.collector ?? ''
    form.value.device_group = source?.group ?? ''
    return
  }
  if (editingTable.value === 'inst_device' && !current.value) {
    if (name === 'group') groupManuallySet.value = true
    if (name === 'model_id') {
      const model = deviceModels.value.find((item) => item.id === value)
      form.value.protocol = model?.protocol ?? ''
      if (!groupManuallySet.value && editingVersion.value?.version !== 'wind-hub') {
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
const { tableViewport, tableHeight, capacity, pageSize } = useTableViewport(
  page,
  props.guided ? 12 : 40,
  () => !props.noTableFit,
)
const titles = computed(() => {
  const dictionary = graphDictionaryFields[table.value as GraphDictionaryTable] as
    readonly string[] | undefined
  if (dictionary) return dictionary.flatMap((name) => cols.value.filter((c) => c.name === name))
  const taskColumns: Partial<Record<Table, string[]>> = {
    task_collector: [
      'id',
      'model_id',
      'retired',
      'collector_id',
      'device_group',
      'point_group',
      'interval_ms',
      'enabled',
    ],
    task_delivery: [
      'id',
      'sink_service_id',
      'collector_task_id',
      'retired',
      'collector_id',
      'device_group',
      'point_group',
      'sink_id',
      'data_level',
      'sampling_multiplier',
      'delivery_mode',
      'enabled',
    ],
    task_gateway: ['id', 'gateway_id', 'device_id', 'listen_host', 'listen_port', 'enabled'],
    task_commander: ['id', 'commander_id', 'device_id', 'control_points', 'enabled'],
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
  id: 154,
  target_type: 117,
  hostname: 155,
  ip: 115,
  port: 82,
  enabled: 86,
  description: 190,
}
const pointColumnWidths: Record<string, number> = {
  name: 182,
  set_id: 155,
  protocol: 100,
  business_point_name: 176,
  raw_unit: 125,
}
function columnMinWidth(name: string) {
  const preferred =
    (isOutputTable.value
      ? outputColumnWidths[name]
      : table.value === 'pt_point'
        ? pointColumnWidths[name]
        : undefined) ?? (name === 'description' ? 180 : name === 'code' ? 86 : 108)
  return tableHeaderMinWidth(graphFieldTitle(table.value, name), preferred, 2)
}
const hasTableQuery = computed(
  () =>
    !!search.value.trim() || Object.values(columnFilters.value).some((values) => values.length > 0),
)
const isOutputTable = computed(() => table.value === 'inst_sink')
const cacheInput = ref<Input>({})
const observedCache = ref<ModuleSummary['historyCache']>()
watch(
  [opened, editingTable, editFarm, () => current.value?.id],
  ([open, t, farm, id], _, onCleanup) => {
    observedCache.value = undefined
    if (!open || t !== 'serv_sink' || !farm || !id) return
    let active = true
    onCleanup(() => {
      active = false
    })
    void workbenchApi
      .admin(farm)
      .then((snapshot) => {
        if (active)
          observedCache.value =
            snapshot.modules.find((m) => m.role === 'sink' && m.name === id)?.historyCache ?? null
      })
      .catch(() => {
        if (active) observedCache.value = null
      })
  },
)

const defaults: Partial<Record<Table, Input>> = serviceDefaults
watch([table, nativeFarm], () => {
  data.value = []
  cols.value = []
  total.value = 0
  scope.value = false
  page.value = 1
  search.value = ''
  opened.value = false
  columnFilters.value = {}
  columnSort.value = undefined
  facetValues.value = {}
})
let readRows = projectRowReader()
function retryQuery() {
  readRows = projectRowReader()
  retry.value++
}
watch(
  [nativeDraft, table, nativeFarm, search, page, pageSize, columnFilters, columnSort, retry],
  async ([draft, t, f, s, p, size, filters, sort], _, onCleanup) => {
    const controller = new AbortController()
    let active = true
    onCleanup(() => {
      controller.abort()
      active = false
    })
    readError.value = ''
    loading.value = !!draft && !!t
    if (!draft || !t) {
      data.value = []
      cols.value = []
      total.value = 0
      return
    }
    try {
      const result = await readRows(
        draft.hash,
        t,
        f,
        s,
        p,
        size,
        { filters, sort },
        controller.signal,
      )
      if (active) {
        cols.value = result.columns
        data.value = result.data
        total.value = result.total
        scope.value = result.scoped
        if (p > 1 && p > Math.ceil(result.total / size))
          page.value = Math.max(1, Math.ceil(result.total / size))
      }
    } catch (cause) {
      if (active) readError.value = cause instanceof Error ? cause.message : String(cause)
    } finally {
      if (active) loading.value = false
    }
  },
  { immediate: true },
)
const facetFields = computed(() => titles.value.map((field) => field.name).join(','))
watch(
  [nativeDraft, table, nativeFarm, facetFields, retry],
  async ([file, t, farm, fields], _, onCleanup) => {
    facetError.value = ''
    facetValues.value = {}
    if (!file || !t || !fields) return
    let active = true
    onCleanup(() => {
      active = false
    })
    try {
      const values = await getTableFacets(file, t, farm, fields.split(','))
      if (active) facetValues.value = values
    } catch (cause) {
      if (active) facetError.value = cause instanceof Error ? cause.message : String(cause)
    }
  },
  { immediate: true },
)

let inlineTrigger: HTMLElement | undefined
const gateway = ref<Catalog>()
watch(
  [
    opened,
    editingTable,
    editingVersion,
    () => form.value.sink_id,
    () => form.value.collector_task_id,
    () => form.value.data_level,
  ],
  async ([open, t, file], _, cleanup) => {
    gateway.value = undefined
    if (!open || !file || (t !== 'task_gateway' && t !== 'task_delivery')) return
    let active = true
    cleanup(() => {
      active = false
    })
    try {
      const catalog = await gatewayCatalog(file, editFarm.value, form.value)
      if (active) gateway.value = catalog
    } catch (e) {
      if (active) conflict.value = String(e)
    }
  },
)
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
const powerSource = ref(0)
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
  if (table.value === 'serv_sink') cacheInput.value = displayCache(form.value)
  if (table.value === 'serv_energy_manager') {
    try {
      powerSource.value = farmPolicy(form.value.startup_control_policy).source
    } catch {
      feedback.error('启动策略解析失败，请检查能量管理服务配置。')
      return
    }
  }
  editFarm.value = nativeFarm.value
  loadingForm.value = true
  loadingMembers.value = props.guided === true && ['pt_table', 'pt_point'].includes(table.value)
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
  assignedGroups.value = []
  groupChoices.value = []
  if (!row && nativeDraft.value.version === 'wind-hub') {
    if (table.value === 'task_delivery') form.value.sampling_multiplier = '1'
    if (table.value === 'task_collector') form.value.point_group = 'acquisition'
  }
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
      const matches =
        t === 'task_collector' && draft.version === 'wind-hub'
          ? await collectionMembers(draft, editFarm.value)
          : []
      const memberships =
        t === 'inst_device' && draft.version === 'wind-hub'
          ? await deviceMembership(draft, editFarm.value, form.value.id ?? '')
          : []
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
        memberList.value = matches
        groupChoices.value = memberships.map((x) => x.group)
        assignedGroups.value = memberships.filter((x) => x.selected).map((x) => x.group)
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
const commanderDevices = ref<number>()
watch(
  [opened, editingTable, editingVersion, () => current.value?.id],
  async ([open, t, draft, id], _, onCleanup) => {
    commanderDevices.value = undefined
    if (!open || t !== 'serv_commander' || !draft || !id || draft.version !== 'wind-hub') return
    let active = true
    onCleanup(() => {
      active = false
    })
    try {
      const count = await getCommanderDeviceCount(draft, String(id))
      if (active) commanderDevices.value = count
    } catch (error) {
      if (active) conflict.value = error instanceof Error ? error.message : String(error)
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
      const groups = await getPointGroups(draft, current.value)
      if (active) {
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
    if (t === 'task_delivery') {
      const catalog = await gatewayCatalog(draft, editFarm.value, form.value)
      if (catalog.gateway) validateRoutes(decodeRoutes(form.value.target_mappings), catalog)
    }
    if (t === 'serv_energy_manager') {
      form.value.startup_control_policy = farmPolicy(
        form.value.startup_control_policy,
        powerSource.value,
      ).hex
    }
    const next = await editConfig(draft, {
      table: t,
      input: t === 'serv_sink' ? { ...form.value, ...encodeCache(cacheInput.value) } : form.value,
      deviceGroups:
        t === 'inst_device' && draft.version === 'wind-hub' ? assignedGroups.value : undefined,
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
    feedback.success(next === draft ? '没有修改' : '已写入原生 SQLite 草稿')
  } catch (error) {
    conflict.value = error instanceof Error ? error.message : String(error)
  } finally {
    busy.value = false
  }
}

const pointBatchEnabled = computed(
  () => !!props.inDrawer && !!props.guided && table.value === 'pt_point',
)
const batchTable = ref<TableInstance>()
const batchSelection = ref<PointIdentity[]>([])
const batchOpen = ref(false)
const batchLoading = ref(false)
const batchError = ref('')
const batchSnapshot = shallowRef<typeof nativeDraft.value>()
const batchPoints = ref<PointIdentity[]>([])
const batchFarm = ref('')
const batchSet = ref('')
const batchMode = ref<'keep' | 'add' | 'remove' | 'replace'>('keep')
const batchGroups = ref<string[]>([])
const batchSetsAvailable = ref<string[]>([])
const batchGroupsAvailable = ref<{ label: string; value: string }[]>([])
const canSaveBatch = computed(
  () =>
    !!batchSnapshot.value &&
    batchSnapshot.value.hash === nativeDraft.value?.hash &&
    batchFarm.value === nativeFarm.value &&
    !props.blocked &&
    !batchLoading.value &&
    !busy.value &&
    !batchError.value &&
    (!!batchSet.value || batchMode.value !== 'keep') &&
    (batchMode.value === 'keep' || batchMode.value === 'replace' || !!batchGroups.value.length),
)
const pointRowKey = (row: Row) => JSON.stringify([row.name, row.set_id])
function chooseBatchRows(rows: Row[]) {
  batchSelection.value = rows.map((row) => [String(row.name), String(row.set_id)])
}
function clearBatchSelection() {
  batchTable.value?.clearSelection()
  batchSelection.value = []
}
watch(error, (message) => {
  if (message) clearBatchSelection()
})
watch([table, nativeFarm, () => nativeDraft.value?.hash], () => {
  clearBatchSelection()
  if (batchOpen.value && !busy.value) {
    batchError.value = '工作库或当前风场已变化，请返回列表重新勾选。'
  }
})
async function startBatch(trigger?: EventTarget | null) {
  const file = nativeDraft.value
  if (
    !file ||
    !pointBatchEnabled.value ||
    error.value ||
    !batchSelection.value.length ||
    loading.value ||
    busy.value ||
    props.blocked
  )
    return
  inlineTrigger = trigger instanceof HTMLElement ? trigger : undefined
  batchSnapshot.value = file
  batchPoints.value = batchSelection.value.slice()
  batchFarm.value = nativeFarm.value
  batchSet.value = ''
  batchMode.value = 'keep'
  batchGroups.value = []
  batchSetsAvailable.value = []
  batchGroupsAvailable.value = []
  batchError.value = ''
  batchLoading.value = true
  batchOpen.value = true
  try {
    const [sets, groups] = await Promise.all([
      getOptions(file, [['pt_set', 'id']], batchFarm.value),
      getPointGroups(file),
    ])
    if (!batchOpen.value || batchSnapshot.value !== file) return
    batchSetsAvailable.value = sets['pt_set.id'] ?? []
    batchGroupsAvailable.value = groups.options
  } catch (error) {
    if (batchOpen.value) batchError.value = error instanceof Error ? error.message : String(error)
  } finally {
    if (batchSnapshot.value === file) batchLoading.value = false
  }
}
watch(batchOpen, async (open) => {
  if (open) return
  batchSnapshot.value = undefined
  const trigger = inlineTrigger
  inlineTrigger = undefined
  await nextTick()
  if (trigger?.isConnected) trigger.focus({ preventScroll: true })
})
const closeBatch = useEditGuard(
  '批量修改测点',
  () => batchOpen.value && (!!batchSet.value || batchMode.value !== 'keep'),
)
function editorValues() {
  return JSON.stringify([
    assignedGroups.value,
    form.value,
    extra.value,
    members.value,
    pointGroups.value,
  ])
}
const initialValues = ref('')
watch(
  [opened, loadingForm, loadingMembers],
  () => {
    if (!opened.value) initialValues.value = ''
    else if (!loadingForm.value && !loadingMembers.value && !initialValues.value)
      initialValues.value = editorValues()
  },
  { flush: 'post' },
)
const closeRecord = useEditGuard(
  '配置记录',
  () => opened.value && !!initialValues.value && initialValues.value !== editorValues(),
)
async function cancelRecord() {
  if (!busy.value && (await closeRecord())) opened.value = false
}
async function saveBatch() {
  const file = batchSnapshot.value
  if (!file || !canSaveBatch.value) return
  busy.value = true
  const patch: PointBatchPatch = {
    set: batchSet.value || undefined,
    groups:
      batchMode.value === 'keep'
        ? undefined
        : {
            mode: batchMode.value,
            values: [...batchGroups.value],
          },
  }
  try {
    const names = batchPoints.value
      .slice(0, 3)
      .map(([name, set]) => set + '/' + name)
      .join('、')
    const scope =
      batchFarm.value +
      ' · ' +
      names +
      (batchPoints.value.length > 3 ? ' 等' : '') +
      '，共 ' +
      batchPoints.value.length +
      ' 个测点。'
    const group = patch.groups
    const details = [
      patch.set ? '所属测点集改为 ' + patch.set : '',
      group
        ? { add: '添加分组', remove: '移除分组', replace: '替换原有全部分组' }[group.mode] +
          '：' +
          (group.values.join('、') || '清空')
        : '',
    ]
      .filter(Boolean)
      .join('。')
    try {
      await confirmAction(
        scope + details + '。将改变引用范围，只保存到工作库，不下发。',
        '确认批量修改测点',
        { type: 'warning', confirmButtonText: '保存批量修改' },
      )
    } catch {
      return
    }
    if (
      !batchOpen.value ||
      nativeDraft.value?.hash !== file.hash ||
      batchFarm.value !== nativeFarm.value
    )
      throw Error('工作库或当前风场已变化，未保存。')
    const next = await editPointBatch(file, batchPoints.value, patch)
    if (next !== file) await persistNative(next, file.hash)
    const count = batchPoints.value.length
    clearBatchSelection()
    batchOpen.value = false
    feedback.success(next === file ? '没有修改' : '已保存 ' + count + ' 个测点的归属')
  } catch (error) {
    feedback.error(error instanceof Error ? error.message : String(error))
  } finally {
    busy.value = false
  }
}

async function remove(row: Row) {
  const draft = nativeDraft.value,
    t = table.value
  if (!draft || busy.value || loading.value || props.blocked) return
  const farm = nativeFarm.value
  busy.value = true
  try {
    await confirmAction(
      (farm || '工作库') +
        ' · ' +
        configTables[t] +
        ' · ' +
        String(row.id ?? row.name ?? row.device_id ?? row.farm_id ?? '当前记录') +
        '。将从工作库删除，仍被引用的记录不会删除。',
      '删除配置记录',
      { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' },
    )
    if (
      table.value !== t ||
      farm !== nativeFarm.value ||
      nativeDraft.value?.hash !== draft.hash ||
      props.blocked
    )
      throw Error('对象或工作库已变化，未删除。')
    const input = getInput(row)
    await persistNative(
      await editConfig(draft, { table: t, input, current: input, remove: true }),
      draft.hash,
    )
    feedback.success('已删除')
  } catch (error) {
    if (error !== 'cancel' && error !== 'close')
      feedback.error(error instanceof Error ? error.message : String(error))
  } finally {
    busy.value = false
  }
}
</script>
<template>
  <WorkbenchPanel
    v-if="table"
    v-show="!inDrawer || (!opened && !batchOpen)"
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
    <ConfigurationHint
      v-if="isTask && !blocked && data.some((row) => taskStatus(String(row.id)) === '服务未启用')"
      to="services"
      message="绑定服务未启用，请在服务配置中核对对应服务。"
    />
    <ConfigurationHint
      v-else-if="
        isTask &&
        !blocked &&
        data.some((row) =>
          ['主机未就绪', '服务未就绪', '服务未运行'].includes(taskStatus(String(row.id))),
        )
      "
      to="deployment"
      message="部分任务的绑定服务尚未就绪，请检查部署、启动和健康状态。"
    />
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
      <template v-if="pointBatchEnabled && batchSelection.length">
        <el-button link :disabled="busy || loading" @click="clearBatchSelection"
          >清除 {{ batchSelection.length }} 项勾选</el-button
        >
        <el-button
          plain
          type="primary"
          :disabled="busy || loading || !!error || blocked"
          @click="startBatch($event.currentTarget)"
          >批量修改</el-button
        >
      </template>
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
    <el-alert v-if="error" :title="error" :closable="false" type="error">
      <el-button link type="primary" :disabled="loading" @click="retryQuery">重新读取</el-button>
    </el-alert>
    <ConfigurationHint v-else-if="needsFarm" message="请先选择或新增风场。" to="project" />
    <div
      v-show="!error && !needsFarm"
      ref="tableViewport"
      :class="{ 'app-fit-table': !noTableFit }"
    >
      <el-table
        ref="batchTable"
        v-loading="loading"
        :row-key="pointBatchEnabled ? pointRowKey : undefined"
        @selection-change="chooseBatchRows"
        :height="tableHeight"
        :key="JSON.stringify([table, nativeFarm])"
        :data="data"
        :empty-text="hasTableQuery ? '没有匹配记录' : '暂无记录'"
        @sort-change="sortColumns"
        @filter-change="filterColumns"
      >
        <el-table-column
          v-if="pointBatchEnabled"
          type="selection"
          width="44"
          reserve-selection
          fixed="left"
        />
        <el-table-column
          v-for="c in titles"
          :key="c.name"
          :label="graphFieldTitle(table, c.name)"
          :prop="c.name"
          :column-key="c.name"
          sortable="custom"
          :filters="facets[c.name]"
          :min-width="columnMinWidth(c.name)"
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
          v-if="isTask"
          label="运行状态"
          width="132"
          fixed="right"
          show-overflow-tooltip
        >
          <template #default="{ row }"
            ><el-tag
              :type="
                !states.get(row.id)?.ready
                  ? 'warning'
                  : states.get(row.id)?.running
                    ? 'success'
                    : 'info'
              "
              :title="states.get(row.id)?.service_id"
              >{{ taskStatus(String(row.id)) }}</el-tag
            ></template
          >
        </el-table-column>
        <el-table-column
          v-if="!readonlyTables.has(table)"
          label="操作"
          :width="isTask ? 166 : 108"
          fixed="right"
        >
          <template #default="{ row }">
            <el-button
              v-if="isTask"
              link
              :type="states.get(row.id)?.running ? 'warning' : 'primary'"
              :loading="taskPending === row.id"
              :disabled="loading || busy || !canToggle(row.id)"
              @click="toggle(row.id)"
              >{{
                taskStatus(String(row.id)) === '待核对'
                  ? '核对'
                  : states.get(row.id)?.running
                    ? '停止'
                    : '启动'
              }}</el-button
            >
            <el-button
              link
              type="primary"
              :disabled="
                loading || busy || (isTask && (!!taskPending || states.get(row.id)?.running))
              "
              @click="start(row, $event.currentTarget)"
              >编辑</el-button
            >
            <el-button
              link
              type="danger"
              :disabled="
                loading || busy || (isTask && (!!taskPending || states.get(row.id)?.running))
              "
              @click="remove(row)"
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
      <div class="native-catalog-footer app-fit-table-footer">
        <TablePager
          automatic
          v-model:capacity="capacity"
          v-model:current-page="page"
          :page-size="pageSize"
          :total="total"
        />
      </div>
    </div>
  </WorkbenchPanel>
  <NativeEditorShell
    v-model="batchOpen"
    :may-close="closeBatch"
    inline
    :busy="busy"
    title="批量修改测点"
  >
    <p class="app-caption">
      已勾选 {{ batchPoints.length }} 个测点（含跨页勾选）。未选择修改的字段保持原样。
    </p>
    <el-alert v-if="batchError" :title="batchError" type="warning" :closable="false" />
    <el-skeleton v-else-if="batchLoading" :rows="3" animated />
    <el-form v-else label-position="top" :disabled="busy" class="point-batch-form" @submit.prevent>
      <el-form-item label="所属测点集">
        <el-select
          v-model="batchSet"
          aria-label="批量所属测点集"
          filterable
          clearable
          placeholder="保持不变"
        >
          <el-option v-for="set in batchSetsAvailable" :key="set" :label="set" :value="set" />
        </el-select>
      </el-form-item>
      <el-form-item label="所属分组">
        <el-radio-group v-model="batchMode" aria-label="批量分组操作" @change="batchGroups = []">
          <el-radio-button value="keep">保持不变</el-radio-button>
          <el-radio-button value="add">追加</el-radio-button>
          <el-radio-button value="remove">移除</el-radio-button>
          <el-radio-button value="replace">替换</el-radio-button>
        </el-radio-group>
      </el-form-item>
      <el-form-item v-if="batchMode !== 'keep'" label="选择分组">
        <el-select
          v-model="batchGroups"
          aria-label="批量分组选项"
          filterable
          multiple
          :placeholder="batchMode === 'replace' ? '不选则清空现有分组' : '请选择分组'"
        >
          <el-option
            v-for="group in batchGroupsAvailable"
            :key="group.value"
            :label="group.label"
            :value="group.value"
          />
        </el-select>
      </el-form-item>
      <p class="app-caption">
        分组全库共享，修改成员会影响引用该分组的任务选点。保存只更新工作库，协议地址和点表引用不变。
      </p>
    </el-form>
    <template #footer>
      <el-button type="primary" :disabled="!canSaveBatch" :loading="busy" @click="saveBatch"
        >保存批量修改</el-button
      >
    </template>
  </NativeEditorShell>
  <NativeEditorShell
    v-model="opened"
    :may-close="closeRecord"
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
      <el-form-item
        v-if="editingVersion?.version === 'wind-hub' && editingTable === 'inst_device'"
        label="所属设备组"
      >
        <el-select multiple v-model="assignedGroups" placeholder="可加入多个设备组"
          ><el-option v-for="g in groupChoices" :key="g" :label="g" :value="g"
        /></el-select>
      </el-form-item>
      <p
        v-if="
          editingVersion?.version === 'wind-hub' &&
          editingTable === 'task_delivery' &&
          form.collector_task_id
        "
      >
        来源周期
        {{ deliveryPairs.find((p) => p.id === form.collector_task_id)?.intervalMs }}
        ms，分发采样周期
        {{
          (deliveryPairs.find((p) => p.id === form.collector_task_id)?.intervalMs ?? 0) *
          Number(form.sampling_multiplier)
        }}
        ms
      </p>
      <p v-if="editingVersion?.version === 'wind-hub' && editingTable === 'task_collector'">
        匹配设备（{{ matchingMembers.length }}）
        <span v-for="m in matchingMembers" :key="m.id"
          >{{ m.id }}{{ m.task && m.task !== form.id ? '（已由 ' + m.task + ' 采集）' : '' }}
        </span>
      </p>
      <p v-if="editingTable === 'serv_commander' && commanderDevices">
        已启用 {{ commanderDevices }} 台设备的指令任务。全部同时下发单通道需
        {{ commanderDevices }} 点，有功和无功同时下发需 {{ commanderDevices * 2 }} 点。 当前单批上限
        {{ form.max_batch_size }} 点，发布时按实际启用的通道核验。
      </p>
      <section v-if="editingTable === 'serv_sink'" class="sink-cache">
        <h3>历史缓存与恢复</h3>
        <p v-if="observedCache">
          实际占用 {{ (observedCache.used / 1048576).toFixed(2) }} /
          {{ observedCache.limit / 1048576 }} MiB · 生效目标 {{ observedCache.seconds }} 秒 ·
          {{
            observedCache.coverage == null
              ? '暂无估算'
              : '预计覆盖 ' + observedCache.coverage.toFixed(1) + ' 秒'
          }}
          · {{ new Date(observedCache.sampledAt).toLocaleString() }}
        </p>
        <p v-else>
          {{
            current
              ? observedCache === null
                ? '运行数据暂不可用，暂无估算'
                : '正在查询运行数据…'
              : '新实例尚无运行数据'
          }}
        </p>
        <div class="native-field-grid">
          <el-form-item
            v-for="field in cacheFields.slice(0, 2)"
            :key="field.name"
            :label="field.title"
            required
          >
            <el-input
              v-model="cacheInput[field.name]"
              :aria-label="field.title"
              inputmode="decimal"
            >
              <template #append>{{ field.unit }}</template>
            </el-input>
          </el-form-item>
        </div>
        <p>
          实例内所有历史任务共享内存，先达到容量或时长限制时优先淘汰最旧待发记录。实际覆盖时长取决于负载。
        </p>
        <details>
          <summary>高级设置</summary>
          <div class="native-field-grid">
            <el-form-item
              v-for="field in cacheFields.slice(2)"
              :key="field.name"
              :label="field.title"
              required
            >
              <el-input
                v-model="cacheInput[field.name]"
                :aria-label="field.title"
                inputmode="decimal"
              >
                <template #append>{{ field.unit }}</template>
              </el-input>
            </el-form-item>
          </div>
        </details>
        <p
          v-if="current && Number(cacheInput.buffer_max_bytes) * 1048576 &lt; Number(form.buffer_max_bytes)"
        >
          缩容前请核对当前占用。积压超过新上限时须先排空，再应用配置。
        </p>
      </section>
      <section v-if="editingTable === 'serv_energy_manager'">
        <el-form-item label="全场有功与无功来源">
          <el-select v-model="powerSource" aria-label="全场有功与无功来源">
            <el-option
              v-for="option in farmPowerOptions"
              :key="option.value"
              :value="option.value"
              :label="option.label"
            />
          </el-select>
        </el-form-item>
        <p>
          有功、无功分别选源。测量优先采用并网点，其次采用同口径升压站测量。求和要求全场机组数据完整。梯度先测量，测量不可用时再求和。
        </p>
      </section>
      <NativeConfigFields
        :gateway="gateway"
        :table="editingTable"
        :columns="
          editingCols.filter(
            (c) =>
              c.name !== 'point_snapshot' &&
              (editingTable !== 'serv_sink' || !cacheFields.some((field) => field.name === c.name)),
          )
        "
        :presets="guided"
        v-model:values="form"
        :options="fieldOptions"
        :unit-symbols="unitSymbols"
        @field-change="onFieldChange"
        :editing="!!current && editingTable !== 'pt_point'"
        :locked="[
          'farm_id',
          ...(editingVersion?.version === 'wind-hub'
            ? editingTable === 'task_delivery'
              ? ['collector_id', 'device_group']
              : editingTable === 'task_collector'
                ? ['point_group']
                : []
            : []),
          ...(current &&
          editingVersion?.version === 'wind-hub' &&
          (editingTable === 'task_collector' || editingTable === 'task_delivery')
            ? editingCols
                .filter((c) => !['enabled', 'description', 'retired'].includes(c.name))
                .map((c) => c.name)
            : []),
          ...(editingTable === 'inst_device' ? ['protocol'] : []),
          ...(editingTable === 'task_delivery' && !form.collector_id ? ['device_group'] : []),
          ...(guided && editingTable === 'inst_broker' ? ['type'] : []),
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
          v-model:values="extra"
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
      <el-button v-if="!inDrawer" :disabled="busy" @click="cancelRecord">取消</el-button>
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
.point-batch-form {
  max-width: 38rem;
}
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
  margin-bottom: var(--app-space-3);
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
.output-empty {
  display: grid;
  gap: var(--app-table-label-gap);
  padding: var(--app-space-5) var(--app-space-2);
  line-height: var(--app-line-height-relaxed);
  color: var(--el-text-color-secondary);
}
.output-empty strong {
  font-weight: var(--app-font-weight-medium);
  color: var(--el-text-color-primary);
}
</style>
