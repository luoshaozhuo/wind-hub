<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { projectConfigApi } from '../api/projectConfig'
import { useAuditAttempt } from '../composables/useAuditAttempt'
import { WORKBENCH_MOCK } from '../api/workbench'
import {
  applyDataPathChanges,
  dataPathCategories,
  dataPathChanges,
  resourceFields,
} from '../domain/dataPath'
import type { DataPathCategory, DataPathRecord, DataPathSnapshot } from '../domain/dataPath'
import WorkbenchPanel from '../components/workbench/WorkbenchPanel.vue'

const auditAttempt = useAuditAttempt()
const props = defineProps<{ siteId: string }>()
const emit = defineEmits<{ dirty: [value: boolean]; busy: [value: boolean] }>()
const snapshot = ref<DataPathSnapshot>()
const records = ref<DataPathRecord[]>([])
const category = ref<DataPathCategory>('association')
const selected = ref('')
const loading = ref(false)
const saving = ref(false)
const review = ref(false)
const error = ref('')
const previousHash = ref('')
const rows = computed(() => records.value.filter((row) => row.category === category.value))
const entry = computed(() => rows.value.find(({ id }) => id === selected.value) ?? rows.value[0])
const fields = computed(() => resourceFields[entry.value?.table ?? ''] ?? [])
const patches = computed(() => dataPathChanges(snapshot.value?.records ?? [], records.value))
const dirty = computed(() => patches.value.length > 0)
watch(dirty, (value) => emit('dirty', value), { flush: 'sync' })
watch(saving, (value) => emit('busy', value), { flush: 'sync' })

function adopt(data: DataPathSnapshot) {
  snapshot.value = data
  records.value = data.records.map((row) => ({ ...row, fields: { ...row.fields } }))
}

watch(
  () => props.siteId,
  (siteId, _old, onCleanup) => {
    const controller = new AbortController()
    onCleanup(() => controller.abort())
    if (siteId && WORKBENCH_MOCK) void load(controller.signal)
  },
  { immediate: true },
)

async function load(signal = new AbortController().signal) {
  const record = auditAttempt('读取数据通路', props.siteId, '访问')
  loading.value = true
  error.value = ''
  try {
    const data = await projectConfigApi.dataPath(props.siteId, signal)
    if (!signal.aborted) {
      record('成功')
      adopt(data)
      previousHash.value = ''
    }
  } catch (cause) {
    if (!signal.aborted) {
      record('失败')
      error.value = cause instanceof Error ? cause.message : '读取配置失败。'
    }
  } finally {
    if (!signal.aborted) loading.value = false
  }
}

function requestReview() {
  if (!snapshot.value || !dirty.value) return
  try {
    applyDataPathChanges(snapshot.value.records, patches.value)
    error.value = ''
    review.value = true
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : '请检查输入。'
  }
}

async function apply() {
  const base = snapshot.value
  if (!base || saving.value || !dirty.value) return
  const record = auditAttempt('应用数据通路', props.siteId, '修改')
  saving.value = true
  error.value = ''
  try {
    const data = await projectConfigApi.applyDataPath(props.siteId, base.hash, patches.value)
    record('成功')
    previousHash.value = base.hash
    adopt(data)
    review.value = false
  } catch (cause) {
    record('待核对')
    error.value = cause instanceof Error ? cause.message : '提交状态未知，请核对当前配置。'
    review.value = false
  } finally {
    saving.value = false
  }
}

function refresh() {
  if (!dirty.value || window.confirm('重新读取会丢弃未应用的草稿，继续吗？')) void load()
}

function reviewRow(id: string) {
  return snapshot.value?.records.find((row) => row.id === id)
}

function display(value: unknown) {
  return typeof value === 'boolean' ? (value ? '启用' : '停用') : String(value ?? '—')
}
</script>

<template>
  <WorkbenchPanel
    compact
    title="数据通路"
    description="修改先记入草稿，Apply 后更新配置版本，不会自动通知模块重载。"
  >
    <template v-if="!WORKBENCH_MOCK">
      <el-alert
        type="info"
        :closable="false"
        show-icon
        title="正式 Web API 尚未接入 Configuration Service 的资源编辑接口。"
      />
    </template>
    <el-empty v-else-if="!siteId" description="请在项目配置中选择风场" :image-size="80" />
    <div v-else class="workbench-stack" v-loading="loading">
      <el-alert v-if="error" type="error" :closable="false" show-icon :title="error" />
      <el-alert
        v-if="previousHash"
        type="success"
        :closable="false"
        title="Mock 配置已应用，未通知模块重载"
        show-icon
      />
      <el-descriptions v-if="snapshot" border :column="1" size="small">
        <el-descriptions-item label="当前配置 Hash"
          ><code class="data-path-hash">{{ snapshot.hash }}</code></el-descriptions-item
        >
        <el-descriptions-item v-if="previousHash" label="提交前 Hash"
          ><code class="data-path-hash">{{ previousHash }}</code></el-descriptions-item
        >
      </el-descriptions>
      <el-form v-if="snapshot" label-position="top" class="data-path-editor">
        <el-form-item label="资源类别">
          <el-select
            v-model="category"
            aria-label="资源类别"
            @change="selected = ''"
            :disabled="saving"
          >
            <el-option
              v-for="[id, label] in dataPathCategories"
              :key="id"
              :value="id"
              :label="label"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="配置资源">
          <el-select
            :model-value="entry?.id"
            aria-label="配置资源"
            @change="selected = $event"
            :disabled="saving"
          >
            <el-option v-for="row in rows" :key="row.id" :value="row.id" :label="row.title" />
          </el-select>
        </el-form-item>
        <template v-if="entry">
          <p class="app-caption data-path-span">
            {{ entry.summary }} · <code>{{ entry.table }} / {{ entry.key }}</code>
          </p>
          <p v-if="!fields.length" class="app-caption data-path-span">
            这是由复合主键确定的关联记录，目前仅展示。
          </p>
          <el-form-item v-for="spec in fields" :key="spec.key" :label="spec.label">
            <el-switch
              v-if="spec.kind === 'boolean'"
              :model-value="Boolean(entry.fields[spec.key])"
              @update:model-value="entry.fields[spec.key] = Boolean($event)"
              :disabled="saving"
            />
            <el-select
              v-else-if="spec.kind === 'ref'"
              :model-value="entry.fields[spec.key]"
              @change="entry.fields[spec.key] = $event"
              :disabled="saving"
            >
              <el-option
                v-for="option in records.filter((row) => row.table === spec.target)"
                :key="option.id"
                :label="option.title"
                :value="option.key"
              />
            </el-select>
            <el-input
              v-else-if="spec.kind === 'text'"
              :model-value="String(entry.fields[spec.key] ?? '')"
              @update:model-value="entry.fields[spec.key] = $event"
              :disabled="saving"
            />
            <el-input-number
              v-else
              :model-value="Number(entry.fields[spec.key])"
              @update:model-value="entry.fields[spec.key] = $event ?? Number.NaN"
              :step="spec.kind === 'number' ? 0.1 : 1"
              :disabled="saving"
            />
          </el-form-item>
        </template>
      </el-form>
      <div class="workbench-actions">
        <el-tag v-if="dirty" type="warning" effect="plain"
          >{{ patches.length }} 条资源未应用</el-tag
        >
        <el-button :disabled="saving || loading" @click="refresh">重新读取</el-button>
        <el-button
          type="primary"
          :disabled="!dirty || loading"
          :loading="saving"
          @click="requestReview"
          >Apply</el-button
        >
      </div>
      <p class="app-caption">
        仅编辑本次预览的合成配置，不写真实 SQLite 或现场设备。配置更新页展示同一个 Mock Hash。
      </p>
    </div>
  </WorkbenchPanel>
  <el-dialog
    v-model="review"
    title="检查待应用变更"
    width="min(36rem, 94vw)"
    :close-on-click-modal="!saving"
    :close-on-press-escape="!saving"
    :show-close="!saving"
  >
    <el-descriptions
      v-for="patch in patches"
      :key="patch.id"
      :title="reviewRow(patch.id)?.title"
      :column="1"
      border
    >
      <el-descriptions-item
        v-for="(value, key) in patch.fields"
        :key="key"
        :label="
          resourceFields[reviewRow(patch.id)?.table ?? '']?.find((spec) => spec.key === key)
            ?.label ?? key
        "
      >
        {{ display(reviewRow(patch.id)?.fields[key]) }} → {{ display(value) }}
      </el-descriptions-item>
    </el-descriptions>
    <template #footer>
      <el-button :disabled="saving" @click="review = false">返回编辑</el-button>
      <el-button type="primary" :loading="saving" @click="apply">确认 Apply</el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.data-path-editor {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 15rem), 1fr));
  gap: 0 var(--app-space-4);
}
.data-path-span {
  grid-column: 1 / -1;
}
.data-path-hash {
  overflow-wrap: anywhere;
}
</style>
