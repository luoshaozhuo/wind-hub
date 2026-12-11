<script setup lang="ts">
import { computed, onBeforeUnmount, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import type { WindFarmOption } from '../domain/projectConfig'
import { addPreviewFarm, normalizePreviewId } from '../mocks/farmCatalog'
import {
  bindProjectDatabase,
  inspectMockDatabase,
  mockDatabaseFile,
  projectDatabase,
} from '../mocks/projectDatabase'
import { useAuditAttempt } from '../composables/useAuditAttempt'
import WorkbenchPanel from '../components/workbench/WorkbenchPanel.vue'

const props = defineProps<{ farms: WindFarmOption[]; baseId: string }>()
const activeSite = defineModel<string>({ required: true })
const farm = computed(() => props.farms.find(({ id }) => id === activeSite.value))
const database = computed(() =>
  projectDatabase(activeSite.value, activeSite.value === props.baseId && !!props.baseId),
)
const auditAttempt = useAuditAttempt()
const draft = reactive({ name: '', id: '' })
const open = ref(false)
const formError = ref('')
const importError = ref('')
const importing = ref(false)
const input = ref<HTMLInputElement>()
let mounted = true
onBeforeUnmount(() => {
  mounted = false
})
function createFarm() {
  formError.value = ''
  Object.assign(draft, { name: '', id: '' })
  open.value = true
}
function saveFarm() {
  try {
    const id = normalizePreviewId(draft.id)
    addPreviewFarm({ id, name: draft.name.trim() }, props.baseId)
    activeSite.value = id
    open.value = false
    importError.value = ''
    ElMessage.success('已新增并切换当前风场')
  } catch (error) {
    formError.value = error instanceof Error ? error.message : '新增失败'
  }
}
async function importDatabase(event: Event) {
  const field = event.target as HTMLInputElement
  const file = field.files?.[0]
  field.value = ''
  const target = farm.value
  if (!file || !target || importing.value) return
  importError.value = ''
  importing.value = true
  const record = auditAttempt('导入 Mock SQLite 配置库', target.id, '修改')
  try {
    if (!file.size || file.size > 1024 * 1024)
      throw Error('请选择不超过 1 MiB 的 Mock SQLite 样例。')
    const result = await inspectMockDatabase(await file.arrayBuffer())
    if (!mounted || activeSite.value !== target.id) return
    const persisted = bindProjectDatabase(target.id, result)
    record('成功')
    ElMessage.success('配置库已导入「' + target.name + '」，未部署或更新模块。')
    if (!persisted) ElMessage.warning('浏览器保存受限，刷新后需重新导入。')
  } catch (error) {
    if (!mounted || activeSite.value !== target.id) return
    record('失败')
    importError.value = error instanceof Error ? error.message : '导入失败'
  } finally {
    importing.value = false
  }
}
function download(version: string) {
  const url = URL.createObjectURL(
    new Blob([mockDatabaseFile(version)], { type: 'application/x-sqlite3' }),
  )
  const link = document.createElement('a')
  link.href = url
  link.download = 'wind-hub-mock-config-' + version + '.sqlite3'
  link.click()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}
</script>

<template>
  <WorkbenchPanel compact title="风场设定" description="选择当前风场，查看并导入该风场的配置库。">
    <template #actions>
      <el-button @click="createFarm">新增风场</el-button>
      <el-button type="primary" :disabled="!farm" :loading="importing" @click="input?.click()"
        >一键导入 SQLite</el-button
      >
    </template>
    <input
      ref="input"
      hidden
      type="file"
      accept=".sqlite,.sqlite3,.db"
      aria-label="选择 SQLite 配置库"
      @change="importDatabase"
    />
    <el-form label-position="top" @submit.prevent>
      <el-form-item label="当前风场">
        <el-select
          v-model="activeSite"
          class="farm-selector"
          :disabled="!farms.length || importing"
          placeholder="暂无已配置风场"
          @change="importError = ''"
        >
          <el-option v-for="item in farms" :key="item.id" :label="item.name" :value="item.id" />
        </el-select>
      </el-form-item>
    </el-form>
    <el-descriptions v-if="farm" :column="1" border size="small">
      <el-descriptions-item label="风电场名称">{{ farm.name }}</el-descriptions-item>
      <el-descriptions-item label="配置版本">{{
        database?.version ?? '未导入'
      }}</el-descriptions-item>
      <el-descriptions-item label="DB Hash">
        <span class="app-mono db-hash">{{ database?.hash ?? '—' }}</span>
      </el-descriptions-item>
    </el-descriptions>
    <el-alert v-if="importError" :title="importError" type="error" :closable="false" show-icon />
    <div v-if="farm" class="app-actions">
      <span class="app-caption"
        >仅限 Mock 样例，只更新当前风场的配置库记录，不覆盖设备或下发配置。</span
      >
      <el-button link type="primary" @click="download('v1')">下载样例 v1</el-button>
      <el-button link type="primary" @click="download('v2')">下载样例 v2</el-button>
    </div>
  </WorkbenchPanel>
  <el-dialog v-model="open" title="新增风场" width="min(28rem, 94vw)">
    <el-form label-position="top" @submit.prevent="saveFarm">
      <el-form-item label="风场名称"><el-input v-model="draft.name" maxlength="80" /></el-form-item>
      <el-form-item label="风场 ID"
        ><el-input v-model="draft.id" maxlength="64" placeholder="例如 east-wind"
      /></el-form-item>
      <el-alert v-if="formError" :title="formError" type="error" :closable="false" show-icon />
    </el-form>
    <template #footer>
      <el-button @click="open = false">取消</el-button>
      <el-button type="primary" @click="saveFarm">新增并切换</el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.farm-selector {
  width: var(--app-field-width-lg);
  max-width: 100%;
}
.db-hash {
  overflow-wrap: anywhere;
}
.app-actions {
  margin-top: var(--app-space-3);
}
</style>
