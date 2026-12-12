<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { draftSchema, type DraftRow, type DraftTable } from '../../domain/configDraftSchema'
import { getFarmDraft, saveFarmDraft, workingFarmRows } from '../../mocks/configDraft'
import { useConfigStore } from '../../stores/config'
import { useAuditAttempt } from '../../composables/useAuditAttempt'
import WorkbenchPanel from './WorkbenchPanel.vue'

const props = defineProps<{ farm: string; base: string; tables: DraftTable[] }>()
const store = useConfigStore()
const record = useAuditAttempt()
const table = ref<DraftTable>(props.tables[0]!)
watch(
  () => props.tables[0],
  (first) => {
    if (first) table.value = first
  },
)
const schema = computed(() => draftSchema[table.value])
const data = computed(() => workingFarmRows(props.farm, props.base, store))
const search = ref('')
const shown = computed(() => {
  const q = search.value.trim().toLowerCase()
  return q
    ? data.value[table.value].filter((r) =>
        Object.values(r).some((v) => v.toLowerCase().includes(q)),
      )
    : data.value[table.value]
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
function edit(row?: DraftRow) {
  farmAtOpen.value = props.farm
  tableAtOpen.value = table.value
  original.value = row ? { ...row } : undefined
  for (const id of Object.keys(form)) delete form[id]
  for (const f of schema.value.fields) form[f.id] = row?.[f.id] ?? (f.id === 'enabled' ? '1' : '')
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
    const current = getFarmDraft(farm)?.rows ?? data.value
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
  await persist(farm, name, '删除', row, row)
}
</script>

<template>
  <WorkbenchPanel
    compact
    :title="schema.label"
    description="编辑当前风场的 SQLite 草稿。保存后可在「项目设定」下载，不会更新运行配置。"
  >
    <template #actions>
      <el-button type="primary" plain :disabled="!farm || !isReady" @click="edit()">新增</el-button>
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
          v-for="f in schema.fields"
          :key="f.id"
          :label="f.label"
          :prop="f.id"
          min-width="94"
          show-overflow-tooltip
        >
          <template #default="{ row }">{{
            f.id === 'enabled' ? (row[f.id] === '1' ? '启用' : '停用') : row[f.id] || '—'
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
    <el-form label-position="top" @submit.prevent="save">
      <el-form-item v-for="f in schema.fields" :key="f.id" :label="f.label" :required="f.required">
        <el-select
          v-if="f.ref || f.options"
          v-model="form[f.id]"
          :aria-label="f.label"
          :disabled="!!original && schema.key.includes(f.id)"
          :clearable="!f.required"
          filterable
        >
          <el-option
            v-for="value in f.ref ? data[f.ref].map((row) => row.id ?? '') : f.options"
            :key="value"
            :label="f.id === 'enabled' ? (value === '1' ? '启用' : '停用') : value"
            :value="value"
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
    <template #footer>
      <el-button :disabled="saving" @click="open = false">取消</el-button>
      <el-button type="primary" :loading="saving" @click="save">保存</el-button>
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
