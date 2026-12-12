<script setup lang="ts">
import { computed, onBeforeUnmount, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import type { WindFarmOption } from '../domain/projectConfig'
import {
  addPreviewFarm,
  normalizePreviewId,
  validPreviewId,
  previewFarmExists,
} from '../mocks/farmCatalog'
import {
  bindProjectDatabase,
  inspectMockDatabase,
  mockDatabaseFile,
  projectDatabase,
} from '../mocks/projectDatabase'
import { useAuditAttempt } from '../composables/useAuditAttempt'
import {
  bytesOf,
  forgetFarmDraft,
  getFarmDraft,
  importFarmDraft,
  saveFarmDraft,
  workingFarmRows,
} from '../mocks/configDraft'
import { emptyDraftRows } from '../domain/configDraftSchema'
import { useConfigStore } from '../stores/config'
import WorkbenchPanel from '../components/workbench/WorkbenchPanel.vue'

const props = defineProps<{ farms: WindFarmOption[]; baseId: string }>()
const activeSite = defineModel<string>({ required: true })
const farm = computed(() => props.farms.find(({ id }) => id === activeSite.value))
const database = computed(() =>
  projectDatabase(activeSite.value, activeSite.value === props.baseId && !!props.baseId),
)
const auditAttempt = useAuditAttempt()
const store = useConfigStore()
const draft = reactive({ name: '', id: '', base: '' })
const creating = ref(false)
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
  Object.assign(draft, { name: '', id: '', base: '' })
  open.value = true
}
async function saveFarm() {
  if (creating.value) return
  creating.value = true
  formError.value = ''
  const id = normalizePreviewId(draft.id)
  const name = draft.name.trim()
  const source = draft.base
  try {
    if (!validPreviewId(id) || !name) throw Error('请填写有效的风场 ID 和名称。')
    if (previewFarmExists(id, props.baseId)) throw Error('风场 ID 已存在。')
    if (source && !previewFarmExists(source, props.baseId)) throw Error('所选底稿风场不存在。')
    if (source === props.baseId && source && !store.hydrated)
      throw Error('示例配置正在加载，请稍后重试。')
    await saveFarmDraft(
      id,
      source ? workingFarmRows(source, props.baseId, store) : emptyDraftRows(),
      undefined,
      source ? getFarmDraft(source)?.pointCatalog : undefined,
    )
    addPreviewFarm({ id, name }, props.baseId)
    auditAttempt(source ? '从底稿新增风场' : '新增空白风场', id, '修改')('成功')
    open.value = false
    ElMessage.success('已新增风场，当前选择未切换。')
  } catch (error) {
    formError.value = error instanceof Error ? error.message : '新增失败'
  } finally {
    creating.value = false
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
      throw Error('请选择不超过 1 MiB 的 Mock SQLite 文件。')
    if (getFarmDraft(target.id)) {
      try {
        await ElMessageBox.confirm(
          '预览草稿文件会替换「' +
            target.name +
            '」的本地草稿；WindHub 配置库仅导入测点字典，不替换实例及任务。两者均不下发运行配置。',
          '替换 SQLite 草稿',
          {
            type: 'warning',
            confirmButtonText: '替换',
            cancelButtonText: '取消',
          },
        )
      } catch {
        return
      }
    }
    const bytes = await file.arrayBuffer()
    if (!mounted || activeSite.value !== target.id) return
    const sample = await inspectMockDatabase(bytes).catch(() => undefined)
    if (!mounted || activeSite.value !== target.id) return
    if (sample) {
      const persisted = bindProjectDatabase(target.id, sample)
      if (!persisted) throw Error('浏览器无法保存样例，原草稿未删除。')
      forgetFarmDraft(target.id)
    } else await importFarmDraft(target.id, bytes, workingFarmRows(target.id, props.baseId, store))
    record('成功')
    ElMessage.success('已导入「' + target.name + '」的配置库，未更新运行配置。')
  } catch (error) {
    if (!mounted || activeSite.value !== target.id) return
    record('失败')
    importError.value = error instanceof Error ? error.message : '导入失败'
  } finally {
    importing.value = false
  }
}
function download(version?: string) {
  const draft = version ? undefined : getFarmDraft(activeSite.value)
  const bytes = draft
    ? bytesOf(draft)
    : mockDatabaseFile(version ?? database.value?.version ?? 'v1')
  const url = URL.createObjectURL(
    new Blob([Uint8Array.from(bytes)], { type: 'application/x-sqlite3' }),
  )
  const link = document.createElement('a')
  link.href = url
  link.download = version
    ? 'wind-hub-mock-config-' + version + '.sqlite3'
    : activeSite.value + '-mock-config.sqlite3'
  link.click()
  auditAttempt(
    version ? '下载 SQLite 样例' : '下载当前 SQLite 配置库',
    version ?? activeSite.value,
    '下载',
  )('成功')
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}
</script>

<template>
  <WorkbenchPanel compact title="风场设定" description="选择当前风场，查看并导入该风场的配置库。">
    <template #actions>
      <el-button @click="createFarm">新增风场</el-button>
      <el-button type="primary" plain :disabled="!farm" :loading="importing" @click="input?.click()"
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
      <el-descriptions-item label="风场 ID">{{ farm.id }}</el-descriptions-item>
      <el-descriptions-item label="配置版本">{{
        database?.version ?? '未导入'
      }}</el-descriptions-item>
      <el-descriptions-item label="DB Hash">
        <span class="app-mono db-hash">{{ database?.hash ?? '—' }}</span>
      </el-descriptions-item>
      <el-descriptions-item label="表数">{{ database?.tables ?? '—' }}</el-descriptions-item>
      <el-descriptions-item label="记录数">{{ database?.records ?? '—' }}</el-descriptions-item>
    </el-descriptions>
    <el-alert v-if="importError" :title="importError" type="error" :closable="false" show-icon />
    <p v-if="farm && database && !getFarmDraft(farm.id)" class="app-caption legacy-sample-note">
      原始样例仅含元数据。可导入 WindHub SQLite 以复用业务点、数据类型和单位字典。
    </p>
    <div v-if="farm" class="app-actions">
      <span class="app-caption"
        >支持本预览的样例及导出文件。统计含元数据表；不会写入生产库或下发配置。</span
      >
      <el-button link type="primary" :disabled="!database" @click="download()"
        >下载当前 SQLite</el-button
      >
      <el-button link type="primary" @click="download('v1')">下载样例 v1</el-button>
      <el-button link type="primary" @click="download('v2')">下载样例 v2</el-button>
    </div>
  </WorkbenchPanel>
  <el-dialog
    v-model="open"
    title="新增风场"
    width="min(28rem, 94vw)"
    :close-on-click-modal="!creating"
    :close-on-press-escape="!creating"
    :show-close="!creating"
  >
    <el-form label-position="top" @submit.prevent="saveFarm">
      <el-form-item label="风场名称"
        ><el-input v-model="draft.name" maxlength="80" aria-label="风场名称"
      /></el-form-item>
      <el-form-item label="风场 ID"
        ><el-input
          v-model="draft.id"
          maxlength="64"
          aria-label="风场 ID"
          placeholder="例如 east-wind"
      /></el-form-item>
      <el-form-item label="底稿风场（可选）">
        <el-select v-model="draft.base" clearable aria-label="底稿风场" placeholder="从空配置开始">
          <el-option v-for="item in farms" :key="item.id" :label="item.name" :value="item.id" />
        </el-select>
        <span class="app-caption">只复制配置，不复制服务器部署、运行状态或凭据。</span>
      </el-form-item>
      <el-alert v-if="formError" :title="formError" type="error" :closable="false" show-icon />
    </el-form>
    <template #footer>
      <el-button :disabled="creating" @click="open = false">取消</el-button>
      <el-button type="primary" :loading="creating" @click="saveFarm">新增</el-button>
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
.legacy-sample-note,
.app-actions {
  margin-top: var(--app-space-3);
}
</style>
