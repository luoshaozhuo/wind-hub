<script setup lang="ts">
import { computed, onBeforeUnmount, reactive, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import type { WindFarmOption } from '../domain/projectConfig'
import {
  addPreviewFarm,
  normalizePreviewId,
  validPreviewId,
  previewFarmExists,
} from '../mocks/farmCatalog'
import { overviewApi } from '../api/workbench'
import {
  readCompose,
  definitions,
  isModuleRole,
  roleOf,
  repeatable,
} from '../domain/composeDeployment'
import { getHostObservation, type Overview } from '../domain/overview'
import {
  archiveDatabase,
  farmVersions,
  initializeMockService,
  notifyModules,
  preserveCurrent,
  pushVersion,
  serviceVersion,
  type DatabaseVersion,
  type DeploymentTarget,
} from '../mocks/databaseVersions'
import { formatTimestamp } from '../utils/format'
import { useAuditAttempt } from '../composables/useAuditAttempt'
import {
  bytesOf,
  buildFarmDatabase,
  getFarmDraft,
  inspectFarmDatabase,
  selectFarmDatabase,
  seedDraft,
  type FarmDraft,
  saveFarmDraft,
  workingFarmRows,
} from '../mocks/configDraft'
import { emptyDraftRows } from '../domain/configDraftSchema'
import { useConfigStore } from '../stores/config'
import WorkbenchPanel from '../components/workbench/WorkbenchPanel.vue'

const props = defineProps<{ farms: WindFarmOption[]; baseId: string }>()
const activeSite = defineModel<string>({ required: true })
const farm = computed(() => props.farms.find(({ id }) => id === activeSite.value))
const database = computed(() => getFarmDraft(activeSite.value))
const versionState = computed(() => farmVersions(activeSite.value))
const pushed = computed(() => serviceVersion(activeSite.value))
const pendingPush = computed(() => !!database.value && database.value.hash !== pushed.value?.id)
const switchOpen = ref(false)
const busy = ref(false)
const syncing = ref(false)
const msg = ref('')
const storeScope = (id: string) => (id === props.baseId ? '' : id)
const context = ref<Overview>()
function serviceState(value: Overview | undefined, id: string) {
  if (!id || !value) return { ready: false, reason: '尚未确认服务状态' }
  const plan = readCompose(storeScope(id))
  const defs = definitions(plan)
  const configs = value.units.filter(
    (u) =>
      defs[u.hostname] &&
      roleOf(u.hostname, defs[u.hostname]) === 'configuration' &&
      u.runtime !== 'not-installed',
  )
  if (configs.length !== 1)
    return { ready: false, reason: configs.length ? '配置服务实例不唯一' : '未部署 Configuration' }
  const unit = configs[0]!
  if (getHostObservation(value.hosts, unit.hostId) !== 'reachable')
    return { ready: false, reason: '配置服务所在主机不可达或未检测' }
  return unit.runtime === 'running'
    ? { ready: true, reason: 'Configuration 运行中（Mock）' }
    : { ready: false, reason: 'Configuration 未运行或状态未知' }
}
function targetsFor(value: Overview | undefined, id: string): DeploymentTarget[] {
  if (!value || !id) return []
  const defs = definitions(readCompose(storeScope(id)))
  return value.units
    .filter((u) => {
      const def = defs[u.hostname]
      if (!def || u.runtime === 'not-installed') return false
      const role = roleOf(u.hostname, def)
      return isModuleRole(role) && role !== 'configuration' && !repeatable(role)
    })
    .map((u) => {
      const reachable = getHostObservation(value.hosts, u.hostId) === 'reachable'
      const ready = reachable && u.runtime === 'running'
      const address = value.hosts.find((host) => host.id === u.hostId)?.address ?? ''
      return {
        id: JSON.stringify([u.hostId, address, u.hostname]),
        module: u.title,
        host: u.hostId,
        ready,
        reason: ready
          ? '已确认加载（Mock）'
          : reachable
            ? '模块未运行或状态未知'
            : '主机不可达或未检测',
      }
    })
}
const configService = computed(() => serviceState(context.value, activeSite.value))
const targets = computed(() => targetsFor(context.value, activeSite.value))
const targetStatuses = computed(() =>
  targets.value.map((target) => {
    const oldId = versionState.value.loaded[target.id]
    const checked = versionState.value.notifications?.outcomes.find(
      (outcome) => outcome.id === target.id,
    )
    return {
      ...target,
      loaded: oldId ?? '—',
      matches: !!pushed.value && oldId === pushed.value.id,
      status:
        checked?.state === 'unavailable'
          ? checked.reason
          : pushed.value && oldId === pushed.value.id
            ? '已确认'
            : pushed.value
              ? '待加载'
              : '未确认',
    }
  }),
)
const confirmed = computed(() => targetStatuses.value.filter((target) => target.matches).length)
const publishState = computed(() =>
  pendingPush.value
    ? '下表保留各模块上次确认的 Hash'
    : !pushed.value
      ? '尚未推送'
      : versionState.value.notifications?.versionId !== pushed.value.id
        ? '已推送，待通知'
        : targets.value.length && confirmed.value === targets.value.length
          ? '全部模块已确认生效'
          : '部分模块未确认加载',
)
async function refreshService(id = activeSite.value) {
  if (!id || !mounted) return
  syncing.value = true
  try {
    const value = await overviewApi.snapshot(undefined, storeScope(id))
    if (mounted && id === activeSite.value) {
      context.value = value
    }
    return value
  } catch {
    if (mounted && id === activeSite.value) context.value = undefined
  } finally {
    if (mounted && id === activeSite.value) syncing.value = false
  }
}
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
watch(
  activeSite,
  (id) => {
    context.value = undefined
    switchOpen.value = false
    importError.value = ''
    msg.value = ''
    void refreshService(id)
  },
  { immediate: true },
)
watch(
  [activeSite, () => store.hydrated],
  async ([id, hydrated]) => {
    if (!id || id !== props.baseId || !hydrated || getFarmDraft(id) || busy.value) return
    try {
      await saveFarmDraft(id, seedDraft(store), undefined)
    } catch (e) {
      if (mounted && activeSite.value === id)
        msg.value = e instanceof Error ? e.message : '未能载入示例 DB。'
    }
  },
  { immediate: true },
)
function showSwitch() {
  importError.value = ''
  msg.value = ''
  switchOpen.value = true
}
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
    if (source && getFarmDraft(source)?.native)
      throw Error('原生 DB 含风场绑定，不能作为新风场底稿。请新建后上传该风场对应的库。')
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
async function chooseCurrent(id: string, next: FarmDraft, source: string) {
  if (!mounted || activeSite.value !== id) throw Error('当前风场已切换。')
  const current = getFarmDraft(id)
  if (current?.hash !== next.hash) {
    preserveCurrent(id, current)
  }
  selectFarmDatabase(id, next, { label: source })
}
async function importDatabase(event: Event) {
  const field = event.target as HTMLInputElement
  const file = field.files?.[0]
  field.value = ''
  const target = farm.value
  if (!file || !target || importing.value || busy.value) return
  importError.value = ''
  importing.value = true
  const record = auditAttempt('上传 SQLite', target.id, '修改')
  try {
    if (!file.size || file.size > 1024 * 1024) throw Error('请选择不超过 1 MiB 的 SQLite 文件。')
    const imported = await inspectFarmDatabase(target.id, await file.arrayBuffer())
    if (!mounted || activeSite.value !== target.id) return
    if (database.value && database.value.hash !== imported.database.hash) {
      try {
        await ElMessageBox.confirm(
          '上传的 SQLite 将完整替换当前风场的 DB（包括字典和业务表）。现有 DB 会先留档，不会下发运行配置。',
          '确认整库替换',
          { type: 'warning', confirmButtonText: '替换', cancelButtonText: '取消' },
        )
      } catch {
        return
      }
    }
    await chooseCurrent(target.id, imported.database, '上传 SQLite')
    switchOpen.value = false
    record('成功')
    ElMessage.success('当前 DB 已整库替换，未推送。')
  } catch (e) {
    if (!mounted || activeSite.value !== target.id) return
    record('失败')
    importError.value = e instanceof Error ? e.message : '导入失败'
  } finally {
    importing.value = false
  }
}
async function run(action: (id: string) => Promise<void> | void) {
  const id = activeSite.value
  if (!farm.value || busy.value || importing.value) return
  busy.value = true
  msg.value = ''
  try {
    await action(id)
  } catch (e) {
    if (mounted && activeSite.value === id)
      msg.value = e instanceof Error ? e.message : '操作未完成。'
  } finally {
    busy.value = false
  }
}
async function activate(version: DatabaseVersion) {
  await run(async (id) => {
    if (database.value?.hash === version.id) return
    try {
      await ElMessageBox.confirm(
        '切换到「' + version.name + '」作为当前 DB；原 DB 自动留档，不改变现场版本。',
        '选择历史版本',
        { confirmButtonText: '设为当前 DB', cancelButtonText: '取消' },
      )
    } catch {
      return
    }
    await chooseCurrent(id, version.database, '历史版本 · ' + version.name)
    switchOpen.value = false
    ElMessage.success('已设为当前 DB，未推送。')
  })
}
async function refreshOnline(id: string) {
  const next = await refreshService(id)
  if (!mounted || id !== activeSite.value) throw Error('当前风场已切换。')
  const status = serviceState(next, id)
  if (!status.ready) throw Error(status.reason + '，未执行线上操作。')
  return targetsFor(next, id)
}
async function pull() {
  await run(async (id) => {
    try {
      await ElMessageBox.confirm(
        '拉取服务端已确认版本，作为当前 DB。现有 DB 会先留档，不改变各模块加载状态。',
        '从 Config Service 拉取',
        { confirmButtonText: '拉取', cancelButtonText: '取消' },
      )
    } catch {
      return
    }
    const availableTargets = await refreshOnline(id)
    let version = serviceVersion(id)
    if (!version && id === props.baseId && store.hydrated) {
      const original = await buildFarmDatabase(id, seedDraft(store))
      await refreshOnline(id)
      version = initializeMockService(id, original, true, availableTargets)
    }
    if (!version) throw Error('Config Service 尚无已确认版本，请先推送一个版本。')
    await chooseCurrent(id, version.database, 'Config Service · ' + version.name)
    switchOpen.value = false
    auditAttempt('拉取配置库版本', id + ' / ' + version.name, '访问')('成功')
    ElMessage.success('已拉取服务端版本。')
  })
}
async function push() {
  await run(async (id) => {
    const current = getFarmDraft(id)
    if (!current || current.hash === serviceVersion(id)?.id) return
    try {
      await ElMessageBox.confirm('将当前 DB 留档并推送。此操作不通知模块加载。', '推送 DB', {
        type: 'warning',
        confirmButtonText: '确认推送',
        cancelButtonText: '取消',
      })
    } catch {
      return
    }
    await refreshOnline(id)
    if (getFarmDraft(id)?.hash !== current.hash) throw Error('当前 DB 已变化，请重新确认后推送。')
    const version = archiveDatabase(id, current, '', '推送留档')
    pushVersion(id, version.id, true)
    auditAttempt('推送配置库版本', id + ' / ' + version.id, '修改')('成功')
    ElMessage.success('DB 已推送，尚未通知模块。')
  })
}
async function notify() {
  await run(async (id) => {
    const version = serviceVersion(id)
    if (!version || getFarmDraft(id)?.hash !== version.id) return
    try {
      await ElMessageBox.confirm(
        '通知当前风场中已部署的业务模块加载「' +
          version.name +
          '」。未确认的模块保留上次已知版本。',
        '通知模块加载',
        { type: 'warning', confirmButtonText: '通知加载', cancelButtonText: '取消' },
      )
    } catch {
      return
    }
    const availability = await refreshOnline(id)
    if (getFarmDraft(id)?.hash !== version.id) throw Error('当前 DB 尚未推送，未通知模块。')
    const outcomes = notifyModules(id, version.id, true, availability)
    auditAttempt(
      '通知模块加载版本',
      id + ' / ' + version.name,
      '修改',
    )(outcomes.every((row) => row.state === 'confirmed') ? '成功' : '失败')
    ElMessage.info('已记录每个模块的加载结果。')
  })
}
function download(bytes: Uint8Array, filename: string, title: string) {
  const url = URL.createObjectURL(
    new Blob([Uint8Array.from(bytes)], { type: 'application/x-sqlite3' }),
  )
  const link = document.createElement('a')
  link.href = url
  link.download = filename + '.sqlite3'
  link.click()
  auditAttempt('下载 SQLite', title, '下载')('成功')
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}
function downloadCurrent() {
  if (database.value)
    download(bytesOf(database.value), activeSite.value + '-current', activeSite.value)
}
function exportVersion(version: DatabaseVersion) {
  download(
    bytesOf(version.database),
    activeSite.value + '-' + version.id.slice(0, 12),
    version.name,
  )
}
</script>

<template>
  <div class="workbench-stack admin-compact-stack">
    <WorkbenchPanel compact title="风场设定">
      <template #actions>
        <el-button :disabled="busy || importing" @click="createFarm">新增风场</el-button>
      </template>
      <el-form label-position="top" @submit.prevent>
        <el-form-item label="当前风场">
          <el-select
            v-model="activeSite"
            class="farm-selector"
            aria-label="当前风场"
            :disabled="!farms.length || importing || busy"
            placeholder="暂无已配置风场"
          >
            <el-option v-for="item in farms" :key="item.id" :label="item.name" :value="item.id" />
          </el-select>
        </el-form-item>
      </el-form>
    </WorkbenchPanel>
    <WorkbenchPanel compact title="配置库">
      <template #actions>
        <el-button :disabled="!farm || busy || importing" @click="showSwitch">切换 DB</el-button>
        <el-button :disabled="!database || busy || importing" @click="downloadCurrent"
          >导出当前 DB</el-button
        >
        <el-button
          type="primary"
          plain
          :disabled="!pendingPush || !configService.ready || busy || syncing || importing"
          @click="push"
          >推送 DB</el-button
        >
        <el-button
          :disabled="
            !pushed ||
            pendingPush ||
            !targets.length ||
            (versionState.notifications?.versionId === pushed.id && confirmed === targets.length) ||
            !configService.ready ||
            busy ||
            syncing ||
            importing
          "
          @click="notify"
          >通知模块</el-button
        >
      </template>
      <div class="db-summary">
        <span class="app-caption">DB Hash</span>
        <span class="app-mono db-hash">{{ database?.hash ?? '—' }}</span>
        <el-tag
          v-if="database"
          size="small"
          effect="plain"
          :type="pendingPush ? 'warning' : 'success'"
          >{{ pendingPush ? '未推送' : '已推送' }}</el-tag
        >
      </div>
      <input
        ref="input"
        hidden
        type="file"
        accept=".sqlite,.sqlite3,.db"
        aria-label="选择 SQLite 配置库"
        @change="importDatabase"
      />
      <p v-if="farm && !configService.ready" class="app-caption">
        {{ syncing ? '正在检查 Config Service' : configService.reason }}
        <el-button v-if="!syncing" link type="primary" :disabled="busy" @click="refreshService()"
          >重新检查</el-button
        >
      </p>
      <el-alert v-if="msg && !switchOpen" :title="msg" type="warning" :closable="false" show-icon />
    </WorkbenchPanel>
    <WorkbenchPanel
      compact
      title="模块当前 Hash"
      :description="
        pushed
          ? publishState + ' · ' + confirmed + '/' + targets.length + ' 个模块已确认'
          : undefined
      "
    >
      <el-table :data="targetStatuses" size="small" empty-text="当前风场没有可通知的已部署业务模块">
        <el-table-column prop="module" label="业务模块" min-width="132" />
        <el-table-column prop="host" label="宿主机" min-width="100" />
        <el-table-column label="最后确认的 DB Hash" min-width="230" show-overflow-tooltip>
          <template #default="{ row }"
            ><span class="app-mono">{{ row.loaded }}</span></template
          >
        </el-table-column>
        <el-table-column prop="status" label="加载结果" min-width="146" />
      </el-table>
    </WorkbenchPanel>
  </div>
  <el-dialog
    v-model="switchOpen"
    title="切换 DB"
    width="min(58rem, 94vw)"
    :close-on-click-modal="!importing && !busy"
    :show-close="!importing && !busy"
  >
    <div class="app-actions switch-actions">
      <el-button type="primary" plain :disabled="busy" :loading="importing" @click="input?.click()"
        >上传 SQLite</el-button
      >
      <el-button :disabled="!configService.ready || busy || importing" @click="pull"
        >从 Config Service 拉取</el-button
      >
    </div>
    <el-alert
      v-if="importError || msg"
      :title="importError || msg"
      type="error"
      :closable="false"
      show-icon
    />
    <el-table :data="versionState.versions" size="small" empty-text="没有历史版本">
      <el-table-column prop="name" label="历史版本" min-width="152" />
      <el-table-column label="保存时间" min-width="155">
        <template #default="{ row }">{{ formatTimestamp(new Date(row.createdAt)) }}</template>
      </el-table-column>
      <el-table-column label="DB Hash" min-width="138" show-overflow-tooltip>
        <template #default="{ row }"
          ><span class="app-mono">{{ row.id }}</span></template
        >
      </el-table-column>
      <el-table-column label="操作" width="168" fixed="right">
        <template #default="{ row }">
          <el-button
            link
            type="primary"
            :disabled="busy || importing || row.id === database?.hash"
            @click="activate(row)"
            >设为当前 DB</el-button
          >
          <el-button link type="primary" @click="exportVersion(row)">下载</el-button>
        </template>
      </el-table-column>
    </el-table>
  </el-dialog>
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
.db-summary {
  display: flex;
  gap: var(--app-space-2);
  flex-wrap: wrap;
  align-items: center;
}
.switch-actions {
  margin-block-end: var(--app-space-3);
}
</style>
