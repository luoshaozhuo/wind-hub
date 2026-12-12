<script setup lang="ts">
import { computed, onBeforeUnmount, reactive, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { draftSchema, type DraftRow, type DraftTable } from '../../domain/configDraftSchema'
import { saveFarmDraft, workingFarmRows } from '../../mocks/configDraft'
import { useConfigStore } from '../../stores/config'
import { useAuditAttempt } from '../../composables/useAuditAttempt'
import {
  derivePointTable,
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

const props = defineProps<{
  farm: string
  base: string
  tables: DraftTable[]
  drillPoints?: boolean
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
const data = computed(() => workingFarmRows(props.farm, props.base, store))
const search = ref('')
const shown = computed(() => {
  const q = search.value.trim().toLowerCase()
  let rows = data.value[table.value]
  if (table.value === 'instances') rows = [...rows, ...serverRows.value]
  if (activePointTable.value) rows = rows.filter((row) => row.table_id === activePointTable.value)
  return q
    ? rows.filter((row) => Object.values(row).some((v) => v.toLowerCase().includes(q)))
    : rows
})
const page = ref(1)
watch([search, table, () => props.farm], () => {
  page.value = 1
})
watch(
  () => shown.value.length,
  (total) => {
    page.value = Math.min(page.value, Math.max(1, Math.ceil(total / 20)))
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
      !(f.id === 'derived_from' && original.value) &&
      !(isServerForm.value && !['id', 'type_id', 'host'].includes(f.id)),
  ),
)
function optionsFor(f: (typeof schema.value.fields)[number]): DraftRow[] {
  if (f.id === 'derived_from') return data.value.point_tables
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
  if (id === 'derived_from') {
    const source = data.value.point_tables.find((row) => row.id === form.derived_from)
    if (source) form.protocol = source.protocol ?? ''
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
    ElMessage.success('服务器已保存，可在系统监控部署应用。')
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : '服务器未保存。'
  } finally {
    saving.value = false
    inProgress.value = ''
  }
}
function edit(row?: DraftRow) {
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
  if (activePointTable.value) form.table_id = activePointTable.value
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
  if (!farm || saving.value || farm !== props.farm) return
  saving.value = true
  const log = record(
    action + '配置库草稿',
    farm + ' / ' + draftSchema[name].label,
    '修改',
    '数据治理',
  )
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
    if (name === 'point_tables' && action === '新增' && row.derived_from) {
      await saveFarmDraft(farm, derivePointTable(current, row))
      log('成功')
      open.value = false
      openPointTable(row.id!.trim())
      ElMessage.success('已派生点表并复制来源测点')
      return
    }
    const index = previous ? current[name].findIndex((x) => idEquals(name, x, previous)) : -1
    if (previous && index < 0) throw Error('该记录已变化，请重新打开。')
    const next = [...current[name]]
    if (action === '新增') next.push(row)
    else if (action === '删除') next.splice(index, 1)
    else next[index] = row
    await saveFarmDraft(farm, { ...current, [name]: next })
    log('成功')
    ElMessage.success('已保存到当前风场 SQLite 草稿')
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
  const farm = props.farm
  const name = table.value
  try {
    await ElMessageBox.confirm(
      '删除「' +
        schema.value.key.map((k) => row[k]).join(' / ') +
        '」？仅影响当前风场的 SQLite 草稿。',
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
    <template #actions>
      <el-button v-if="activePointTable" @click="openPointTable('')">返回点表</el-button>
      <el-button type="primary" plain :disabled="!farm || !isReady" @click="edit()"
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
      <el-alert v-if="notice" :title="notice" type="warning" show-icon :closable="false" />
      <el-table
        :data="shown.slice((page - 1) * 20, page * 20)"
        size="small"
        :empty-text="isReady ? '暂无记录' : '正在读取示例配置'"
      >
        <el-table-column
          v-for="f in visibleFields"
          :key="f.id"
          :label="f.label"
          :prop="f.id"
          min-width="94"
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
        <el-table-column v-if="drillPoints && table === 'point_tables'" label="测点数" width="88">
          <template #default="{ row }">{{
            data.points.filter((p) => p.table_id === row.id).length
          }}</template>
        </el-table-column>
        <el-table-column label="操作" width="108" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" :disabled="saving" @click="edit(row)">编辑</el-button>
            <el-button link type="danger" :disabled="saving" @click="remove(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
      <el-pagination
        v-if="shown.length > 20"
        v-model:current-page="page"
        :page-size="20"
        :total="shown.length"
        layout="prev, pager, next"
        small
      />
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
      <el-form-item v-for="f in formFields" :key="f.id" :label="f.label" :required="f.required">
        <el-select
          v-if="f.ref || f.options || f.id === 'derived_from'"
          v-model="form[f.id]"
          :aria-label="f.label"
          :disabled="
            (!!original && (schema.key.includes(f.id) || (isInstance && f.id === 'type_id'))) ||
            (f.id === 'protocol' && !!form.derived_from)
          "
          @change="fieldChange(f.id)"
          :clearable="!f.required"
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
          maxlength="500"
          :disabled="!!original && schema.key.includes(f.id)"
        />
      </el-form-item>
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
.config-draft-toolbar {
  display: flex;
  flex-wrap: wrap;
  gap: var(--app-space-2);
  margin-block-end: var(--app-space-2);
}
.config-draft-input {
  width: var(--app-field-width-md);
}
</style>
